---
title: Configuration
last_updated: 2026-12-07
---

[Docs](../INDEX.md) › Reference › Configuration

# Configuration

## Names

| Thing | Name | Defined in |
|---|---|---|
| Data stream | `logs-apps-default` | Both Filebeat configs (`output.elasticsearch.index`) |
| Index template | `apps-events`, for `logs-apps-*`, priority 250 | `elasticsearch/index-template.json`, `setup.ps1` |
| ILM policy | `apps-events-90d`: roll over at 7 days or 10 GB per primary shard, delete at 90 days | `elasticsearch/ilm-policy.json`, `setup.ps1` |
| Data view | `apps-events`, "All apps events", over `logs-apps-*,logs-youtube_automation-*` | `kibana/common.py` |
| Docker containers | `mn-elasticsearch`, `mn-kibana`, `mn-filebeat` | `stack/docker-compose.yml` |
| Docker volumes | `youtube-automation-elastic_esdata`, `youtube-automation-elastic_filebeatdata` (RUDRA's, kept) | `stack/docker-compose.yml` |

## `stack/.env`

| Variable | Default | Meaning |
|---|---|---|
| `ELASTIC_VERSION` | `8.15.3` | Version of all three containers |
| `ES_HEAP` | `1g` | Elasticsearch heap |
| `APP_LOGS_ROOT` | `D:\Work\App Logs` | The root of every app's logs, mounted read-only at `/applogs` |

The `.env` file is git-ignored.

## Log folders

Every app writes to `<APP_LOGS_ROOT>\<RepoName>\Logs`: the folder is the app's repo name, so it's easy to trace. Filebeat's one input reads `*/Logs/*events.jsonl*`
under the root.

| App | Folder |
|---|---|
| RUDRA | `D:\Work\App Logs\Project-Rudra\Logs` |
| Phonetic Validator | `D:\Work\App Logs\Phonetic-Validator\Logs` |

## Installed Filebeat environment

| Variable | Example |
|---|---|
| `APP_LOGS_ROOT` | `D:\Work\App Logs` |
| `ES_HOSTS` | `https://localhost:9200` |
| `ES_API_KEY` | `id:key`, with write access to `logs-apps-*` |

## `setup.ps1` switches

| Switch | Does |
|---|---|
| `-ElasticUrl <url>` | Loads the ILM policy and the index template |
| `-KibanaUrl <url>` | Imports every app's `kibana/objects/<app>.ndjson`, overwriting objects with the same ID |
| `-App <name>[,<name>]` | Imports only these apps' objects (`rudra`, `phonetic-validator`) |
| `-SkipKibanaObjects` | Skips the import |
| `-ApiKey <key>` | API key (default `$env:ES_API_KEY`) |
| `-User`, `-Password` | Basic auth instead of an API key |
| `-SkipCertificateCheck` | For self-signed certificates |
| `-FilebeatConfig <path>` | Replaces an installed Filebeat's config with `filebeat/filebeat.yml`, keeping the old one as `<path>.bak` |
| `-RestartFilebeat` | Restarts the Windows service `filebeat`, or else the container `mn-filebeat` |
| `-Verify` | Counts each app's events in the last 24 hours, by `service.name` (needs `-ElasticUrl`) |
| `-WhatIf` | Shows what would change, without changing it |
