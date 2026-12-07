---
title: Architecture overview
last_updated: 2026-12-07
---

[Docs](../INDEX.md) › Architecture › Overview

# Architecture overview

## Context

Every app writes its own events. Metrics-Nest owns everything after that: shipping, storage, retention, and
dashboards.

```mermaid
flowchart LR
    subgraph Host["This host"]
        R["RUDRA<br/>events.jsonl, api-events.jsonl"]
        P["Phonetic Validator<br/>phonetic-validator-events.jsonl"]
        N["Next app<br/>&lt;name&gt;-events.jsonl"]
        FB["Filebeat<br/>one input per app"]
        ES[("Elasticsearch<br/>logs-apps-default")]
        KB["Kibana<br/>one dashboard set per app"]
    end
    R --> FB
    P --> FB
    N -.-> FB
    FB -->|"bulk create"| ES
    KB -->|"queries filtered by service.name"| ES
    User(["You"]) --> KB
```

## What lives where

| Piece | Owned by | Location |
|---|---|---|
| Writing events in the ECS schema | Each app | The app's repo (for example its `core/events.py`) |
| Writing to `<App Logs root>\<AppName>\Logs`, and file rotation | Each app | The app's config (`log_dir`) |
| Filebeat inputs | Metrics-Nest | `filebeat/filebeat.yml`, `stack/filebeat.docker.yml` |
| Index template, ILM policy | Metrics-Nest | `elasticsearch/` |
| Data view, visualizations, dashboards | Metrics-Nest | `kibana/` |
| Docker stack | Metrics-Nest | `stack/` |

## Deployment

All three services run on one host. The Docker stack binds Elasticsearch to `127.0.0.1:9200` and Kibana to
`127.0.0.1:5601`, with security off. A Filebeat installed as a Windows service can be used instead of the
container, against any Elasticsearch, with an API key.

```mermaid
flowchart TB
    subgraph Docker["docker compose (stack/)"]
        ESC["mn-elasticsearch :9200"]
        KBC["mn-kibana :5601"]
        FBC["mn-filebeat (profile shipper)"]
    end
    V1[("volume esdata")] --- ESC
    V2[("volume filebeatdata")] --- FBC
    L["D:\\Work\\App Logs<br/>Rudra\\Logs, Phonetic-Validator\\Logs, ..."] -->|"read-only /applogs"| FBC
```

## Decisions

### ADR-001: One data stream for every app

- **Status:** Accepted
- **Context:** RUDRA and Phonetic Validator already write the same ECS schema, and more apps will follow.
- **Decision:** All apps write to `logs-apps-default`. Each event's `service.name` names its app.
- **Consequences:** There is one template, one policy, and one data view, so a query can cover several apps.
  Every app's panels must filter on `service.name`. `kibana.common.App` does this for every query, and a test
  checks it. A field one app needs is added to the shared template.

### ADR-002: Generic names, with RUDRA's history kept

- **Status:** Accepted
- **Context:** RUDRA's names (`youtube-automation`, `logs-youtube_automation-*`) don't fit a shared setup. Its
  stack already holds up to 90 days of events.
- **Decision:** New names are generic: `logs-apps-*`, `apps-events`, `apps-events-90d`, and `mn-*`
  containers. The data view also covers `logs-youtube_automation-*`. The Docker volumes keep their old names,
  and the data view keeps RUDRA's old stream in view.
- **Consequences:** Old events stay searchable until they age out. Once the old stream is empty, `logs-youtube_automation-*` can be dropped from the
  data view.

### ADR-005: One logs root, one folder per app

- **Status:** Accepted
- **Context:** Each app kept its logs in its own place (RUDRA in `YouTube content\logs`), so every new app
  needed its own Filebeat input, mount, and variable.
- **Decision:** Every app writes to `D:\Work\App Logs\<AppName>\Logs`. Filebeat has one input,
  `<root>/*/Logs/*events.jsonl*`, and the stack mounts the root once.
- **Consequences:** Onboarding needs no Filebeat or compose change. `service.name`, not the folder, says which
  app an event is from. Folder names are matched case-sensitively inside the container, so the folder must be
  `Logs`.

### ADR-003: Dashboards built from Python, committed as NDJSON

- **Status:** Accepted (kept from RUDRA)
- **Context:** Hand-edited saved objects drift and are hard to review.
- **Decision:** `kibana/apps/<app>.py` describes each app's objects in Kibana 7.17's format, which 8.x upgrades
  on import. `python -m kibana.build` writes `kibana/objects/<app>.ndjson`. IDs are fixed, and imports overwrite.
- **Consequences:** Tests check the built files against the builder and every field against the template.
  RUDRA's objects keep their old IDs, so importing them replaces the copies made by its old setup.

### ADR-004: No secrets in the repo

- **Status:** Accepted
- **Decision:** `stack/.env` is git-ignored, and only `.env.example` is committed. `setup.ps1` reads
  `ES_API_KEY` from the environment.

## Risks

| Risk | Effect | Mitigation |
|---|---|---|
| An app writes a field the template doesn't map | The field isn't searchable (`dynamic: false` drops it from the mappings, but the document is still stored) | Each app's own logging test compares its fields to a copy of `index-template.json` ([app repo changes](../operations/app-repo-changes.md)) |
| Metadata slot order changes in an app | Panels read the wrong value | Slots are named in each app module; RUDRA's own tests pinned them before the move |
| Phonetic Validator's `run.finish` has 11 keys | `exit_code` is dropped (only 10 slots) | Its panels use `event.outcome`; see [app repo changes](../operations/app-repo-changes.md) |
