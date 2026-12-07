---
title: Runbook
last_updated: 2026-12-07
---

[Docs](../INDEX.md) › Operations › Runbook

# Runbook

## Daily check

```powershell
docker ps --filter "name=mn-" --format "{{.Names}}  {{.Status}}"
.\setup.ps1 -ElasticUrl http://localhost:9201 -Verify
```

Every app that ran in the last 24 hours should be listed.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `-Verify` lists no events | Filebeat isn't running, or `APP_LOGS_ROOT` is wrong | `docker logs mn-filebeat --tail 50`; check `<root>\<RepoName>\Logs` holds `*events.jsonl` |
| One app is missing from `-Verify` | It writes somewhere else, its folder isn't named `Logs`, or it hasn't run | Set its `log_dir` to `D:\Work\App Logs\<RepoName>\Logs` |
| Port 9201 or 5602 already in use | Another service holds it | Set `ES_PORT` / `KIBANA_PORT` in `stack/.env` |
| `compare.ps1` reports differences | See [Migration › Reading the comparison](../guides/migration.md#reading-the-comparison) | |
| A field shows as unknown in Kibana | It isn't in the template (`dynamic: false`) | Add it to `elasticsearch/index-template.json`, load it, and roll over ([Development](../guides/development.md)) |
| `mapper_parsing_exception` in the Filebeat log | A value doesn't fit its mapped type | Fix it in the app; the template's types are the contract |
| An app's panels show another app's data | A query was built without `APP.visualization` | Use the `App` methods; `test_every_query_is_scoped_to_the_apps_service` catches this |
| Kibana import fails with errors | A malformed object, or an unreachable Kibana | Run the tests; the warnings name the failing object |
| Events appear twice | Already-shipped files were copied into an app's `Logs` folder, or the old folder is still mounted after the files were copied | Don't copy old `*events.jsonl*` files there; delete the duplicates by `app.run_id` if needed |

## Maintenance

| Task | When | How |
|---|---|---|
| Old events deleted | Automatic, at 90 days | ILM policy `apps-events-90d` |
| Remove the old stack's volumes | A couple of weeks after the cutover | [Migration › Clean up](../guides/migration.md#5-clean-up) |
| Upgrade the Elastic Stack | As needed | Change `ELASTIC_VERSION`, then `docker compose pull` and `docker compose up -d`; rerun `setup.ps1` |
| Check disk use | Monthly | `Invoke-RestMethod "http://localhost:9201/_cat/indices/.ds-logs-*?v&h=index,docs.count,store.size"` |
