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

    def test_one_input_reads_every_apps_logs_folder_under_the_app_logs_root(self):
        # Every app writes to <App Logs root>\<AppName>\Logs, so a new app needs no Filebeat change.
        self.assertEqual(input_paths(text("filebeat", "filebeat.yml")), ["${APP_LOGS_ROOT}/*/Logs/*events.jsonl*"])
        self.assertEqual(input_paths(text("stack", "filebeat.docker.yml")), ["/applogs/*/Logs/*events.jsonl*"])
        self.assertIn(":/applogs:ro", text("stack", "docker-compose.yml"))
        self.assertIn("APP_LOGS_ROOT=D:\\Work\\App Logs", text("stack", ".env.example"))

    def test_every_app_names_its_logs_folder(self):
        folders = [app.LOG_FOLDER for app in build.APPS.values()]
        self.assertEqual(len(folders), len(set(folders)))
        for folder in folders:
            self.assertRegex(folder, r"^[A-Za-z0-9][\w.-]*$")   # a plain folder name, no path separators

    def test_setup_imports_every_apps_objects(self):
        setup = text("setup.ps1")
        for app in build.APPS.values():
            self.assertTrue((build.OBJECTS / app.NDJSON).exists(), app.NDJSON)
        self.assertIn("kibana\\objects", setup)


if __name__ == "__main__":
    unittest.main()
