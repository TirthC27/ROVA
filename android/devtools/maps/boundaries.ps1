<#
.SYNOPSIS
  Fetches the real OSM administrative boundary for each development region that names one
  (regions.json boundary.overpass), with one light Overpass query per region.
.DESCRIPTION
  Politeness: one request per region, a unique User-Agent, exponential backoff on 429/502/504
  (the public instance asks for this), and results are cached in data/boundaries/ so normal runs
  make no requests. Use -Force to refresh.
  Licence: OSM data, (c) OpenStreetMap contributors, ODbL 1.0. The geometry is the relation's
  outer/inner ways assembled into rings and simplified (Douglas-Peucker, ~20 m). Regions with
  boundary = null keep bounds only; no outline is ever invented.
#>
param(
    [switch] $Force,
    # Ad-hoc check of the pipeline on one relation. Writes data/boundaries/check-relation-<id>.geojson,
    # which manifest.ps1 never reads.
    [long] $CheckRelationId = 0,
    [double] $ToleranceDegrees = 0.0002,
    [string] $Endpoint = 'https://overpass-api.de/api/interpreter'
)
. "$PSScriptRoot\lib\common.ps1"

$outDir = New-Dir (Get-DataPath 'boundaries')
$inv = [Globalization.CultureInfo]::InvariantCulture

function Get-Key($p) { '{0:F7},{1:F7}' -f $p[0], $p[1] }

function Join-Rings([System.Collections.ArrayList] $ways) {
    $rings = @()
    while ($ways.Count -gt 0) {
        $ring = New-Object System.Collections.ArrayList
        $first = $ways[0]; $ways.RemoveAt(0)
        foreach ($p in $first) { [void]$ring.Add($p) }
        $guard = 0
        while ((Get-Key $ring[0]) -ne (Get-Key $ring[$ring.Count - 1]) -and $guard -lt 100000) {
            $guard++
            $endKey = Get-Key $ring[$ring.Count - 1]
            $found = $false
            for ($i = 0; $i -lt $ways.Count; $i++) {
                $w = $ways[$i]
                if ((Get-Key $w[0]) -eq $endKey) { for ($j = 1; $j -lt $w.Count; $j++) { [void]$ring.Add($w[$j]) }; $found = $true }
                elseif ((Get-Key $w[$w.Count - 1]) -eq $endKey) { for ($j = $w.Count - 2; $j -ge 0; $j--) { [void]$ring.Add($w[$j]) }; $found = $true }
                if ($found) { $ways.RemoveAt($i); break }
            }
            if (-not $found) { throw 'Boundary ways do not form a closed ring; refusing to guess an outline.' }
        }
        $rings += , $ring.ToArray()
    }
    return $rings
}

function Get-PerpDistance($p, $a, $b) {
    $dx = $b[0] - $a[0]; $dy = $b[1] - $a[1]
    if ($dx -eq 0 -and $dy -eq 0) { return [Math]::Sqrt([Math]::Pow($p[0] - $a[0], 2) + [Math]::Pow($p[1] - $a[1], 2)) }
    return [Math]::Abs($dy * $p[0] - $dx * $p[1] + $b[0] * $a[1] - $b[1] * $a[0]) / [Math]::Sqrt($dx * $dx + $dy * $dy)
}

function Invoke-Simplify($points, [double] $tolerance) {
    # Iterative Douglas-Peucker (no recursion limits in PowerShell).
    $n = $points.Count
    if ($n -le 4) { return $points }
    $keep = New-Object bool[] $n
    $keep[0] = $true; $keep[$n - 1] = $true
    $stack = New-Object System.Collections.Stack
    $stack.Push(@(0, ($n - 1)))
    while ($stack.Count -gt 0) {
        $seg = $stack.Pop(); $s = $seg[0]; $e = $seg[1]
        $maxD = 0.0; $idx = -1
        for ($i = $s + 1; $i -lt $e; $i++) {
            $d = Get-PerpDistance $points[$i] $points[$s] $points[$e]
            if ($d -gt $maxD) { $maxD = $d; $idx = $i }
        }
        if ($idx -ge 0 -and $maxD -gt $tolerance) { $keep[$idx] = $true; $stack.Push(@($s, $idx)); $stack.Push(@($idx, $e)) }
    }
    $out = @()
    for ($i = 0; $i -lt $n; $i++) { if ($keep[$i]) { $out += , @([Math]::Round($points[$i][0], 5), [Math]::Round($points[$i][1], 5)) } }
    return $out
}

function Test-PointInRing($pt, $ring) {
    $inside = $false
    $j = $ring.Count - 1
    for ($i = 0; $i -lt $ring.Count; $i++) {
        $xi = $ring[$i][0]; $yi = $ring[$i][1]; $xj = $ring[$j][0]; $yj = $ring[$j][1]
        if ((($yi -gt $pt[1]) -ne ($yj -gt $pt[1])) -and ($pt[0] -lt ($xj - $xi) * ($pt[1] - $yi) / ($yj - $yi) + $xi)) { $inside = -not $inside }
        $j = $i
    }
    return $inside
}

function Get-Tag($element, [string] $key) {
    if (-not $element.PSObject.Properties['tags']) { return $null }
    $p = $element.tags.PSObject.Properties[$key]
    if ($p) { return $p.Value } else { return $null }
}

function Invoke-Overpass([string] $query) {
    $delay = 5
    for ($attempt = 1; $attempt -le 5; $attempt++) {
        try {
            return Invoke-RestMethod -Method Post -Uri $Endpoint -Headers @{ 'User-Agent' = $script:UserAgent } -Body @{ data = $query } -TimeoutSec 180
        } catch {
            $status = $null
            if ($_.Exception.Response) { $status = [int]$_.Exception.Response.StatusCode }
            if ($attempt -eq 5 -or ($status -and $status -notin @(429, 502, 503, 504))) { throw }
            Write-Host "  Overpass busy ($status); retrying in ${delay}s (attempt $attempt/5)"
            Start-Sleep -Seconds $delay
            $delay *= 2
        }
    }
}

$work = @((Read-Regions).regions)
if ($CheckRelationId -gt 0) {
    $work = @([pscustomobject]@{ id = "check-relation-$CheckRelationId"; name = "relation $CheckRelationId"; boundary = [pscustomobject]@{ overpass = "relation(id:$CheckRelationId);" } })
}
foreach ($r in $work) {
    $target = Join-Path $outDir "$($r.id).geojson"
    if (-not $r.boundary) { Write-Host "$($r.name): bounds only (no administrative boundary corresponds to this region)"; continue }
    if ((Test-Path $target) -and -not $Force) { Write-Host "$($r.name): cached $target"; continue }
    Write-Host "$($r.name): querying Overpass ..."
    $query = "[out:json][timeout:120];$($r.boundary.overpass)out geom;"
    $resp = Invoke-Overpass $query
    $relations = @($resp.elements | Where-Object { $_.type -eq 'relation' })
    if ($relations.Count -ne 1) { throw "$($r.name): expected exactly one relation, got $($relations.Count). Refine the Overpass selector." }
    $rel = $relations[0]
    $outerWays = New-Object System.Collections.ArrayList
    $innerWays = New-Object System.Collections.ArrayList
    foreach ($m in $rel.members) {
        if ($m.type -ne 'way' -or -not $m.PSObject.Properties['geometry']) { continue }
        $pts = @($m.geometry | ForEach-Object { , @([double]$_.lon, [double]$_.lat) })
        if ($m.role -eq 'inner') { [void]$innerWays.Add($pts) } else { [void]$outerWays.Add($pts) }
    }
    $outer = @(Join-Rings $outerWays | ForEach-Object { , (Invoke-Simplify $_ $ToleranceDegrees) })
    $inner = @(Join-Rings $innerWays | ForEach-Object { , (Invoke-Simplify $_ $ToleranceDegrees) })
    $polygons = @()
    foreach ($o in $outer) {
        $holes = @($inner | Where-Object { Test-PointInRing $_[0] $o })
        $polygons += , (@(, $o) + $holes)
    }
    $geometry = if ($polygons.Count -eq 1) { @{ type = 'Polygon'; coordinates = $polygons[0] } } else { @{ type = 'MultiPolygon'; coordinates = $polygons } }
    $allPts = @($outer | ForEach-Object { $_ })
    $lons = $allPts | ForEach-Object { $_[0] }; $lats = $allPts | ForEach-Object { $_[1] }
    $feature = [ordered]@{
        type = 'Feature'
        properties = [ordered]@{
            name = (Get-Tag $rel 'name')
            'name:en' = (Get-Tag $rel 'name:en')
            admin_level = (Get-Tag $rel 'admin_level')
            osm_id = "relation/$($rel.id)"
            wikidata = (Get-Tag $rel 'wikidata')
            source = 'OpenStreetMap via Overpass API'
            attribution = '(c) OpenStreetMap contributors'
            license = 'ODbL-1.0'
            simplified_tolerance_degrees = $ToleranceDegrees
            fetched_at = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')
            osm_base = $resp.osm3s.timestamp_osm_base
        }
        bbox = @(($lons | Measure-Object -Minimum).Minimum, ($lats | Measure-Object -Minimum).Minimum, ($lons | Measure-Object -Maximum).Maximum, ($lats | Measure-Object -Maximum).Maximum)
        geometry = $geometry
    }
    Write-Utf8File $target (ConvertTo-JsonText $feature)
    $pointCount = ($outer | ForEach-Object { $_.Count } | Measure-Object -Sum).Sum
    Write-Host ("  relation/{0}: {1} outer ring(s), {2} hole(s), {3} points after simplification, bbox {4}" -f $rel.id, $outer.Count, $inner.Count, $pointCount, (($feature.bbox | ForEach-Object { $_.ToString($inv) }) -join ','))
}
