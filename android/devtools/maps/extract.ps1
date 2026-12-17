<#
.SYNOPSIS
  Extracts small regional PMTiles subsets from the published Protomaps basemap build.
.DESCRIPTION
  Permission: https://docs.protomaps.com/basemaps/downloads documents `pmtiles extract` for
  partial downloads of the daily builds ("To download a cutout of a specific region ... see the
  CLI's extract command") and asks users not to hotlink the builds but to copy the tileset to
  their own storage. That is what this script does: one remote extract of the combined
  development area (HTTP range requests, 4 threads), then purely local per-region extracts. The
  app never reads build.protomaps.com; it reads the copies served by ./serve.ps1.
  Licence: the tiles are an ODbL Produced Work of OpenStreetMap; attribution
  "(c) OpenStreetMap contributors" is required wherever they are displayed.

  Outputs (gitignored):
    data/tiles/rova-dev-combined.pmtiles   both regions, used by the online dev style
    data/tiles/<slug>-<version>.pmtiles    one offline package per region
    data/build-info.json                   source build, version, sizes, sha256
.EXAMPLE
  ./extract.ps1                 # latest daily build
  ./extract.ps1 -Build 20261217 # pin a build date
#>
param(
    [string] $Build,
    [int] $MaxZoom = 0,
    [switch] $Force
)
. "$PSScriptRoot\lib\common.ps1"

$pmtiles = Get-PmtilesExe
$regions = Read-Regions
if ($MaxZoom -le 0) { $MaxZoom = [int] $regions.maxzoom }
if ($MaxZoom -gt 15) { throw 'The Protomaps basemap build has max zoom 15.' }

if (-not $Build) {
    Write-Host 'Resolving the latest Protomaps daily build ...'
    $builds = Invoke-RestMethod -Headers @{ 'User-Agent' = $script:UserAgent } -Uri 'https://build-metadata.protomaps.dev/builds.json'
    $latestBuild = $builds | Sort-Object key | Select-Object -Last 1
    $Build = $latestBuild.key -replace '\.pmtiles$', ''
    $schemaVersion = $latestBuild.version
} else {
    $schemaVersion = $null
}
$sourceUrl = "https://build.protomaps.com/$Build.pmtiles"
$version = "$Build-z$MaxZoom"
Write-Host "Source: $sourceUrl (package version $version)"

$tilesDir = New-Dir (Get-DataPath 'tiles')
$combined = Join-Path $tilesDir 'rova-dev-combined.pmtiles'
$regionGeoJson = Join-Path $tilesDir 'dev-area.geojson'

# MultiPolygon of every development bbox, so one remote extract covers all regions.
$polygons = @()
foreach ($r in $regions.regions) {
    $w = [double]$r.bbox[0]; $s = [double]$r.bbox[1]; $e = [double]$r.bbox[2]; $n = [double]$r.bbox[3]
    $polygons += , @(, @(@($w, $s), @($e, $s), @($e, $n), @($w, $n), @($w, $s)))
}
$area = @{ type = 'Feature'; properties = @{ name = 'ROVA development area' }; geometry = @{ type = 'MultiPolygon'; coordinates = $polygons } }
Write-Utf8File $regionGeoJson (ConvertTo-JsonText $area)

$infoPath = Get-DataPath 'build-info.json'
$previous = if (Test-Path $infoPath) { Read-JsonFile $infoPath } else { $null }
if ($Force -or -not (Test-Path $combined) -or -not $previous -or $previous.version -ne $version) {
    Write-Host "Remote extract (range requests) -> $combined"
    $tmp = "$combined.tmp"
    if (Test-Path $tmp) { Remove-Item $tmp -Force }
    & $pmtiles extract $sourceUrl $tmp "--region=$regionGeoJson" "--maxzoom=$MaxZoom" '--download-threads=4'
    if ($LASTEXITCODE -ne 0) { throw "pmtiles extract failed ($LASTEXITCODE)" }
    Move-Item -Force $tmp $combined
} else {
    Write-Host "Combined extract for $version already present; use -Force to re-download."
}

$packages = @()
foreach ($r in $regions.regions) {
    $bbox = ($r.bbox | ForEach-Object { ([double]$_).ToString([Globalization.CultureInfo]::InvariantCulture) }) -join ','
    $out = Join-Path $tilesDir "$($r.slug)-$version.pmtiles"
    if ($Force -or -not (Test-Path $out)) {
        Write-Host "Local extract $($r.name) [$bbox] -> $out"
        $tmp = "$out.tmp"
        if (Test-Path $tmp) { Remove-Item $tmp -Force }
        & $pmtiles extract $combined $tmp "--bbox=$bbox" "--maxzoom=$MaxZoom"
        if ($LASTEXITCODE -ne 0) { throw "pmtiles extract failed for $($r.slug) ($LASTEXITCODE)" }
        Move-Item -Force $tmp $out
    }
    & $pmtiles verify $out | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "pmtiles verify failed for $out" }
    $item = Get-Item $out
    $packages += [ordered]@{ region_id = $r.id; slug = $r.slug; file = "tiles/$($item.Name)"; size_bytes = $item.Length; sha256 = (Get-Sha256Hex $out) }
    Write-Host ("  {0}: {1:N2} MB" -f $item.Name, ($item.Length / 1MB))
}
# Remove packages of older versions so the data folder stays small.
Get-ChildItem $tilesDir -Filter '*.pmtiles' | Where-Object { $_.Name -ne 'rova-dev-combined.pmtiles' -and $_.Name -notlike "*-$version.pmtiles" } | Remove-Item -Force

$combinedItem = Get-Item $combined
$info = [ordered]@{
    source_url = $sourceUrl
    build = $Build
    basemap_schema_version = $schemaVersion
    version = $version
    maxzoom = $MaxZoom
    extracted_at = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')
    pmtiles_cli = (& $pmtiles version 2>&1 | Select-Object -First 1).ToString()
    combined = [ordered]@{ file = 'tiles/rova-dev-combined.pmtiles'; size_bytes = $combinedItem.Length; sha256 = (Get-Sha256Hex $combined) }
    packages = $packages
    attribution = 'Protomaps, (c) OpenStreetMap contributors (ODbL)'
}
Write-Utf8File $infoPath (ConvertTo-JsonText $info)
Write-Host ("combined: {0:N2} MB" -f ($combinedItem.Length / 1MB))
Write-Host "build info: $infoPath"
