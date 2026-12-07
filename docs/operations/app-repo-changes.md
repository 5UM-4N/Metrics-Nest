---
title: Changes for app repos
last_updated: 2026-12-07
---

[Docs](../INDEX.md) › Operations › Changes for app repos

# Changes for app repos

Metrics-Nest doesn't change the app repos. The apps keep working as they are: their events already fit the
shared template, and nothing they write depends on the index name.

## RUDRA (Project-Rudra)

Nothing changes in RUDRA's repo until the cutover ([Migration](../guides/migration.md)).

| When | Change | Why |
|---|---|---|
| At the cutover | `log_dir` → `D:\Work\App Logs\Project-Rudra\Logs` (from `YouTube content\logs`); move `tasks.json` there too | Every app's logs live under one root that Filebeat reads |
| At the cutover | Stop the old stack: `docker compose --profile shipper down` in `deploy/elastic`, without `-v` | Its volumes stay as a rollback |
| After the cleanup | Remove `deploy/elastic/` and `tests/test_kibana_objects.py` | They now live here (`kibana/`, `tests/`) |
| After the cleanup | Keep a copy of `index-template.json` for `tests/test_logging.py`, for example at `tests/data/index-template.json`, and point the test at it | The test reads the template from `deploy/elastic/` today |
| After the cleanup | Point `docs/operations/logging.md`, `docs/guides/kibana-local-setup.md`, `docs/guides/elastic-password.md`, `README.md`, and `docs/INDEX.md` at Metrics-Nest | Setup, Filebeat, and dashboards are documented here now |
| After the cleanup | Data stream `logs-youtube_automation-default` → `logs-apps-default`, data view "RUDRA events" → "All apps events", Kibana 5601 → 5602 (unless moved back) in the docs | Renamed here |
| Any time | `SERVICE_NAME = "Project-Rudra"` in `core/events.py`, then remove the rename from both Filebeat configs here | `service.name` is the repo name; Filebeat renames it until then |
| After the cleanup | Changelog entry | |

## Phonetic Validator

Its changes are part of its onboarding ([Onboarding](../guides/onboarding.md)): set `SERVICE_NAME` to its repo
name, `Phonetic-Validator` (it writes `phonetic-validator` today), log library `lookup()` calls,
move `log_dir` to `D:\Work\App Logs\Phonetic-Validator\Logs`, and fix `run.finish` so `exit_code` fits in
the 10 metadata slots (a validate run has 11 keys today).

## Any app, when the template changes

Copy `elasticsearch/index-template.json` into the app's test data and run its logging test.
