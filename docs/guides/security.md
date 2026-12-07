---
title: Security, passwords, and API keys
last_updated: 2026-12-07
---

[Docs](../INDEX.md) › Guides › Security

# Security, passwords, and API keys

## The local Docker stack

The stack in `stack/` is for this PC only. Its ports are bound to `127.0.0.1`, so other machines can't
reach them. Security is on, over plain HTTP (no TLS):

| User | Password (`stack/.env`) | Used by |
|---|---|---|
| `elastic` | `ELASTIC_PASSWORD`, default `changeme` | Kibana's no-login access, `setup.ps1`, `compare.ps1`, `curl.exe`, and the docker Filebeat |
| `kibana_system` | `KIBANA_PASSWORD`, default `changeme` | Kibana's own connection to Elasticsearch |

Kibana has no login page: [`stack/kibana.yml`](../../stack/kibana.yml) signs you in as `elastic` with
`ELASTIC_PASSWORD` (Kibana's anonymous provider), so <http://localhost:5602> opens straight in, with full
rights. Elasticsearch on port 9201 still needs the password. Anything on this PC that can open Kibana can
use it as `elastic`. To bring the login page back, replace the `anonymous.anonymous1` block in
`kibana.yml` with `basic.basic1: { order: 0 }`.

`ELASTIC_PASSWORD` sets `elastic`'s password only on the very first start, when the data volume is new.
The one-shot `passwords` service (`mn-passwords`) sets `kibana_system`'s password every time the stack
starts, then exits.

To change `elastic`'s password later, change it in Elasticsearch (below), then put the new one in
`stack/.env` and run `docker compose -f stack\docker-compose.yml --profile shipper up -d` so Filebeat and
the health check use it. To change `kibana_system`'s, edit `KIBANA_PASSWORD` and run the same command.

Before binding the ports to anything but `127.0.0.1`, set real passwords and add TLS. To ship logs to a
shared or cloud Elasticsearch, use an installed Filebeat with an API key
([Setup › Installed Filebeat](setup.md#installed-filebeat-windows-service)).

## Change the `elastic` password

Use one of these. On the docker stack, use `http://localhost:9201` and the current password (`changeme`).

**Command line (recommended).** Run it from Elasticsearch's `bin` folder if it isn't on your `PATH`:

```powershell
elasticsearch-reset-password -u elastic --interactive
# On the docker stack:
docker exec -it mn-elasticsearch bin/elasticsearch-reset-password -u elastic --interactive --url http://localhost:9200
```

**REST API:**

```powershell
$old  = Read-Host "Current password" -AsSecureString
$new  = Read-Host "New password" -AsSecureString
$cred = [pscredential]::new("elastic", $old)
Invoke-RestMethod -Method Post -Uri "https://es.example:9200/_security/user/elastic/_password" `
    -Authentication Basic -Credential $cred -ContentType "application/json" `
    -Body (@{ password = [pscredential]::new("x", $new).GetNetworkCredential().Password } | ConvertTo-Json)
```

**Kibana:** sign in as `elastic`, go to **☰ → Stack Management → Security → Users**, open `elastic`, and
choose **Change password**.

## Create API keys

Prefer API keys to passwords: each one is scoped to what it needs and can be revoked on its own. Create
them in Kibana under **☰ → Stack Management → Security → API keys → Create API key**, or with
`POST /_security/api_key`.

| Key for | Needs |
|---|---|
| Filebeat | Write to `logs-apps-*` (`create_doc`, `auto_configure` on the indices; `monitor` on the cluster) |
| `setup.ps1` | `manage_ilm` and `manage_index_templates` on the cluster, read on `logs-apps-*` for `-Verify`, and Kibana saved-object rights for the import |

Keep keys out of git. Store them in a password manager, or in the Filebeat service's environment.

## Use the credentials

`setup.ps1` takes `-ApiKey`, or reads `ES_API_KEY` from the environment. `-User` and `-Password` work too.
An API key wins if both are given. `compare.ps1` takes `-User` and `-Password`.

On the docker stack:

```powershell
.\setup.ps1 -ElasticUrl http://localhost:9201 -KibanaUrl http://localhost:5602 -User elastic -Password changeme -Verify
```

On another cluster, with an API key:

```powershell
$env:ES_API_KEY = "<id:key>"
.\setup.ps1 -ElasticUrl https://es.example:9200 -KibanaUrl https://kibana.example:5601 -Verify
```

Add `-SkipCertificateCheck` for a self-signed certificate.

The installed Filebeat ([`filebeat/filebeat.yml`](../../filebeat/filebeat.yml)) reads `ES_HOSTS` and
`ES_API_KEY` from its environment. It has no password setting, so give it an API key.
