---
title: Runbook
last_updated: 2026-12-07
---

[Docs](../INDEX.md) › Operations › Runbook

# Runbook

## Daily check

```powershell
docker ps --filter "name=mn-" --format "{{.Names}}  {{.Status}}"
.\setup.ps1 -ElasticUrl http://localhost:9200 -Verify
```

Every app that ran in the last 24 hours should be listed.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `-Verify` lists no events | Filebeat isn't running, or `APP_LOGS_ROOT` is wrong | `docker logs mn-filebeat --tail 50`; check `<root>\<AppName>\Logs` holds `*events.jsonl` |
| One app is missing from `-Verify` | It writes somewhere else, its folder isn't named `Logs`, or it hasn't run | Set its `log_dir` to `D:\Work\App Logs\<AppName>\Logs` |
| "container name mn-… is already in use", or port 9200 in use | The old `yta-*` stack is still running | Stop it in RUDRA's `deploy/elastic` with `docker compose --profile shipper down` (no `-v`) |
| A field shows as unknown in Kibana | It isn't in the template (`dynamic: false`) | Add it to `elasticsearch/index-template.json`, load it, and roll over ([Development](../guides/development.md)) |
| `mapper_parsing_exception` in the Filebeat log | A value doesn't fit its mapped type | Fix it in the app; the template's types are the contract |
| An app's panels show another app's data | A query was built without `APP.visualization` | Use the `App` methods; `test_every_query_is_scoped_to_the_apps_service` catches this |
| Kibana import fails with errors | A malformed object, or an unreachable Kibana | Run the tests; the warnings name the failing object |
| Events appear twice | Already-shipped files were copied into an app's `Logs` folder | Don't copy old `*events.jsonl*` files there; delete the duplicates by `app.run_id` if needed |

## Maintenance

| Task | When | How |
|---|---|---|
| Old events deleted | Automatic, at 90 days | ILM policy `apps-events-90d` |
| Drop the old stream from the data view | Once `logs-youtube_automation-*` is empty (90 days after migration) | Remove it from `DATA_VIEW_TITLE` in `kibana/common.py`, rebuild, and import |
| Upgrade the Elastic Stack | As needed | Change `ELASTIC_VERSION`, then `docker compose pull` and `docker compose up -d`; rerun `setup.ps1` |
| Check disk use | Monthly | `Invoke-RestMethod "http://localhost:9200/_cat/indices/.ds-logs-*?v&h=index,docs.count,store.size"` |
