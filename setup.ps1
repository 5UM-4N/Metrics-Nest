<#
.SYNOPSIS
    Sets up and refreshes the shared app events in Elasticsearch, Kibana, and Filebeat.

    With -ElasticUrl: the 90-day ILM policy (apps-events-90d) and the index template (apps-events) for the
    shared data stream logs-apps-default.
    With -KibanaUrl: each app's saved objects from kibana\objects\<app>.ndjson: the shared data view
    "All apps events" (event.duration shown in milliseconds) and the app's visualizations, saved searches, and
    dashboards. -App limits it to some apps; -SkipKibanaObjects skips it. Running it again updates everything
    in place (fixed IDs), so run it after every update of this repo.

    Optional steps, after those:
      -FilebeatConfig <path>  Replace an installed Filebeat's config with filebeat\filebeat.yml (every app's
                              input, writing to logs-apps-default). The old file is kept as <path>.bak. The
                              docker stack uses stack\filebeat.docker.yml, which needs no step.
      -RestartFilebeat        Restart Filebeat so it reads the new config: the Windows service "filebeat" (needs
                              an administrator PowerShell), else the docker container mn-filebeat.
      -Verify                 Count each app's events in the last 24 hours, by service.name, to check they arrive.

    The local docker stack (stack\docker-compose.yml) listens on 127.0.0.1:9201 (Elasticsearch) and
    127.0.0.1:5602 (Kibana), over HTTP with security on: user elastic, password ELASTIC_PASSWORD from
    stack\.env (default changeme). Use your own URLs and credentials for any other cluster.

.EXAMPLE
    # The local docker stack, then check events arrive.
    .\setup.ps1 -ElasticUrl http://localhost:9201 -KibanaUrl http://localhost:5602 -User elastic -Password changeme -Verify

.EXAMPLE
    # Another cluster: an API key (also read from $env:ES_API_KEY) instead of a user and password.
    $env:ES_API_KEY = "<base64 id:key>"
    .\setup.ps1 -ElasticUrl https://es.example:9200 -KibanaUrl https://kibana.example:5601

.EXAMPLE
    # Everything after an update of this repo: Elasticsearch, Kibana, the installed Filebeat, then a check.
    .\setup.ps1 -ElasticUrl http://localhost:9201 -KibanaUrl http://localhost:5602 -User elastic -Password changeme `
        -FilebeatConfig "C:\Program Files\Filebeat\filebeat.yml" -RestartFilebeat -Verify

.EXAMPLE
    # The docker stack after an update: its Filebeat config needs no step, so only restart it.
    .\setup.ps1 -ElasticUrl http://localhost:9201 -KibanaUrl http://localhost:5602 -User elastic -Password changeme `
        -RestartFilebeat -Verify

.EXAMPLE
    # Only one app's dashboards, after changing them.
    .\setup.ps1 -KibanaUrl http://localhost:5602 -User elastic -Password changeme -App rudra

.EXAMPLE
    # An installed Filebeat; -WhatIf shows what would change.
    .\setup.ps1 -FilebeatConfig "C:\Program Files\Filebeat\filebeat.yml" -RestartFilebeat -WhatIf
#>
[CmdletBinding(SupportsShouldProcess)]
param(
    [string]$ElasticUrl = "",
    [string]$KibanaUrl = "",
    [string]$ApiKey = $env:ES_API_KEY,
    [string]$User = "",
    [string]$Password = "",
    [string[]]$App = @(),
    [switch]$SkipCertificateCheck,
    [switch]$SkipKibanaObjects,
    [string]$FilebeatConfig = "",
    [switch]$RestartFilebeat,
    [switch]$Verify
)

$ErrorActionPreference = "Stop"
$here = $PSScriptRoot
$objects = Join-Path $here "kibana\objects"

if (-not ($ElasticUrl -or $KibanaUrl -or $FilebeatConfig -or $RestartFilebeat)) {
    throw "Nothing to do: pass -ElasticUrl and -KibanaUrl, or a Filebeat step (see Get-Help $PSCommandPath)"
}
if ($Verify -and -not $ElasticUrl) { throw "-Verify needs -ElasticUrl" }

$headers = @{ "Content-Type" = "application/json"; "kbn-xsrf" = "true" }
if ($ApiKey) {
    $headers["Authorization"] = "ApiKey $ApiKey"
} elseif ($User) {
    $pair = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes("${User}:${Password}"))
    $headers["Authorization"] = "Basic $pair"
}

function Invoke-Elastic([string]$Method, [string]$Url, [string]$Body) {
    $request = @{ Method = $Method; Uri = $Url; Headers = $headers }
    if ($Body) { $request["Body"] = $Body }
    if ($SkipCertificateCheck) { $request["SkipCertificateCheck"] = $true }
    Invoke-RestMethod @request
}

function Send([string]$Method, [string]$Url, [string]$File) {
    $body = Get-Content -Raw -Encoding UTF8 (Join-Path $here $File)
    if ($PSCmdlet.ShouldProcess($Url, "$Method $File")) {
        Invoke-Elastic $Method $Url $body | Out-Null
        Write-Host "OK  $Method $Url"
    }
}

function Import-SavedObjects([string]$Path) {
    $url = "$KibanaUrl/api/saved_objects/_import?overwrite=true"
    $name = Split-Path $Path -Leaf
    if (-not $PSCmdlet.ShouldProcess($url, "POST $name")) { return }
    if ($PSVersionTable.PSVersion.Major -ge 7) {
        $request = @{ Method = "Post"; Uri = $url; Form = @{ file = Get-Item $Path }
                      Headers = @{ "kbn-xsrf" = "true" } }
        if ($headers["Authorization"]) { $request.Headers["Authorization"] = $headers["Authorization"] }
        if ($SkipCertificateCheck) { $request["SkipCertificateCheck"] = $true }
        $result = Invoke-RestMethod @request
    } else {
        # Windows PowerShell 5.1 has no -Form: use curl.exe for the multipart upload.
        $curl = @("-s", "-X", "POST", $url, "-H", "kbn-xsrf: true", "--form", "file=@$Path")
        if ($headers["Authorization"]) { $curl += @("-H", "Authorization: $($headers["Authorization"])") }
        if ($SkipCertificateCheck) { $curl += "-k" }
        $result = (& curl.exe @curl) | ConvertFrom-Json
    }
    if (-not $result.success) {
        $result.errors | ForEach-Object { Write-Warning "$($_.type) $($_.id): $($_.error.type) $($_.error.message)" }
        throw "Kibana imported $($result.successCount) objects of $name with errors (see above)"
    }
    Write-Host "OK  POST $url ($name, $($result.successCount) objects)"
}

function Get-AppFiles {
    $files = @(Get-ChildItem -Path $objects -Filter *.ndjson | Sort-Object Name)
    if ($App) {
        $unknown = @($App | Where-Object { -not (Test-Path (Join-Path $objects "$_.ndjson")) })
        if ($unknown) { throw "No kibana\objects\<app>.ndjson for: $($unknown -join ', '). Apps: $(($files | ForEach-Object BaseName) -join ', ')" }
        $files = @($files | Where-Object { $App -contains $_.BaseName })
    }
    $files
}

function Update-FilebeatConfig([string]$Path) {
    $source = Join-Path $here "filebeat\filebeat.yml"
    if (-not (Test-Path -LiteralPath (Split-Path $Path -Parent) -PathType Container)) {
        throw "No folder for $Path. Point -FilebeatConfig at the filebeat.yml your Filebeat uses"
    }
    if ((Test-Path -LiteralPath $Path) -and ((Get-FileHash $Path).Hash -eq (Get-FileHash $source).Hash)) {
        Write-Host "OK  $Path is already filebeat\filebeat.yml"
        return
    }
    if ($PSCmdlet.ShouldProcess($Path, "Replace with filebeat\filebeat.yml (backup: $Path.bak)")) {
        if (Test-Path -LiteralPath $Path) { Copy-Item -LiteralPath $Path -Destination "$Path.bak" -Force }
        Copy-Item -LiteralPath $source -Destination $Path -Force
        Write-Host "OK  $Path now has every app's input (the old file is $Path.bak)"
        Write-Host "    Set APP_LOGS_ROOT, ES_HOSTS, and ES_API_KEY for the Filebeat service"
    }
}

function Restart-Filebeat {
    $service = Get-Service -Name filebeat -ErrorAction SilentlyContinue
    if ($service) {
        if ($PSCmdlet.ShouldProcess("Windows service filebeat", "Restart")) {
            try {
                Restart-Service -Name filebeat
            } catch {
                throw "Couldn't restart the filebeat service ($($_.Exception.Message)); run this from an administrator PowerShell"
            }
            Write-Host "OK  Restarted the filebeat service"
        }
        return
    }
    $docker = Get-Command docker -ErrorAction SilentlyContinue
    if ($docker -and (& docker ps -a --filter "name=^mn-filebeat$" --format "{{.Names}}" 2>$null) -eq "mn-filebeat") {
        if ($PSCmdlet.ShouldProcess("docker container mn-filebeat", "Restart")) {
            & docker restart mn-filebeat | Out-Null
            if ($LASTEXITCODE -ne 0) { throw "docker restart mn-filebeat failed" }
            Write-Host "OK  Restarted the mn-filebeat container"
        }
        return
    }
    Write-Warning "No Filebeat to restart: no Windows service 'filebeat' and no docker container mn-filebeat. Restart yours by hand"
}

function Test-Events {
    $url = "$ElasticUrl/logs-apps-*/_search"
    $query = '{"size": 0, "query": {"range": {"@timestamp": {"gte": "now-24h"}}},
               "aggs": {"apps": {"terms": {"field": "service.name", "size": 50}}}}'
    try {
        $result = Invoke-Elastic Post $url $query
    } catch {
        Write-Warning "Couldn't search logs-apps-* ($($_.Exception.Message)); has Filebeat sent any events yet?"
        return
    }
    $buckets = @($result.aggregations.apps.buckets)
    if (-not $buckets) {
        Write-Warning "No events in the last 24 hours: check Filebeat is running and each app writes to <APP_LOGS_ROOT>\<RepoName>\Logs"
        return
    }
    foreach ($bucket in $buckets) { Write-Host ("OK  {0,-24} {1} event(s) in the last 24 hours" -f $bucket.key, $bucket.doc_count) }
}

if ($ElasticUrl) {
    Send PUT "$ElasticUrl/_ilm/policy/apps-events-90d"  "elasticsearch\ilm-policy.json"
    Send PUT "$ElasticUrl/_index_template/apps-events"  "elasticsearch\index-template.json"
}
if ($KibanaUrl -and -not $SkipKibanaObjects) {
    foreach ($file in Get-AppFiles) { Import-SavedObjects $file.FullName }
}
if ($FilebeatConfig) { Update-FilebeatConfig $FilebeatConfig }
if ($RestartFilebeat) { Restart-Filebeat }
if ($Verify) {
    if ($RestartFilebeat -and -not $WhatIfPreference) { Start-Sleep -Seconds 15 }   # Filebeat reads every 10 s
    Test-Events
}

Write-Host ""
if (-not ($FilebeatConfig -or $RestartFilebeat)) {
    Write-Host "Next: start Filebeat: docker compose -f stack\docker-compose.yml --profile shipper up -d, or rerun with"
    Write-Host "-FilebeatConfig <its filebeat.yml> -RestartFilebeat for an installed one."
}
Write-Host "Open Kibana (http://localhost:5602 for the docker stack) > Dashboards and search for an app's label (RUDRA)."
