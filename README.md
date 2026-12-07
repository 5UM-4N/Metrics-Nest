# Metrics-Nest

One Elasticsearch, Kibana, and Filebeat setup for every app on this host. Each app writes Elastic Common
Schema (ECS) events to its own `*events.jsonl` files. Filebeat ships them all to one data stream,
`logs-apps-default`, and Kibana shows each app's dashboards, which are filtered by `service.name`.

Every app writes its logs to **`D:\Work\App Logs\<RepoName>\Logs`**, named after its repo. One Filebeat input reads them all, so a
new app only needs its own folder there.

| App | `service.name` | Logs folder | Dashboards |
|---|---|---|---|
| RUDRA | `youtube-automation` | `App Logs\Project-Rudra\Logs` | 7: daily operations, pipeline, models, APIs and errors, backlog, uploads, validation |
| Phonetic Validator | `phonetic-validator` | `App Logs\Phonetic-Validator\Logs` | 2: runs and words; LLM, dictionaries, and errors |

## Quick start (local Docker)

```powershell
cd stack
Copy-Item .env.example .env        # APP_LOGS_ROOT defaults to D:\Work\App Logs
docker compose up -d
cd ..
.\setup.ps1 -ElasticUrl http://localhost:9200 -KibanaUrl http://localhost:5601
docker compose -f stack\docker-compose.yml --profile shipper up -d
.\setup.ps1 -ElasticUrl http://localhost:9200 -Verify
```

Then open <http://localhost:5601>, go to **Dashboards**, and search for an app's name.

Moving from RUDRA's own `deploy/elastic` stack? Follow [Migrate from RUDRA's stack](docs/guides/setup.md#migrate-from-rudras-stack):
it keeps the indexed events.

## Repository layout

```text
stack/            docker-compose.yml, .env.example, filebeat.docker.yml   the local Docker stack
filebeat/         filebeat.yml                                            Filebeat installed on the host
elasticsearch/    index-template.json, ilm-policy.json                    the shared schema and retention
kibana/           common.py, apps/<app>.py, build.py                      the dashboard builder
kibana/objects/   <app>.ndjson                                            built saved objects (committed)
setup.ps1                                                                 loads all of it, checks events arrive
tests/                                                                    config and dashboard checks
docs/                                                                     guides and reference
```

## Documentation

| Doc | For |
|---|---|
| [Setup](docs/guides/setup.md) | Running the stack, loading everything, and migrating from RUDRA's stack |
| [Onboarding an app](docs/guides/onboarding.md) | Adding a new app: its events, Filebeat input, and dashboards |
| [Development](docs/guides/development.md) | Changing dashboards or the template, and running the tests |
| [Event schema](docs/reference/event-schema.md) | The fields every app writes |
| [Configuration](docs/reference/configuration.md) | Names, environment variables, and `setup.ps1` switches |
| [Dashboards](docs/reference/dashboards.md) | What each app's dashboards show |
| [Runbook](docs/operations/runbook.md) | Day-to-day checks and troubleshooting |
| [Architecture](docs/architecture/overview.md) | How the pieces fit, and the decisions behind them |
| [Changes for app repos](docs/operations/app-repo-changes.md) | Follow-ups in RUDRA and Phonetic Validator that this repo doesn't make |

## Tests

```powershell
python -m unittest discover -s tests -t .
```
