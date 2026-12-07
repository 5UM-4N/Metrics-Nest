# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Changed

- Each app's log folder is named after its repo: RUDRA's is `Project-Rudra` (it was `Rudra`).
- Every app now writes its logs to `D:\Work\App Logs\<AppName>\Logs` (`APP_LOGS_ROOT` in `stack/.env`). One
  Filebeat input, `*/Logs/*events.jsonl*`, replaces the input, variable, and mount each app had, so a new app
  only needs its folder. Apps record their folder as `LOG_FOLDER` (`Project-Rudra`, `Phonetic-Validator`).
- The migration guide moves each app's `log_dir` under the new root, and says not to copy already-shipped
  event files.

## [0.1.0] - 2026-12-07

### Added

- The shared data stream `logs-apps-default`, with index template `apps-events` and ILM policy
  `apps-events-90d` (roll over weekly, delete after 90 days). The mappings are RUDRA's schema 1, unchanged.
- The data view "All apps events" (`apps-events`). It covers `logs-apps-*` and RUDRA's old
  `logs-youtube_automation-*`, so older events stay searchable.
- A Docker stack (`stack/`) whose volumes are those of RUDRA's old stack, so its indexed events carry over.
- Filebeat configs for Docker and for an installed Filebeat, with one input per app.
- A dashboard builder (`kibana/`) with one module per app. Every query is filtered by the app's `service.name`.
- RUDRA's 7 dashboards, 61 visualizations, and 9 saved searches, moved from its `deploy/elastic`. They keep their
  IDs, so importing them updates the old ones in place. They now ignore other apps' events, which fixes RUDRA's
  run panels counting Phonetic Validator runs.
- Phonetic Validator's 2 new dashboards: runs and words, and LLM, dictionaries, and errors.
- `setup.ps1`: loads the template, policy, and each app's objects (`-App` picks apps), installs the
  Filebeat config, restarts Filebeat, and counts each app's recent events (`-Verify`).
- Tests that check config names, the Filebeat inputs of every app, and every dashboard field against the template.
- Docs: setup and migration, onboarding an app, development, event schema, configuration, dashboards,
  runbook, architecture, and the follow-ups for the app repos.
