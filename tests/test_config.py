"""The Elasticsearch, Filebeat, and stack files agree on names, and every app has a Filebeat input."""
import json
import re
import unittest
from pathlib import Path

from kibana import build

ROOT = Path(__file__).resolve().parent.parent
STREAM = "logs-apps-default"


def text(*parts: str) -> str:
    return ROOT.joinpath(*parts).read_text(encoding="utf-8")


def input_paths(filebeat_yml: str) -> list[str]:
    return re.findall(r"^\s+- (\S*events\.jsonl\*)", filebeat_yml, re.MULTILINE)


class ConfigTests(unittest.TestCase):
    def test_the_template_matches_the_stream_and_uses_the_ilm_policy_setup_loads(self):
        template = json.loads(text("elasticsearch", "index-template.json"))
        self.assertEqual(template["index_patterns"], ["logs-apps-*"])
        self.assertIn("data_stream", template)
        policy = template["template"]["settings"]["index.lifecycle.name"]
        self.assertIn(f"_ilm/policy/{policy}", text("setup.ps1"))
        self.assertIn("_index_template/apps-events", text("setup.ps1"))
        self.assertEqual(template["template"]["mappings"]["dynamic"], False)
        json.loads(text("elasticsearch", "ilm-policy.json"))

    def test_both_filebeat_configs_write_to_the_shared_stream(self):
        for path in (("filebeat", "filebeat.yml"), ("stack", "filebeat.docker.yml")):
            self.assertIn(f'index: "{STREAM}"', text(*path), path)

    def test_every_app_has_a_filebeat_input_and_a_compose_mount(self):
        compose = text("stack", "docker-compose.yml")
        host, docker = input_paths(text("filebeat", "filebeat.yml")), input_paths(text("stack", "filebeat.docker.yml"))
        self.assertEqual(len(host), len(build.APPS))
        for name in build.APPS:
            variable = name.upper().replace("-", "_") + "_LOG_DIR"
            self.assertIn(f"${{{variable}}}/*events.jsonl*", host, name)
            self.assertIn(f"/logs/{name}/*events.jsonl*", docker, name)
            self.assertIn(f":/logs/{name}:ro", compose, name)
            self.assertIn(f"{variable}=", text("stack", ".env.example"), name)

    def test_filebeat_input_ids_are_unique(self):
        for path in (("filebeat", "filebeat.yml"), ("stack", "filebeat.docker.yml")):
            ids = re.findall(r"^\s+id: (\S+)", text(*path), re.MULTILINE)
            self.assertEqual(len(ids), len(set(ids)), path)
            self.assertEqual(len(ids), len(build.APPS), path)

    def test_setup_imports_every_apps_objects(self):
        setup = text("setup.ps1")
        for app in build.APPS.values():
            self.assertTrue((build.OBJECTS / app.NDJSON).exists(), app.NDJSON)
        self.assertIn("kibana\\objects", setup)


if __name__ == "__main__":
    unittest.main()
