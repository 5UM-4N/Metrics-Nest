---
title: Migrating RUDRA from its old stack
last_updated: 2026-12-07
---

[Docs](../INDEX.md) › Guides › Migration

# Migrating RUDRA from its old stack

> **Status: cut over on 2026-12-07.** The replay matched RUDRA's 18,794 logged events exactly; the old
> cluster's 1,250 extra events were duplicates of Nov 21 and 22. RUDRA now writes to
> `D:\Work\App Logs\Project-Rudra\Logs`. The old stack is stopped and its volumes were deleted on 2026-12-07,
> so there is no rollback to the old cluster. Moving to ports 9200 / 5601 ([step 5](#5-clean-up)) is optional.

RUDRA's old stack (`deploy/elastic` in its repo: `yta-elasticsearch`, `yta-kibana`, `yta-filebeat` on ports
9200 and 5601) keeps running, untouched, until you cut over. Metrics-Nest runs beside it, rebuilds the same
history from RUDRA's log files, and you compare the two before switching.

```mermaid
flowchart LR
    L["YouTube content\logs<br/>(90 days of events.jsonl*)"]
    L -->|"yta-filebeat (as today)"| OLD[("Old: :9200 / :5601<br/>logs-youtube_automation-*")]
    L -->|"mn-filebeat, from the first file"| NEW[("New: :9201 / :5602<br/>logs-apps-*")]
    OLD --> CMP{{"compare.ps1"}}
    NEW --> CMP
```

| Phase | What happens | The old stack |
|---|---|---|
| 1. Side by side | The new stack starts on 9201 / 5602 with its own volumes | Untouched |
| 2. Replay | The new Filebeat reads RUDRA's log folder from its first file, then follows it live | Untouched |
| 3. Compare | `compare.ps1` checks both clusters; you check the dashboards side by side | Read only |
| 4. Cut over | RUDRA writes to the App Logs root; the old stack stops; its volumes are kept | Stopped |
| 5. Clean up | Old volumes removed; optional move to 9200 / 5601 | Removed |

## 1. Start the new stack beside the old one

1. Create `stack/.env` from the example. Check `RUDRA_LEGACY_LOG_DIR` is RUDRA's current log folder (the old
   stack's `YTA_LOG_DIR`):

   ```powershell
   Copy-Item stack\.env.example stack\.env
   ```

2. Start Elasticsearch and Kibana, and load the template, policy, data view, and dashboards:

   ```powershell
   docker compose -f stack\docker-compose.yml up -d
   .\setup.ps1 -ElasticUrl http://localhost:9201 -KibanaUrl http://localhost:5602
   ```

   The old stack keeps 9200 / 5601 and its `youtube-automation-elastic_*` volumes. The new one uses
   `metrics-nest_esdata` and `metrics-nest_filebeatdata`.

## 2. Replay RUDRA's history

```powershell
docker compose -f stack\docker-compose.yml --profile shipper up -d
```

The new Filebeat has never seen RUDRA's files, so it reads every `events.jsonl*` in the folder from the start
(about 90 days), then follows `events.jsonl` live. Both Filebeats read the same files, read-only, each keeping
its own position, so the old stack is not affected.

Wait until the replay catches up. It's done when the new count stops jumping and grows only with RUDRA's runs:

```powershell
Invoke-RestMethod http://localhost:9201/logs-apps-*/_count
```

## 3. Compare

```powershell
.\compare.ps1
```

It compares `service.name : "youtube-automation"` in `logs-youtube_automation-*` (old) with
`service.name : "Project-Rudra"` in `logs-apps-*` (new). Filebeat renames RUDRA's old name to its repo name on
the way in, and the sample check applies the same rename and ignores Filebeat's own `agent` field and key order. It runs
over the last 90 days up to 15 minutes ago. It exits 0 when everything matches. It only searches.

| Check | What a match means |
|---|---|
| Events per day and `event.action` | Every day's events arrived, action by action |
| Runs by outcome, items by status, failures by `error.code` | The daily-operations and error panels will show the same numbers |
| Step time, median / p95 | The performance panels agree (within 1%) |
| Mapped fields | Both clusters map the same fields with the same types |
| Sample of 100 events | Random old events exist in the new cluster with the same fields |

Then open the same dashboard in both Kibanas with the same time range, for example **RUDRA · Daily
operations** at <http://localhost:5601> and <http://localhost:5602>.

Options: `-Days 7` for a shorter window, `-Samples 300` for a bigger sample, `-ShowAll` to list matching rows too.

### Reading the comparison

| Difference | Likely cause | What to do |
|---|---|---|
| The oldest day is short or missing in the new cluster | The old cluster still holds events whose files RUDRA already deleted (both keep 90 days, but they count from different moments) | Expected at the edge of the window; compare with `-Days 85` |
| Today is short | The replay hasn't caught up, or RUDRA is running | Wait, or raise `-LagMinutes` |
| New has more events on some days | Events the old Filebeat failed to index (mapping errors) were indexed this time, or a file was rotated twice | Look at that day's actions; check the old Filebeat's log for `mapper_parsing_exception` |
| Old has more events on some days, often exactly twice as many | The old Filebeat shipped those files twice, for example after a config change; the old cluster holds duplicates | Count the lines in the event files: `(Get-ChildItem <folder> -Filter events.jsonl* \| Get-Content \| Measure-Object -Line).Lines`. If it equals the new count, the new cluster is right. Seen on 2026-12-07: Nov 21 and 22 doubled in the old cluster; the new one matched the files' 18,794 lines exactly |
| A day is missing entirely in the new cluster | Its `events.jsonl.<date>` file is gone | Expected only past 90 days |
| Field types differ | The old template and `elasticsearch/index-template.json` drifted | Fix the template here; reload and roll over |
| Sample events `CHANGED` | A field was rewritten on one side | Run `-Samples 10` and compare the two documents by hand |

Repeat until the differences are all explained.

## 4. Cut over

1. **Move RUDRA's logs to the App Logs root.** In RUDRA's `config.local.json` (this machine's settings,
   git-ignored), set `log_dir` to
   `D:\Work\App Logs\Project-Rudra\Logs`, and move `tasks.json` there to keep the task history. Don't copy
   `events.jsonl*` files: they're already in the new cluster.

   The new Filebeat picks the new folder up through its `app-logs` input. Events written before the switch
   came from the old folder, so none are lost or doubled.

2. **Stop the old stack, keeping its volumes.** In RUDRA's `deploy/elastic` folder (no `-v`):

   ```powershell
   docker compose --profile shipper down
   ```

3. **Stop reading the old folder.** Remove `RUDRA_LEGACY_LOG_DIR` from `stack/.env` and recreate Filebeat. The
   mount becomes the empty `stack/legacy-empty` folder:

   ```powershell
   docker compose -f stack\docker-compose.yml --profile shipper up -d
   .\setup.ps1 -ElasticUrl http://localhost:9201 -Verify
   ```

**Rollback:** until step 5, start the old stack again (`docker compose up -d` in RUDRA's `deploy/elastic`)
and set RUDRA's `log_dir` back. Its volumes still hold everything up to the cutover.

## 5. Clean up

After a couple of weeks without problems:

- Delete the old volumes: `docker volume rm youtube-automation-elastic_esdata youtube-automation-elastic_filebeatdata`.
- Optionally take the standard ports: set `ES_PORT=9200` and `KIBANA_PORT=5601` in `stack/.env`, then
  `docker compose -f stack\docker-compose.yml up -d`. Update any bookmarks and scripts that use 9201 / 5602.
- Remove the `rudra-legacy` input and the legacy mount once nothing needs them (they read nothing now).

## Notes

- **Retention of replayed events.** ILM deletes a backing index 90 days after it rolls over, and the replay
  puts up to 90 days of old events in the first index. Those events stay up to about 97 days in total, once.
- **Phonetic Validator** isn't part of this migration. It's onboarded afterwards ([Onboarding](onboarding.md)).
