<#
.SYNOPSIS
  Generates the DEBUG-ONLY region catalog and per-region manifests for the local dev server.
.DESCRIPTION
  Field names follow the map manifest fields of the shared contract draft (snake_case,
  /maps/regions and /maps/regions/{id}/manifest): region id, name, bounds, boundary GeoJSON (only
  when a real OSM boundary was fetched by ./boundaries.ps1, otherwise null), version, format
  "pmtiles", size_bytes, sha256, download_url, attribution and license. Sizes and checksums are
  computed from the real files in data/tiles. Nothing here is production data.

  Outputs (served by ./serve.ps1):
    data/regions/catalog.json             GET http://10.0.2.2:8090/regions/catalog.json
    data/regions/<id>/manifest.json       GET http://10.0.2.2:8090/regions/<id>/manifest.json
    data/packages/<id>/<version>.pmtiles  download_url target (hard link or copy of data/tiles/...)
.EXAMPLE
  ./manifest.ps1
  ./manifest.ps1 -ExpiresInMinutes 5   # adds ?expires=<unix> to download URLs (expiry tests)
#>
param(
    [string] $DevHost = '10.0.2.2',
    [int] $Port = 8090,
    [int] $ExpiresInMinutes = 0
)
. "$PSScriptRoot\lib\common.ps1"

$infoPath = Get-DataPath 'build-info.json'
if (-not (Test-Path $infoPath)) { throw 'data/build-info.json missing. Run ./extract.ps1 first.' }
$info = Read-JsonFile $infoPath
$regions = Read-Regions
$base = "http://${DevHost}:$Port"
$attribution = 'Protomaps ' + [char]0xA9 + ' OpenStreetMap contributors'
$license = 'ODbL-1.0 (OpenStreetMap data, https://www.openstreetmap.org/copyright)'
$regionsDir = New-Dir (Get-DataPath 'regions')

$items = @()
foreach ($r in $regions.regions) {
    $pkg = $info.packages | Where-Object { $_.region_id -eq $r.id } | Select-Object -First 1
    if (-not $pkg) { throw "No extracted package for $($r.name). Run ./extract.ps1." }
    $tileFile = Get-DataPath ($pkg.file -replace '/', '\')
    $size = (Get-Item $tileFile).Length
    $sha = Get-Sha256Hex $tileFile
    if ($sha -ne $pkg.sha256) { throw "Checksum of $tileFile changed since extraction; re-run ./extract.ps1." }

    # Serve the package under a stable per-region path.
    $pkgDir = New-Dir (Get-DataPath "packages\$($r.id)")
    $pkgFile = Join-Path $pkgDir "$($info.version).pmtiles"
    if (-not (Test-Path $pkgFile) -or (Get-Item $pkgFile).Length -ne $size) {
        if (Test-Path $pkgFile) { Remove-Item $pkgFile -Force }
        try { New-Item -ItemType HardLink -Path $pkgFile -Target $tileFile | Out-Null } catch { Copy-Item $tileFile $pkgFile }
    }
    Get-ChildItem $pkgDir -Filter '*.pmtiles' | Where-Object { $_.FullName -ne $pkgFile } | Remove-Item -Force

    $boundaryPath = Get-DataPath "boundaries\$($r.id).geojson"
    $boundary = $null
    $boundarySource = $null
    if ($r.boundary -and (Test-Path $boundaryPath)) {
        $feature = Read-JsonFile $boundaryPath
        $boundary = $feature.geometry
        $boundarySource = [ordered]@{ osm_id = $feature.properties.osm_id; attribution = $feature.properties.attribution; license = $feature.properties.license; fetched_at = $feature.properties.fetched_at }
    } elseif ($r.boundary) {
        Write-Host "$($r.name): boundary not fetched (run ./boundaries.ps1); publishing bounds only."
    }

    $downloadUrl = "$base/packages/$($r.id)/$($info.version).pmtiles"
    $expiresAt = $null
    if ($ExpiresInMinutes -gt 0) {
        $exp = [DateTimeOffset]::UtcNow.AddMinutes($ExpiresInMinutes)
        $downloadUrl += "?expires=$($exp.ToUnixTimeSeconds())"
        $expiresAt = $exp.ToString('yyyy-MM-ddTHH:mm:ssZ')
    }
    $bounds = [ordered]@{ south = [double]$r.bbox[1]; west = [double]$r.bbox[0]; north = [double]$r.bbox[3]; east = [double]$r.bbox[2] }

    $manifest = [ordered]@{
        region_id = $r.id
        version = $info.version
        format = 'pmtiles'
        size_bytes = $size
        sha256 = $sha
        download_url = $downloadUrl
        download_expires_at = $expiresAt
        attribution = $attribution
        license = $license
        required_entitlement = $null
        min_app_version = $null
        bounds = $bounds
        boundary = $boundary
        min_zoom = 0
        max_zoom = [int]$info.maxzoom
        debug_only = $true
        source = [ordered]@{ basemap = $info.source_url; build = $info.build; schema = 'protomaps-basemap-v4'; boundary = $boundarySource }
    }
    Write-Utf8File (Join-Path $regionsDir "$($r.id)\manifest.json") (ConvertTo-JsonText $manifest)

    $items += [ordered]@{
        id = $r.id
        name = $r.name
        parent_name = $r.parent_name
        bounds = $bounds
        boundary = $boundary
        estimated_size_bytes = $size
        latest_version = $info.version
        manifest_url = "$base/regions/$($r.id)/manifest.json"
    }
    Write-Host ("{0}: {1:N2} MB sha256={2} boundary={3}" -f $r.name, ($size / 1MB), $sha, $(if ($boundary) { $boundary.type } else { 'null' }))
}

$catalog = [ordered]@{ items = $items; next_cursor = $null; debug_only = $true; generated_at = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ') }
Write-Utf8File (Join-Path $regionsDir 'catalog.json') (ConvertTo-JsonText $catalog)
Write-Host "catalog: $base/regions/catalog.json"
