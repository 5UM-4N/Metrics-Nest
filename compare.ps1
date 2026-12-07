<#
.SYNOPSIS
    Compares one app's events in the old and the new Elasticsearch before a migration. Read-only: it only
    searches both clusters.

    Both sides are counted over the same window: from -Days days ago to -LagMinutes minutes ago (so events the
    new Filebeat hasn't shipped yet don't count as missing). It checks:

      1. Events per day and event.action
      2. Dashboard numbers: runs by outcome, items by status, failures by error.code, and the median and p95
         event.duration of each timed step
      3. Field coverage: fields mapped on one side only
      4. A random sample of old events, each looked up in the new cluster and compared field by field

    The app may have a different service.name on each side: RUDRA's old events say youtube-automation
    (-OldService), and Filebeat renames them to its repo name, Project-Rudra (-Service), as they reach the new
    cluster. Sampled events are compared with that rename applied, and without Filebeat's own agent field.

    -User and -Password sign in to both clusters (basic auth); leave them out for a cluster with security off.

    Exit code 0 when everything matches, 1 when something differs, 2 when a cluster can't be read.

.EXAMPLE
    # RUDRA: the old stack (9200) against Metrics-Nest (9201), over the last 90 days.
    .\compare.ps1

.EXAMPLE
    .\compare.ps1 -Days 7 -Samples 200 -ShowAll
#>
[CmdletBinding()]
param(
    [string]$OldUrl = "http://localhost:9200",
    [string]$NewUrl = "http://localhost:9201",
    [string]$OldIndex = "logs-youtube_automation-*",
    [string]$NewIndex = "logs-apps-*",
    [string]$OldService = "youtube-automation",
    [string]$Service = "Project-Rudra",
    [int]$Days = 90,
    [int]$LagMinutes = 15,
    [int]$Samples = 100,
    [double]$DurationTolerance = 0.01,
    [switch]$ShowAll,
    [string]$User = "",
    [string]$Password = "",
    [switch]$SkipCertificateCheck
)

$ErrorActionPreference = "Stop"
$end = [DateTime]::UtcNow.AddMinutes(-$LagMinutes).ToString("o")
$start = [DateTime]::UtcNow.AddDays(-$Days).ToString("o")
$script:differences = 0

# Window() puts this placeholder where the service name goes; Search() fills in each side's name.
$ServiceSlot = "__service.name__"

function Search([string]$Url, [string]$Index, [hashtable]$Body, [string]$Name, [string]$Path = "_search") {
    $json = ($Body | ConvertTo-Json -Depth 30 -Compress).Replace(
        (ConvertTo-Json $ServiceSlot), (ConvertTo-Json $Name))
    $request = @{ Method = "Post"; Uri = "$Url/$Index/$Path"; ContentType = "application/json"; Body = $json }
    if ($User) {
        $pair = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes("${User}:${Password}"))
        $request["Headers"] = @{ Authorization = "Basic $pair" }
    }
    if ($SkipCertificateCheck) { $request["SkipCertificateCheck"] = $true }
    Invoke-RestMethod @request
}

function Window([object[]]$Extra = @()) {
    # The app's events inside the comparison window, plus any extra filters.
    @{ bool = @{ filter = @(
        @{ term = @{ "service.name" = $ServiceSlot } },
        @{ range = @{ "@timestamp" = @{ gte = $start; lt = $end } } }
    ) + $Extra } }
}

function Both([hashtable]$Body) {
    [pscustomobject]@{ Old = Search $OldUrl $OldIndex $Body $OldService; New = Search $NewUrl $NewIndex $Body $Service }
}

function Report([string]$Title, [hashtable]$Old, [hashtable]$New, [scriptblock]$Same = { param($key, $a, $b) $a -eq $b }) {
    $keys = @($Old.Keys + $New.Keys | Sort-Object -Unique)
    $rows = foreach ($key in $keys) {
        $o, $n = $Old[$key], $New[$key]
        $ok = ($null -ne $o) -and ($null -ne $n) -and (& $Same $key $o $n)
        if (-not $ok) { $script:differences++ }
        [pscustomobject]@{ Key = $key; Old = $o; New = $n; Match = if ($ok) { "ok" } else { "DIFF" } }
    }
    $bad = @($rows | Where-Object Match -eq "DIFF")
    Write-Host ""
    Write-Host ("{0}: {1} compared, {2} different" -f $Title, @($rows).Count, $bad.Count) -ForegroundColor ($(if ($bad) { "Yellow" } else { "Green" }))
    $show = if ($ShowAll) { $rows } else { $bad }
    if ($show) { $show | Format-Table -AutoSize | Out-String -Width 220 | Write-Host }
}

function Buckets($Aggregation, [scriptblock]$Value) {
    # A terms (or date_histogram > terms) aggregation as key -> value.
    $map = @{}
    foreach ($b in $Aggregation.buckets) {
        $key = if ($b.key_as_string) { $b.key_as_string } else { "$($b.key)" }
        if ($b.inner) {
            foreach ($i in $b.inner.buckets) { $map["$key | $($i.key)"] = & $Value $i }
        } else {
            $map[$key] = & $Value $b
        }
    }
    $map
}

function Sorted($Value) {
    # The same value with every object's keys sorted: Filebeat doesn't keep key order, so two copies of one
    # event can list their fields differently.
    if ($Value -is [System.Management.Automation.PSCustomObject]) {
        $sorted = [ordered]@{}
        foreach ($p in ($Value.PSObject.Properties | Sort-Object Name)) { $sorted[$p.Name] = Sorted $p.Value }
        return $sorted
    }
    if ($Value -is [System.Collections.IList]) { return , @($Value | ForEach-Object { Sorted $_ }) }
    $Value
}

function Comparable($Source) {
    # An event as JSON with sorted keys and without Filebeat's agent field, whose IDs differ between the old and
    # the new Filebeat.
    Sorted ($Source | Select-Object -Property * -ExcludeProperty agent) | ConvertTo-Json -Depth 30 -Compress
}

function Within([double]$a, [double]$b) {
    if ($a -eq $b) { return $true }
    [math]::Abs($a - $b) -le $DurationTolerance * [math]::Max([math]::Abs($a), [math]::Abs($b))
}

try {
    Write-Host "Comparing service.name '$OldService' in $OldUrl/$OldIndex (old) with '$Service' in $NewUrl/$NewIndex (new)"
    Write-Host "Window: $start to $end (UTC)"

    # 1. Events per day and action.
    $perDay = Both @{ size = 0; query = (Window); aggs = @{ day = @{
        date_histogram = @{ field = "@timestamp"; calendar_interval = "day"; format = "yyyy-MM-dd" }
        aggs = @{ inner = @{ terms = @{ field = "event.action"; size = 500 } } } } } }
    $totals = @{ Old = $perDay.Old.hits.total.value; New = $perDay.New.hits.total.value }
    Write-Host ("Events: {0} old, {1} new" -f $totals.Old, $totals.New)
    if ($perDay.Old.hits.total.relation -eq "gte" -or $perDay.New.hits.total.relation -eq "gte") {
        $exact = @{ Old = (Search $OldUrl $OldIndex @{ query = (Window) } $OldService "_count").count
                    New = (Search $NewUrl $NewIndex @{ query = (Window) } $Service "_count").count }
        Write-Host ("Exact counts: {0} old, {1} new" -f $exact.Old, $exact.New)
    }
    Report "Events per day and action" (Buckets $perDay.Old.aggregations.day { param($b) $b.doc_count }) `
                                       (Buckets $perDay.New.aggregations.day { param($b) $b.doc_count })

    # 2. Dashboard numbers.
    foreach ($check in @(
        @{ Title = "Runs by outcome (run.finish)"; Action = "run.finish"; Field = "event.outcome" },
        @{ Title = "Items by status (item.result)"; Action = "item.result"; Field = "app.item_status" }
    )) {
        $r = Both @{ size = 0; query = (Window @(@{ term = @{ "event.action" = $check.Action } }))
                     aggs = @{ a = @{ terms = @{ field = $check.Field; size = 50; missing = "(none)" } } } }
        Report $check.Title (Buckets $r.Old.aggregations.a { param($b) $b.doc_count }) `
                            (Buckets $r.New.aggregations.a { param($b) $b.doc_count })
    }
    $r = Both @{ size = 0; query = (Window @(@{ term = @{ "event.outcome" = "failure" } }))
                 aggs = @{ a = @{ terms = @{ field = "error.code"; size = 50; missing = "(none)" } } } }
    Report "Failures by error.code" (Buckets $r.Old.aggregations.a { param($b) $b.doc_count }) `
                                    (Buckets $r.New.aggregations.a { param($b) $b.doc_count })

    $r = Both @{ size = 0; query = (Window @(@{ term = @{ "event.dataset" = "method" } }))
                 aggs = @{ a = @{ terms = @{ field = "event.action"; size = 200 }
                                  aggs = @{ p = @{ percentiles = @{ field = "event.duration"; percents = @(50, 95) } } } } } }
    $pct = { param($b) "{0:N0} / {1:N0} ms" -f ($b.p.values.'50.0' / 1e6), ($b.p.values.'95.0' / 1e6) }
    $raw = { param($b) @($b.p.values.'50.0', $b.p.values.'95.0') }
    $oldRaw, $newRaw = (Buckets $r.Old.aggregations.a $raw), (Buckets $r.New.aggregations.a $raw)
    $oldShown, $newShown = (Buckets $r.Old.aggregations.a $pct), (Buckets $r.New.aggregations.a $pct)
    Report "Step time, median / p95" $oldShown $newShown {
        param($key, $a, $b)
        $o, $n = $oldRaw[$key], $newRaw[$key]
        ($null -ne $o) -and ($null -ne $n) -and (Within $o[0] $n[0]) -and (Within $o[1] $n[1])
    }

    # 3. Field coverage.
    $fields = foreach ($side in @(@{ Url = $OldUrl; Index = $OldIndex }, @{ Url = $NewUrl; Index = $NewIndex })) {
        $request = @{ Method = "Get"; Uri = "$($side.Url)/$($side.Index)/_field_caps?fields=*" }
        if ($SkipCertificateCheck) { $request["SkipCertificateCheck"] = $true }
        $caps = Invoke-RestMethod @request
        $map = @{}
        foreach ($p in $caps.fields.PSObject.Properties) {
            if ($p.Name -like "_*") { continue }
            $map[$p.Name] = ($p.Value.PSObject.Properties.Name | Sort-Object) -join ","
        }
        , $map
    }
    Report "Mapped fields (name: type)" $fields[0] $fields[1]

    # 4. Sample events, compared field by field.
    $sample = Search $OldUrl $OldIndex @{ size = $Samples; query = @{ function_score = @{
        query = (Window); random_score = @{ seed = 42; field = "_seq_no" } } } } $OldService
    $missing, $changed = 0, 0
    foreach ($hit in $sample.hits.hits) {
        $doc = $hit._source
        $find = @(@{ term = @{ "@timestamp" = $doc.'@timestamp' } }, @{ term = @{ "event.action" = $doc.event.action } })
        if ($doc.app.run_id) { $find += @{ term = @{ "app.run_id" = $doc.app.run_id } } }
        if ($doc.message) { $find += @{ match_phrase = @{ message = $doc.message } } }
        $find += @{ term = @{ "service.name" = $ServiceSlot } }
        $match = Search $NewUrl $NewIndex @{ size = 5; query = @{ bool = @{ filter = $find } } } $Service
        $doc.service.name = $Service   # the rename Filebeat applies on the way in
        $want = Comparable $doc
        $same = @($match.hits.hits | Where-Object { (Comparable $_._source) -eq $want })
        if (-not $match.hits.hits) {
            $missing++
            Write-Host "  MISSING  $($doc.'@timestamp')  $($doc.event.action)  $($doc.message)"
        } elseif (-not $same) {
            $changed++
            Write-Host "  CHANGED  $($doc.'@timestamp')  $($doc.event.action)  $($doc.message)"
        }
    }
    $script:differences += $missing + $changed
    $count = @($sample.hits.hits).Count
    Write-Host ""
    Write-Host ("Sample: {0} old events, {1} missing in new, {2} with different fields" -f $count, $missing, $changed) `
        -ForegroundColor ($(if ($missing + $changed) { "Yellow" } else { "Green" }))
} catch {
    Write-Error "Couldn't read a cluster: $($_.Exception.Message)" -ErrorAction Continue
    exit 2
}

Write-Host ""
if ($script:differences) {
    Write-Host "$($script:differences) difference(s). See docs/guides/migration.md (Reading the comparison)." -ForegroundColor Yellow
    exit 1
}
Write-Host "Everything matches." -ForegroundColor Green
exit 0
