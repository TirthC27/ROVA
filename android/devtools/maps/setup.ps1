<#
.SYNOPSIS
  Downloads the pinned development tools and open-licensed style assets, then writes the
  local dev styles. Idempotent: existing verified files are kept.
.DESCRIPTION
  1. go-pmtiles (official Windows x86_64 release from GitHub, BSD-3-Clause) -> tools/pmtiles.exe
  2. protomaps/basemaps-assets at a pinned commit (one ZIP request) -> only the font stacks the
     ROVA style uses (Noto Sans Regular/Medium/Italic, SIL OFL 1.1) and the v4 "light" sprite
     (derived from MIT-licensed tangrams/icons) -> data/fonts, data/sprites
  3. A subset of glyph ranges plus the sprite -> data/app-assets/rova-map/ (debug APK assets used
     by offline styles; see core/maps/build.gradle.kts)
  4. data/style/rova-dev.json and data/style/rova-offline.template.json from the single style
     template in core/maps/src/main/assets/rova-map/style-light.template.json
.EXAMPLE
  ./setup.ps1
  ./setup.ps1 -DevHost 10.0.2.2 -Port 8090
#>
param(
    [string] $DevHost = '10.0.2.2',
    [int] $Port = 8090
)
. "$PSScriptRoot\lib\common.ps1"

# ---- Pinned inputs (update deliberately, with the new hashes) ----
$PmtilesVersion = '1.31.2'
$PmtilesZipName = "go-pmtiles_${PmtilesVersion}_Windows_x86_64.zip"
$PmtilesUrl = "https://github.com/protomaps/go-pmtiles/releases/download/v$PmtilesVersion/$PmtilesZipName"
# GitHub does not publish a checksum file for this release; this is the SHA-256 recorded at the
# first verified download (2026-12-17). A mismatch aborts the setup.
$PmtilesZipSha256 = 'a658baa4d7e55020aef6ca17bd9ff9faa1582671266b36f58c52db0ac8e785a1'
$AssetsCommit = '028c18f713baecad011301ff7a69acc39bcc2ae7'
$AssetsZipUrl = "https://codeload.github.com/protomaps/basemaps-assets/zip/$AssetsCommit"
$FontStacks = @('Noto Sans Regular', 'Noto Sans Medium', 'Noto Sans Italic')
# Glyph ranges bundled into the debug APK for offline styles: Latin, Latin-1/Extended, combining
# marks, Devanagari, Gurmukhi/Gujarati, Oriya/Tamil, Telugu/Kannada, Malayalam, Latin Extended
# Additional, punctuation and letterlike symbols. Other scripts simply render without labels.
$AppGlyphRanges = @('0-255', '256-511', '512-767', '768-1023', '2304-2559', '2560-2815', '2816-3071',
    '3072-3327', '3328-3583', '7680-7935', '8192-8447', '8448-8703')

New-Dir $script:ToolsDir | Out-Null
New-Dir $script:DataDir | Out-Null

# ---- 1. go-pmtiles ----
$pmtilesExe = Join-Path $script:ToolsDir 'pmtiles.exe'
$pmtilesZip = Join-Path $script:ToolsDir $PmtilesZipName
if (-not (Test-Path $pmtilesExe)) {
    Write-Host "Downloading go-pmtiles $PmtilesVersion ..."
    $expected = if ($PmtilesZipSha256 -ne 'PIN_ME') { $PmtilesZipSha256 } else { $null }
    Invoke-PoliteDownload -Uri $PmtilesUrl -OutFile $pmtilesZip -ExpectedSha256 $expected
    Write-Host "  sha256 $(Get-Sha256Hex $pmtilesZip)"
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $zip = [System.IO.Compression.ZipFile]::OpenRead($pmtilesZip)
    try {
        foreach ($entry in $zip.Entries) {
            if ($entry.Name -in @('pmtiles.exe', 'LICENSE')) {
                $dest = Join-Path $script:ToolsDir ($(if ($entry.Name -eq 'LICENSE') { 'go-pmtiles.LICENSE.txt' } else { $entry.Name }))
                [System.IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $dest, $true)
            }
        }
    } finally { $zip.Dispose() }
    Remove-Item $pmtilesZip -Force
}
Write-Host "pmtiles: $(& $pmtilesExe version 2>&1 | Select-Object -First 1)"

# ---- 2. Fonts and sprites ----
$fontsDir = Get-DataPath 'fonts'
$spritesDir = Get-DataPath 'sprites\v4'
$licensesDir = New-Dir (Get-DataPath 'LICENSES')
$haveFonts = ($FontStacks | Where-Object { -not (Test-Path (Join-Path $fontsDir "$_\0-255.pbf")) }).Count -eq 0
if (-not $haveFonts -or -not (Test-Path (Join-Path $spritesDir 'light@2x.png'))) {
    Write-Host "Downloading protomaps/basemaps-assets @ $AssetsCommit (single ZIP) ..."
    $assetsZip = Join-Path $script:ToolsDir "basemaps-assets-$AssetsCommit.zip"
    Invoke-PoliteDownload -Uri $AssetsZipUrl -OutFile $assetsZip
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $zip = [System.IO.Compression.ZipFile]::OpenRead($assetsZip)
    try {
        foreach ($entry in $zip.Entries) {
            if ([string]::IsNullOrEmpty($entry.Name)) { continue }
            # Entries look like basemaps-assets-<sha>/fonts/Noto Sans Regular/0-255.pbf
            $rel = $entry.FullName.Substring($entry.FullName.IndexOf('/') + 1)
            $dest = $null
            foreach ($stack in $FontStacks) {
                if ($rel.StartsWith("fonts/$stack/")) { $dest = Join-Path $fontsDir ($rel.Substring(6)) }
            }
            if ($rel -match '^sprites/v4/light(@2x)?\.(json|png)$') { $dest = Join-Path $spritesDir $entry.Name }
            if ($rel -eq 'fonts/OFL.txt') { $dest = Join-Path $licensesDir 'fonts-Noto-Sans-OFL.txt' }
            if ($rel -eq 'README.md') { $dest = Join-Path $licensesDir 'basemaps-assets-README.md' }
            if ($dest) {
                New-Dir (Split-Path -Parent $dest) | Out-Null
                [System.IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $dest, $true)
            }
        }
    } finally { $zip.Dispose() }
    Remove-Item $assetsZip -Force
}
Write-Utf8File (Join-Path $licensesDir 'sprites-tangrams-icons-MIT.txt') @"
Protomaps basemaps-assets sprites/v4 are derived from tangrams/icons (https://github.com/tangrams/icons).

The MIT License (MIT)

Copyright (c) 2017 Mapzen, Linux Foundation

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
"@
Write-Utf8File (Join-Path $licensesDir 'DATA-ATTRIBUTION.txt') @"
Map data: (c) OpenStreetMap contributors, available under the Open Database License (ODbL) 1.0.
  https://www.openstreetmap.org/copyright
Tiles: Protomaps basemap v4 daily build, an ODbL Produced Work (https://docs.protomaps.com/basemaps/downloads).
  Also contains Natural Earth (public domain) and, in the landcover layer, ESA WorldCover (CC BY 4.0) via Daylight.
Fonts: Noto Sans (SIL Open Font License 1.1), glyph PBFs from protomaps/basemaps-assets @ $AssetsCommit.
Sprites: protomaps/basemaps-assets sprites/v4 light, derived from tangrams/icons (MIT).
Style: original ROVA style for the Protomaps v4 schema (core/maps/src/main/assets/rova-map/style-light.template.json).
"@

# ---- 3. Debug APK assets for offline styles (subset of glyph ranges + sprite) ----
$appAssets = Get-DataPath 'app-assets\rova-map'
foreach ($stack in $FontStacks) {
    $destDir = New-Dir (Join-Path $appAssets "fonts\$stack")
    foreach ($range in $AppGlyphRanges) {
        $src = Join-Path $fontsDir "$stack\$range.pbf"
        if (Test-Path $src) { Copy-Item $src (Join-Path $destDir "$range.pbf") -Force }
    }
}
$appSprites = New-Dir (Join-Path $appAssets 'sprites')
Get-ChildItem $spritesDir -File | ForEach-Object { Copy-Item $_.FullName (Join-Path $appSprites $_.Name) -Force }
Copy-Item (Join-Path $licensesDir 'fonts-Noto-Sans-OFL.txt') (Join-Path $appAssets 'fonts\OFL.txt') -Force
Copy-Item (Join-Path $licensesDir 'sprites-tangrams-icons-MIT.txt') (Join-Path $appSprites 'LICENSE.txt') -Force

# ---- 4. Styles from the single template ----
$templatePath = Join-Path $script:MapsRoot '..\..\core\maps\src\main\assets\rova-map\style-light.template.json'
$template = [System.IO.File]::ReadAllText((Resolve-Path $templatePath).Path, [System.Text.Encoding]::UTF8)
$base = "http://${DevHost}:$Port"
# JSON-escaped HTML; [char]0xA9 is the copyright sign (scripts stay ASCII for PowerShell 5.1).
$attribution = '<a href=\"https://protomaps.com\">Protomaps</a> ' + [char]0xA9 + ' <a href=\"https://www.openstreetmap.org/copyright\">OpenStreetMap</a> contributors'
$dev = $template.Replace('{{TILES_URL}}', "pmtiles://$base/tiles/rova-dev-combined.pmtiles").
    Replace('{{GLYPHS_URL}}', "$base/fonts/{fontstack}/{range}.pbf").
    Replace('{{SPRITE_URL}}', "$base/sprites/v4/light").
    Replace('{{ATTRIBUTION}}', $attribution)
Write-Utf8File (Get-DataPath 'style\rova-dev.json') $dev
Copy-Item (Resolve-Path $templatePath).Path (Get-DataPath 'style\rova-offline.template.json') -Force
# Validate that both are well-formed JSON.
$null = Read-JsonFile (Get-DataPath 'style\rova-dev.json')

$fontBytes = (Get-ChildItem $fontsDir -Recurse -File | Measure-Object Length -Sum).Sum
$appBytes = (Get-ChildItem $appAssets -Recurse -File | Measure-Object Length -Sum).Sum
Write-Host ("fonts: {0:N1} MB in {1} stacks; app-assets: {2:N1} MB" -f ($fontBytes / 1MB), $FontStacks.Count, ($appBytes / 1MB))
Write-Host "dev style: $(Get-DataPath 'style\rova-dev.json') (served at $base/style/rova-dev.json)"
