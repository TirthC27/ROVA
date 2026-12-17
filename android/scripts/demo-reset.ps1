<#
.SYNOPSIS
  Resets the ROVA demo environment to its seeded state on the connected emulator/device.

.DESCRIPTION
  Clears all data of the demo application only (com.rova.app.demo.debug): the demo backend
  database, app caches, preferences, demo session and downloaded demo map packages. On the
  next launch the demo backend reseeds deterministically from the bundled Goa dataset.
  The live app (com.rova.app*) is never touched.

  The same reset is available in the app: Settings -> Demo -> Reset demo data.
#>
param([switch] $Launch)

$root = Split-Path -Parent $PSScriptRoot
$sdk = (Get-Content (Join-Path $root 'local.properties') | Where-Object { $_ -like 'sdk.dir=*' }) -replace '^sdk.dir=', '' -replace '\\\\', '\'
$adb = Join-Path $sdk 'platform-tools\adb.exe'
$appId = 'com.rova.app.demo.debug'

$installed = & $adb shell pm list packages $appId
if (-not ($installed -match "package:$([regex]::Escape($appId))$")) {
    throw "$appId is not installed on the connected device."
}
& $adb shell pm clear $appId
Write-Output "Demo data reset for $appId. It will reseed on next launch."
if ($Launch) { & $adb shell monkey -p $appId -c android.intent.category.LAUNCHER 1 | Out-Null }
