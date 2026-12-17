<#
.SYNOPSIS
  Generates DEBUG-ONLY map API responses in the canonical contract 0.2.0 shape for the local dev
  map server (ADR-A014, ADR-B010).
.DESCRIPTION
  Shapes follow contracts/openapi.yaml 0.2.0 (READ-ONLY, owned by Kiro Cloud):
    GET /api/v1/maps/regions                      RegionPage
    GET /api/v1/maps/regions/{region_id}          MapRegionDetail
    GET /api/v1/maps/regions/{region_id}/manifest PackageManifest (kind basemap_2d, format pmtiles v3)
    GET /api/v1/maps/files/{token}                package file, honours Range
  Sizes and SHA-256 are computed from the real files in data/tiles. Boundary GeoJSON is only
  published when ./boundaries.ps1 fetched a real OSM relation; otherwise boundary_quality is
  bbox_only and boundary is null (never an invented outline). Nothing here is production data.

  Manifests are written as templates: serve_range.py / serve.ps1 replace {{BASE}} with the
  request's host and {{EXPIRES_AT}} / {{EXPIRES_UNIX}} with now + the URL lifetime on every
  request, so signed-URL expiry and "fetch a fresh manifest" behave like the real backend.

  Outputs (gitignored, under data/ only):
    data/api/regions.json                      RegionPage
    data/api/regions/<id>/detail.json          MapRegionDetail
    data/api/regions/<id>/manifest.template.json
    data/api/files.json                        token -> data-relative file path
    data/packages/<id>/<version>.pmtiles       hard link or copy of data/tiles/...
.EXAMPLE
  ./manifest.ps1
#>
param()
. "$PSScriptRoot\lib\common.ps1"

$infoPath = Get-DataPath 'build-info.json'
if (-not (Test-Path $infoPath)) { throw 'data/build-info.json missing. Run ./extract.ps1 first.' }
$info = Read-JsonFile $infoPath
$regions = Read-Regions
$apiDir = New-Dir (Get-DataPath 'api')
$attribution = [ordered]@{
    text = 'Protomaps ' + [char]0xA9 + ' OpenStreetMap contributors'
    license_name = 'ODbL-1.0'
    license_url = 'https://www.openstreetmap.org/copyright'
}
# Contract versions are integers; the Protomaps build date (yyyyMMdd) is used as the version.
$version = [int64]$info.build
$dataAsOf = [DateTime]::ParseExact([string]$info.build, 'yyyyMMdd', [Globalization.CultureInfo]::InvariantCulture).ToString('yyyy-MM-ddT00:00:00Z')
$generated = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')
$files = [ordered]@{}
$items = @()

foreach ($r in $regions.regions) {
    $pkg = $info.packages | Where-Object { $_.region_id -eq $r.id } | Select-Object -First 1
    if (-not $pkg) { throw "No extracted package for $($r.name). Run ./extract.ps1." }
    $tileFile = Get-DataPath ($pkg.file -replace '/', '\')
    $size = (Get-Item $tileFile).Length
    $sha = Get-Sha256Hex $tileFile
    if ($sha -ne $pkg.sha256) { throw "Checksum of $tileFile changed since extraction; re-run ./extract.ps1." }

    $pkgDir = New-Dir (Get-DataPath "packages\$($r.id)")
    $pkgFile = Join-Path $pkgDir "$version.pmtiles"
    if (-not (Test-Path $pkgFile) -or (Get-Item $pkgFile).Length -ne $size) {
        if (Test-Path $pkgFile) { Remove-Item $pkgFile -Force }
        try { New-Item -ItemType HardLink -Path $pkgFile -Target $tileFile | Out-Null } catch { Copy-Item $tileFile $pkgFile }
    }
    Get-ChildItem $pkgDir -Filter '*.pmtiles' | Where-Object { $_.FullName -ne $pkgFile } | Remove-Item -Force
    $token = "$($r.id).$version.tiles"
    $files[$token] = "packages/$($r.id)/$version.pmtiles"

    $boundaryPath = Get-DataPath "boundaries\$($r.id).geojson"
    $boundary = $null
    $boundaryAttribution = $null
    $quality = 'bbox_only'
    if ($r.boundary -and (Test-Path $boundaryPath)) {
        $feature = Read-JsonFile $boundaryPath
        $boundary = $feature.geometry
        $boundaryAttribution = "$($feature.properties.attribution) ($($feature.properties.license), $($feature.properties.osm_id))"
        $quality = 'osm'
    } elseif ($r.boundary) {
        Write-Host "$($r.name): boundary not fetched (run ./boundaries.ps1); publishing bounds only."
    }

    $bounds = [ordered]@{ min_lon = [double]$r.bbox[0]; min_lat = [double]$r.bbox[1]; max_lon = [double]$r.bbox[2]; max_lat = [double]$r.bbox[3] }
    $packageId = [guid]::NewGuid().ToString()
    $summary = [ordered]@{ id = $packageId; kind = 'basemap_2d'; version = $version; size_bytes = $size; entitlement = 'free'; data_as_of = $dataAsOf; published_at = $generated }
    $region = [ordered]@{
        id = $r.id; slug = $r.slug; name = $r.name; kind = 'dev_region'; country_code = 'IN'
        bounds = $bounds; boundary_quality = $quality; packages = @($summary)
    }
    $detail = [ordered]@{}
    foreach ($k in $region.Keys) { $detail[$k] = $region[$k] }
    $detail['boundary'] = $boundary
    $detail['boundary_attribution'] = $boundaryAttribution

    $manifest = [ordered]@{
        manifest_version = 1
        region = $region
        package_id = $packageId
        kind = 'basemap_2d'
        version = $version
        format = 'pmtiles'
        format_version = 3
        tile_type = 'mvt'
        tile_encoding = $null
        min_zoom = 0
        max_zoom = [int]$info.maxzoom
        min_client_schema = 1
        total_size_bytes = $size
        data_as_of = $dataAsOf
        entitlement = 'free'
        attribution = $attribution
        assets = @([ordered]@{
                role = 'tiles'
                url = "{{BASE}}/api/v1/maps/files/$token`?expires={{EXPIRES_UNIX}}"
                url_expires_at = '{{EXPIRES_AT}}'
                size_bytes = $size
                sha256 = $sha
                content_type = 'application/vnd.pmtiles'
                details = [ordered]@{ debug_only = $true; source = $info.source_url; schema = 'protomaps-basemap-v4' }
            })
        offline_policy = [ordered]@{ works_offline = $true; requires_network = $false; entitlement_check = 'none'; offline_routing = $false }
        generated_at = $generated
    }
    $regionDir = New-Dir (Join-Path $apiDir "regions\$($r.id)")
    Write-Utf8File (Join-Path $regionDir 'manifest.template.json') (ConvertTo-JsonText $manifest)
    Write-Utf8File (Join-Path $regionDir 'detail.json') (ConvertTo-JsonText $detail)
    $items += $region
    Write-Host ("{0}: {1:N2} MB version={2} sha256={3} boundary={4}" -f $r.name, ($size / 1MB), $version, $sha, $quality)
}

Write-Utf8File (Join-Path $apiDir 'regions.json') (ConvertTo-JsonText ([ordered]@{ items = @($items); next_cursor = $null }))
Write-Utf8File (Join-Path $apiDir 'files.json') (ConvertTo-JsonText $files)
# Remove outputs of the pre-contract draft format.
$legacy = Get-DataPath 'regions'
if (Test-Path $legacy) { Remove-Item $legacy -Recurse -Force }
Write-Host "API responses: $apiDir (served under /api/v1/maps/ by ./serve.ps1)"
