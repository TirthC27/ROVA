<#
.SYNOPSIS
  Builds the ROVA demo APK (demoDebug), installs it on a running emulator or device and launches it.

.DESCRIPTION
  DEMO mode (ADR-A013) uses the in-app demo backend with clearly labelled simulated Goa data,
  demo test accounts and simulated purchases. No external credentials are needed.

  Steps:
    1. Optionally starts the AVD (-StartEmulator).
    2. Builds :app:assembleDemoDebug.
    3. Installs the APK with adb (-r keeps existing demo data; use demo-reset.ps1 to reset).
    4. Launches the app.

.EXAMPLE
  ./scripts/demo.ps1 -StartEmulator
  ./scripts/demo.ps1 -SkipBuild
#>
param(
    [switch] $StartEmulator,
    [switch] $SkipBuild,
    [string] $Avd = 'Medium_Phone_API_36.0'
)

$root = Split-Path -Parent $PSScriptRoot
$sdk = (Get-Content (Join-Path $root 'local.properties') | Where-Object { $_ -like 'sdk.dir=*' }) -replace '^sdk.dir=', '' -replace '\\\\', '\'
$adb = Join-Path $sdk 'platform-tools\adb.exe'
$emulator = Join-Path $sdk 'emulator\emulator.exe'
$appId = 'com.rova.app.demo.debug'

if ($StartEmulator) {
    $running = & $adb devices | Select-String -Pattern 'emulator-\d+\s+device'
    if (-not $running) {
        Write-Output "Starting emulator $Avd ..."
        Start-Process -FilePath $emulator -ArgumentList "-avd", $Avd, "-no-snapshot-save" -WindowStyle Minimized
        & $adb wait-for-device
        do { Start-Sleep 3; $boot = (& $adb shell getprop sys.boot_completed 2>$null) } while ($boot -notmatch '1')
    }
}

if (-not $SkipBuild) {
    & (Join-Path $PSScriptRoot 'gw.ps1') ':app:assembleDemoDebug' -Tail 5
    if ($LASTEXITCODE -ne 0) { throw 'Demo build failed.' }
}

$apk = Get-ChildItem -Path "$env:LOCALAPPDATA\rova-android-build", (Join-Path $root 'app\build') -Recurse -Filter 'app-demo-debug.apk' -ErrorAction SilentlyContinue |
    Sort-Object LastWriteTime -Descending | Select-Object -First 1
if (-not $apk) { throw 'app-demo-debug.apk not found. Build first.' }
Write-Output "APK: $($apk.FullName)"

& $adb install -r $apk.FullName
& $adb shell monkey -p $appId -c android.intent.category.LAUNCHER 1 | Out-Null
Write-Output "Launched $appId (DEMO mode, simulated data)."
