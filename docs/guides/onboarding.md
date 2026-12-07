---
title: Onboarding an app
last_updated: 2026-12-07
---

[Docs](../INDEX.md) › Guides › Onboarding an app

# Onboarding an app

Onboarding a new app has three parts: its events, its Filebeat input, and its dashboards. In this guide the
example app is called `my-app`.

## 1. Make the app write the events

This part happens in the app's own repo.

1. **Write ECS events, one JSON document per line.** The simplest way is to copy RUDRA's `core/events.py` and
   `ops/run/run_log.py`, as Phonetic Validator did. Set `SERVICE_NAME = "my-app"`.
2. **Name the file `<something>events.jsonl`.** Filebeat reads `*events.jsonl*`, which includes rotated copies.
   Rotate at midnight. Give each process its own file, because two processes rotating one file conflict on Windows.
3. **Only use mapped fields.** See [Event schema](../reference/event-schema.md). Put app-specific values in the
   ten `app.metadataKey<N>` slots rather than inventing new fields. If you really need a new typed field, add
   it to `elasticsearch/index-template.json` here first.
4. **Add a test in the app** that compares every field it writes to a copy of this repo's
   `elasticsearch/index-template.json`. RUDRA and Phonetic Validator each have one in `tests/test_logging.py`.

Check a line of the app's output:

```powershell
Get-Content <log_dir>\my-app-events.jsonl -Tail 1 | ConvertFrom-Json | Select-Object '@timestamp', message, @{n='service';e={$_.service.name}}
```

## 2. Ship its events

In this repo:

1. **`stack/.env.example`** (and your `stack/.env`): add `MY_APP_LOG_DIR=<its log folder>`.
2. **`stack/docker-compose.yml`**: add a mount under the `filebeat` service:

   ```yaml
   - "${MY_APP_LOG_DIR:?Set MY_APP_LOG_DIR in .env}:/logs/my-app:ro"
   ```

3. **`stack/filebeat.docker.yml`** and **`filebeat/filebeat.yml`**: add an input. The paths are
   `/logs/my-app/*events.jsonl*` and `${MY_APP_LOG_DIR}/*events.jsonl*`, respectively:

   ```yaml
   - type: filestream
     id: my-app-events
     paths:
       - /logs/my-app/*events.jsonl*
     prospector.scanner.check_interval: 10s
     parsers: *ndjson
     processors: *drop
   ```

The variable name must be the app's key in `kibana/build.py`, upper-cased, with `-` replaced by `_`, plus
`_LOG_DIR`. `tests/test_config.py` checks this.

## 3. Give it dashboards

1. Create `kibana/apps/my_app.py`, using `kibana/apps/phonetic_validator.py` as the model:

   ```python
   from kibana.common import App, count, dashboard, per_day, terms

   APP = App("my-app", "My App")     # service.name, and the title prefix
   NDJSON = "my-app.ndjson"

   def visualizations():
       v = APP.visualization          # every query is limited to service.name : "my-app"
       return [v("myapp-runs-per-day", "My App · Runs per day by outcome", "histogram",
                 [count(), per_day(), terms("event.outcome")], 'event.action : "run.finish"')]

   def saved_searches():
       return []

   def dashboards():
       return [dashboard("myapp-dashboard", "My App · Overview", "How the runs went",
                         [("visualization", "myapp-runs-per-day", 48, 14)])]

   def saved_objects():
       return [*visualizations(), *saved_searches(), *dashboards()]
   ```

   Give every object ID a prefix of the app's own. A test fails if two apps share an ID.

2. Register it in `kibana/build.py`'s `APPS`: `"my-app": my_app`.
3. Build, test, and load it:

   ```powershell
   python -m kibana.build
   python -m unittest discover -s tests -t .
   .\setup.ps1 -KibanaUrl http://localhost:5601 -App my-app
   ```

4. Restart Filebeat (`.\setup.ps1 -RestartFilebeat`, or `docker compose ... --profile shipper up -d` after a
   compose change), run the app, and check with `-Verify`.
5. Add the app to the table in `README.md` and `docs/reference/dashboards.md`, and add a `CHANGELOG.md` entry.

## Checklist

- [ ] The app writes `*events.jsonl` with its own `service.name`
- [ ] The app's test checks its fields against the template
- [ ] Log folder variable, compose mount, and both Filebeat inputs added
- [ ] `kibana/apps/<app>.py` written and registered in `APPS`
- [ ] `python -m kibana.build` run, and tests pass
- [ ] `setup.ps1 -App <app>` run, and `-Verify` lists the app
- [ ] README, dashboards reference, and CHANGELOG updated
