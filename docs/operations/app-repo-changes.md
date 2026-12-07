---
title: Changes for app repos
last_updated: 2026-12-07
---

[Docs](../INDEX.md) › Operations › Changes for app repos

# Changes for app repos

Metrics-Nest doesn't change the app repos. The apps keep working as they are: their events already fit the
shared template, and nothing they write depends on the index name. Apply these follow-ups in each repo when
convenient.

## RUDRA (Project-Rudra)

| Change | Why |
|---|---|
| `log_dir` → `D:\Work\App Logs\Project-Rudra\Logs` (from `YouTube content\logs`); move `tasks.json` there too | Every app's logs live under one root that Filebeat reads ([Setup › Migrate](../guides/setup.md#migrate-from-rudras-stack)) |
| Stop the old stack before starting this one: `docker compose --profile shipper down` in `deploy/elastic`, without `-v` | Both stacks use ports 9200 and 5601; this one reuses the old volumes |
| Remove `deploy/elastic/` and `tests/test_kibana_objects.py` | They now live here (`kibana/`, `tests/`) |
| Keep a copy of `index-template.json` for `tests/test_logging.py`, for example at `tests/data/index-template.json`, and point the test at it | The test reads the template from `deploy/elastic/` today |
| Point `docs/operations/logging.md`, `docs/guides/kibana-local-setup.md`, `docs/guides/elastic-password.md`, `README.md`, and `docs/INDEX.md` at Metrics-Nest | Setup, Filebeat, and dashboards are documented here now |
| Data stream name `logs-youtube_automation-default` → `logs-apps-default`, and data view "RUDRA events" → "All apps events" in the docs | Renamed here |
| Changelog entry | |

## Phonetic Validator

| Change | Why |
|---|---|
| `log_dir` → `D:\Work\App Logs\Phonetic-Validator\Logs` (from `logs` in the repo) | Every app's logs live under one root that Filebeat reads |
| `docs/operations/monitoring.md`: replace "Shipping to Elasticsearch" with a pointer to Metrics-Nest, and list the dashboards | Its logs are shipped from `App Logs\Phonetic-Validator\Logs`; there's no need to share RUDRA's log folder |
| `tests/test_logging.py`: read the template from a local copy rather than RUDRA's repo | Metrics-Nest is the source; the copy keeps CI self-contained |
| `run.finish` metadata: put `errors` and `exit_code` first, or drop `skipped` | A validate run has 11 keys, so `exit_code` is dropped. The dashboards use `event.outcome` until then |
| `docs/architecture/09-decisions.md`, `11-risks.md`: name Metrics-Nest as the source of the template | |
| Changelog entry | |

## Any app, when the template changes

Copy `elasticsearch/index-template.json` into the app's test data and run its logging test.
