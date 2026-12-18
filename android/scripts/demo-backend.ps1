<#
.SYNOPSIS
  Starts/stops the ROVA demo backend inside WSL (Ubuntu) and connects the device with adb reverse.
.DESCRIPTION
  Windows wrapper for android/scripts/demo-backend.sh. Demo mode only (simulated data, simulated payments).
  One-time setup: docs/android/DEMO_BACKEND_SETUP.md.
  After start/reset/status, if adb is installed and a device or emulator is connected, runs
  `adb reverse tcp:8000 tcp:8000` so the demo APK reaches the backend at http://127.0.0.1:8000.
.EXAMPLE
  ./android/scripts/demo-backend.ps1            # start (default)
  ./android/scripts/demo-backend.ps1 status
  ./android/scripts/demo-backend.ps1 reset      # re-seed demo data (signs everyone out)
  ./android/scripts/demo-backend.ps1 logs
  ./android/scripts/demo-backend.ps1 stop
#>
param(
    [ValidateSet('start', 'stop', 'status', 'reset', 'logs')]
    [string] $Command = 'start',
    [string] $Distro = 'Ubuntu'
)
$script = Join-Path $PSScriptRoot 'demo-backend.sh'
$adb = 'C:\Users\chuda\AppData\Local\Android\Sdk\platform-tools\adb.exe'

# git (core.autocrlf=true) may check the .sh out with CRLF, which bash cannot run. Normalise to LF.
$raw = [IO.File]::ReadAllText($script)
if ($raw.Contains("`r")) { [IO.File]::WriteAllText($script, $raw.Replace("`r`n", "`n")) }

# Windows path -> WSL path (C:\a\b -> /mnt/c/a/b)
$full = (Resolve-Path $script).Path
$wslPath = '/mnt/' + $full.Substring(0, 1).ToLower() + ($full.Substring(2) -replace '\\', '/')

if ($Command -in 'start', 'reset') {
    # PostgreSQL needs root to start; the WSL default user may not have passwordless sudo.
    & wsl.exe -d $Distro -u root -- systemctl start postgresql
}

& wsl.exe -d $Distro -- bash $wslPath $Command
$code = $LASTEXITCODE
if ($code -ne 0) { Write-Error "demo-backend.sh $Command failed (exit $code)"; exit $code }

if ($Command -in 'start', 'reset', 'status') {
    if (Test-Path $adb) {
        $devices = & $adb devices | Select-Object -Skip 1 | Where-Object { $_ -match '\tdevice$' }
        if ($devices) {
            foreach ($d in $devices) {
                $serial = ($d -split "`t")[0]
                & $adb -s $serial reverse tcp:8000 tcp:8000 | Out-Null
                Write-Output "adb reverse tcp:8000 tcp:8000 -> $serial"
            }
        } else {
            Write-Output 'adb: no device/emulator connected; run "adb reverse tcp:8000 tcp:8000" after connecting.'
        }
    } else {
        Write-Output "adb not found at $adb; skip adb reverse."
    }
}
