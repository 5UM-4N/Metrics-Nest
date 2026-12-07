---
title: Dashboards
last_updated: 2026-12-07
---

[Docs](../INDEX.md) › Reference › Dashboards

# Dashboards

Find them in Kibana under **☰ › Dashboards**: search for the app's name. All of them use the data view **All
apps events**, and every panel only sees its own app's `service.name`.

## RUDRA (`youtube-automation`)

Moved unchanged from RUDRA's `deploy/elastic`, apart from the `service.name` filter. RUDRA's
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

## Phonetic Validator (`phonetic-validator`)

| Dashboard | Time range | Shows |
|---|---|---|
| Phonetic Validator · Runs and words | 30 days | Runs by outcome, longest run, words checked, generated, and for review per day, LLM answers and picks, words by status, confidence, and picker, respellings changed, candidates per word, low-confidence words |
| Phonetic Validator · LLM, dictionaries, and errors | 30 days | LLM latency by purpose and model, LLM calls by outcome, dictionary build time, failures by code |

Saved searches: Low-confidence words, Runs, Errors, and One word's history (edit the `trace.id`).

The panels read these metadata slots:

| `event.action` | Slots |
|---|---|
| `item.result` | 1 `status`, 2 `confidence`, 3 `respelling`, 4 `iast`, 5 `sources`, 6 `candidates`, 7 `picked_by`, 8 `changed` |
| `batch.validate` | 1 `total`, 2 `manual`, 3 `confirmed`, 4 `generated`, 5 `skipped`, 6 `pending`, 7 `review`, 8 `llm_source`, 9 `llm_picked` |

Run panels use `event.outcome`, not `exit_code`. A validate run's `run.finish` has 11 keys, so `exit_code` is
dropped ([app repo changes](../operations/app-repo-changes.md)).

## Across apps

The data view covers every app. In **Discover**, choose **All apps events** and leave out the `service.name`
filter to see everything:

```text
event.outcome : "failure"                                   # failures in every app
event.action : "run.finish" and event.outcome : "failure"    # failed runs, any app
event.dataset : "llm"                                        # every LLM call, any app
```
