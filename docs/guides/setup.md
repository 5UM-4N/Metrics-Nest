---
title: Setup
last_updated: 2026-12-07
---

[Docs](../INDEX.md) › Guides › Setup

# Setup

## Prerequisites

- Docker Desktop, for the local stack. Alternatively, an Elasticsearch and Kibana 8.x you can reach, plus Filebeat.
- PowerShell 7, or Windows PowerShell 5.1 (it uses `curl.exe` for the Kibana import).
- Python 3.10 or newer, only to rebuild dashboards or run the tests.

## Fresh install (local Docker)

1. **Configure.** Copy `stack/.env.example` to `stack/.env`. `APP_LOGS_ROOT` is `D:\Work\App Logs`, where
   every app writes to its own `<AppName>\Logs` folder.

   ```powershell
   Copy-Item stack\.env.example stack\.env
   ```

2. **Start Elasticsearch and Kibana.**

   ```powershell
   docker compose -f stack\docker-compose.yml up -d
   ```

   Kibana takes a minute to start. <http://localhost:5601> answers when it's ready.

3. **Load the template, policy, data view, and dashboards.**

   ```powershell
   .\setup.ps1 -ElasticUrl http://localhost:9200 -KibanaUrl http://localhost:5601
   ```

   Load the template before Filebeat sends anything. Otherwise Elasticsearch creates the stream with default
   mappings.

4. **Start Filebeat.**

   ```powershell
   docker compose -f stack\docker-compose.yml --profile shipper up -d
   ```

5. **Check events arrive.** Run any app once, wait about 10 seconds, and then run:

   ```powershell
   .\setup.ps1 -ElasticUrl http://localhost:9200 -Verify
   ```

   Each app with events in the last 24 hours is listed with its count:

   ```text
   OK  youtube-automation       1832 event(s) in the last 24 hours
   OK  phonetic-validator       412 event(s) in the last 24 hours
   ```

## Installed Filebeat (Windows service)

Use this when Filebeat runs on the host instead of in Docker, for example against a shared Elasticsearch.

1. Set these environment variables for the Filebeat service: `APP_LOGS_ROOT`, `ES_HOSTS`, and
   `ES_API_KEY`. The key needs write access to `logs-apps-*`.
2. Install the config and restart Filebeat from an administrator PowerShell. The old config is kept as `.bak`.

   ```powershell
   .\setup.ps1 -FilebeatConfig "C:\Program Files\Filebeat\filebeat.yml" -RestartFilebeat
   ```

## Migrate from RUDRA's stack

RUDRA's `deploy/elastic` stack runs containers `yta-elasticsearch`, `yta-kibana`, and `yta-filebeat`. This
stack uses the same Docker volumes, so the indexed events carry over.

1. **Move each app's logs under the App Logs root.** Set `log_dir` in each app's config (in its own repo):

   | App | Old `log_dir` | New `log_dir` |
   |---|---|---|
   | RUDRA | `D:\Work\Orgs\shiva-vashi\YouTube content\logs` | `D:\Work\App Logs\Project-Rudra\Logs` |
   | Phonetic Validator | `logs` (in its repo) | `D:\Work\App Logs\Phonetic-Validator\Logs` |

   **Don't copy the old `*events.jsonl*` files** into the new folders. RUDRA's were already shipped, and
   copying them would ship them again. Phonetic Validator's old files were never shipped, so copy them only if
   you want their history in Kibana. RUDRA's `tasks.json` and `tasks.lock` live in its `log_dir` too: move
   `tasks.json` to keep the task history.

2. **Stop the old stack, keeping its volumes.** Run this in RUDRA's `deploy/elastic` folder, and **don't** add `-v`:

   ```powershell
   docker compose --profile shipper down
   ```

3. Follow steps 1 to 5 of [Fresh install](#fresh-install-local-docker).

After the migration:

- New events go to `logs-apps-default`. Older ones stay in `logs-youtube_automation-default` until the old
  policy deletes them at 90 days. The data view **All apps events** shows both.
- The RUDRA dashboards are updated in place, because they keep their IDs. They now use the new data view.
- The old data view **RUDRA events** stays in Kibana, unused. You can delete it in **Stack Management › Data views**.
- Events RUDRA writes between steps 1 and 2 go only to the new folder, and they're shipped once the new
  Filebeat starts. Nothing is lost.

## Update after a change to this repo

Rerun the parts that changed. Each step is optional, and `-WhatIf` shows what would happen.

```powershell
.\setup.ps1 -ElasticUrl http://localhost:9200 -KibanaUrl http://localhost:5601 -RestartFilebeat -Verify
```

A template change applies from the next backing index. To apply it now, roll the stream over:

```powershell
Invoke-RestMethod -Method Post http://localhost:9200/logs-apps-default/_rollover
```
