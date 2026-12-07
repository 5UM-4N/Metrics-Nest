---
title: Dashboards
last_updated: 2026-12-07
---

[Docs](../INDEX.md) › Reference › Dashboards

# Dashboards

Find them in Kibana under **☰ › Dashboards**: search for the app's name. All of them use the data view **All
apps events**, and every panel only sees its own app's `service.name`.

## RUDRA (`Project-Rudra`)

Moved from RUDRA's `deploy/elastic`. Changes: every panel filters on `service.name : "Project-Rudra"`, and the
object IDs start with `rudra-` instead of `yta-`. RUDRA's
`docs/operations/logging.md` describes the panels and the metadata slots they read.

| Dashboard | Time range | Shows |
|---|---|---|
| RUDRA · Daily operations | 30 days | Last exit code, pending uploads, videos by status, runs, errors per run, failed videos |
| RUDRA · Pipeline performance | 30 days | Time per step, slowest topics, visual sources, cache hits, last step per topic |
| RUDRA · LLM, TTS, and images | 30 days | LLM latency, tokens and speed, TTS real-time factor, SDXL time |
| RUDRA · External APIs and errors | 30 days | Failures by code, API status and latency, quota hits, API server starts |
| RUDRA · Backlog and uploads | 90 days | Queue depth, pending uploads, uploads per day |
| RUDRA · Uploads and overwrites | 30 days | Uploads, replaced and kept old videos, failed deletes |
| RUDRA · Validation | 30 days | Rule and gate results, script drafts and length, concept reviews, audio checks |

Saved searches: Failed videos, Errors, Runs, Uploads, Replaced videos, Overwrite problems, One video's journey,
Script reviews and validation failures, and Validation rule warnings and failures.

## Planned: Phonetic Validator (`Phonetic-Validator`)

Two dashboards are drafted on the branch `onboarding/phonetic-validator`: **Runs and words** and **LLM,
dictionaries, and errors**. They're added here when it's onboarded ([Onboarding](../guides/onboarding.md)).

## Useful KQL

Start every query with the app's `service.name`, or it matches every app's events.

```text
service.name : "Project-Rudra"                                       # one app
service.name : "Project-Rudra" and event.outcome : "failure"         # its failures
event.outcome : "failure" and error.code : *                         # failures in every app, by code
event.action : "run.finish" and not event.outcome : "success"        # runs that didn't succeed
trace.id : "<tracking id>"                                           # one item's journey, across runs
app.run_id : "<run id>"                                              # everything one run logged
```

App-specific queries belong with the app's dashboards above.

## Across apps

The data view covers every app. In **Discover**, choose **All apps events** and leave out the `service.name`
filter to see everything:

```text
event.outcome : "failure"                                   # failures in every app
event.action : "run.finish" and event.outcome : "failure"    # failed runs, any app
event.dataset : "llm"                                        # every LLM call, any app
```
