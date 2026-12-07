---
title: Event schema
last_updated: 2026-12-07
---

[Docs](../INDEX.md) › Reference › Event schema

# Event schema

Every app writes one JSON document per line, in Elastic Common Schema (ECS) form. The source of truth is
[`elasticsearch/index-template.json`](../../elasticsearch/index-template.json). It's RUDRA's schema 1
(`app.schema: 1`), unchanged. Mappings are `dynamic: false`. A field missing from the template is kept in the
document but can't be searched or charted.

Leave out fields that aren't set; don't write `null`.

## Required in every event

| Field | Type | Notes |
|---|---|---|
| `@timestamp` | date | When the event was written (ISO 8601) |
| `message` | text | One line, up to 2 KB |
| `log.level` | keyword | `debug`, `info`, `warning`, `error` |
| `service.name` | keyword | **The app's repo name**, exactly (for example `Project-Rudra`), the same as its logs folder. Every dashboard filters on it |
| `event.dataset` | keyword | The category, for example `run`, `item`, `llm`, `http`, `error` |
| `event.action` | keyword | What happened: `run.finish`, `ollama.chat`, `<module>.<function>` for plain lines |

## Standard ECS fields

| Field | Type | Notes |
|---|---|---|
| `log.logger` | keyword | The module that sent it |
| `ecs.version` | keyword | |
| `service.version` | keyword | For example, the git commit (`git describe --always --dirty`) |
| `host.name` | keyword | |
| `event.kind`, `event.outcome` | keyword | `outcome`: `success`, `failure`, `unknown` |
| `event.start`, `event.end` | date | For timed calls |
| `event.duration` | long | **Nanoseconds.** The data view displays it in milliseconds |
| `trace.id` | keyword | One item, stable across runs, so its history can be followed |
| `http.request.method`, `http.request.bytes`, `http.response.status_code`, `http.response.bytes` | keyword / long | |
| `url.full` | wildcard | Mask keys and tokens before writing |
| `error.type`, `error.code`, `error.message`, `error.stack_trace` | keyword / text / wildcard | `error.code` is a stable group (below) |

## App fields

| Field | Type | Notes |
|---|---|---|
| `app.schema` | integer | `1` |
| `app.run_id` | keyword | One process run |
| `app.batch_id` | keyword | One batch within a run |
| `app.channel`, `app.playlist`, `app.topic` | keyword | A three-level grouping. `app.topic.text` is full-text. Apps may reuse these for their own three levels |
| `app.provider` | keyword | The external service or tool, for example `ollama` |
| `app.item_status` | keyword | An item's result, for example `published`, `generated`, `failed`, `skipped` |
| `app.attempt` | integer | Retry number |
| `app.retryable` | boolean | Whether an error is worth retrying |
| `app.llm.model`, `.purpose` | keyword | |
| `app.llm.prompt_tokens`, `.completion_tokens` | long | |
| `app.llm.tokens_per_sec` | float | |
| `app.tts.voice` | keyword | |
| `app.tts.audio_seconds`, `.realtime_factor` | float | |
| `app.image.model` | keyword | |
| `app.image.count` | integer | |
| `app.upload.video_id` | keyword | |
| `app.metadataKey1Name` … `app.metadataKey10Name` | keyword | Up to 10 extra values per event, in a fixed order per `event.action` |
| `app.metadataKey1Value` … `app.metadataKey10Value` | keyword, plus `.num` (double) | Use `…Value.num` to sum or average numbers |
| `app.metadataDropped` | integer | How many values didn't fit in the 10 slots |

### Using the metadata slots

The slots let each app record its own values without changing the template. Panels read a value by slot
number, so:

- Keep each `event.action`'s keys in the same order on every event, and document the order in the app's repo.
- Put the values that dashboards read in the first slots. Anything past the 10th is dropped and counted in
  `app.metadataDropped`.
- Name each slot in the app's module in `kibana/apps/` (for example `CONFIDENCE = "app.metadataKey2Value"`).

## Renamed at ingest

An app that still writes an older `service.name` is renamed by Filebeat's top-level `processors` in both
Filebeat configs, until the app writes its repo name itself:

| Written by the app | Stored as |
|---|---|
| `youtube-automation` (RUDRA) | `Project-Rudra` |

## Error codes

Use these values for `error.code`, so the failure panels group errors the same way for every app:
`quota_exceeded`, `upload_limit`, `auth`, `http_4xx`, `http_5xx`, `timeout`, `connection`, `llm_unreachable`,
`cuda_oom`, `tts_failed`, `no_visuals`, `validation`, `topic_unavailable`, `not_found`, `config`,
`dependency_missing`, `interrupted`, `unknown`. A new app may add codes; list them in its repo's docs.

## Example

```json
{"@timestamp": "2026-12-07T06:02:10.412+05:30", "message": "Run 20261207-060210-a1b2 finished with exit code 0",
 "log": {"level": "info", "logger": "ops.run_log"}, "service": {"name": "Project-Rudra", "version": "1b7d759"},
 "event": {"dataset": "run", "action": "run.finish", "outcome": "success", "duration": 41231000000},
 "app": {"schema": 1, "run_id": "20261207-060210-a1b2",
         "metadataKey1Name": "published", "metadataKey1Value": "3"}}
```
