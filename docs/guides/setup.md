---
title: Setup
last_updated: 2026-12-07
---

[Docs](../INDEX.md) › Guides › Setup

# Setup

This page sets up a fresh stack. To move RUDRA from its old stack, follow [Migration](migration.md) instead.

## Prerequisites

- Docker Desktop, for the local stack. Alternatively, an Elasticsearch and Kibana 8.x you can reach, plus Filebeat.
- PowerShell 7, or Windows PowerShell 5.1 (it uses `curl.exe` for the Kibana import).
- Python 3.10 or newer, only to rebuild dashboards or run the tests.

## Fresh install (local Docker)

1. **Configure.** Copy `stack/.env.example` to `stack/.env`. `APP_LOGS_ROOT` is `D:\Work\App Logs`, where
   every app writes to its own `<RepoName>\Logs` folder. Without an old stack to migrate, delete the
   `RUDRA_LEGACY_LOG_DIR` line.

   ```powershell
   Copy-Item stack\.env.example stack\.env
   ```

2. **Start Elasticsearch and Kibana.** They listen on 9201 and 5602 (`ES_PORT`, `KIBANA_PORT`).

   ```powershell
   docker compose -f stack\docker-compose.yml up -d
   ```

   Kibana takes a minute to start. <http://localhost:5602> answers when it's ready.

3. **Load the template, policy, data view, and dashboards.**

   ```powershell
   .\setup.ps1 -ElasticUrl http://localhost:9201 -KibanaUrl http://localhost:5602
   ```

   Load the template before Filebeat sends anything. Otherwise Elasticsearch creates the stream with default
   mappings.

4. **Start Filebeat.**

   ```powershell
   docker compose -f stack\docker-compose.yml --profile shipper up -d
   ```

5. **Check events arrive.** Run any app once, wait about 10 seconds, and then run:

   ```powershell
   .\setup.ps1 -ElasticUrl http://localhost:9201 -Verify
   ```

   Each app with events in the last 24 hours is listed with its count:

   ```text
   OK  Project-Rudra            1832 event(s) in the last 24 hours
   ```

## Installed Filebeat (Windows service)

Use this when Filebeat runs on the host instead of in Docker, for example against a shared Elasticsearch.
It reads only the App Logs root; the migration's replay of RUDRA's old folder uses the Docker Filebeat.

1. Set these environment variables for the Filebeat service: `APP_LOGS_ROOT`, `ES_HOSTS`, and
   `ES_API_KEY`. The key needs write access to `logs-apps-*`.
2. Install the config and restart Filebeat from an administrator PowerShell. The old config is kept as `.bak`.

   ```powershell
   .\setup.ps1 -FilebeatConfig "C:\Program Files\Filebeat\filebeat.yml" -RestartFilebeat
   ```

## Update after a change to this repo

Rerun the parts that changed. Each step is optional, and `-WhatIf` shows what would happen.

```powershell
.\setup.ps1 -ElasticUrl http://localhost:9201 -KibanaUrl http://localhost:5602 -RestartFilebeat -Verify
```

A template change applies from the next backing index. To apply it now, roll the stream over:

```powershell
Invoke-RestMethod -Method Post http://localhost:9201/logs-apps-default/_rollover
```
