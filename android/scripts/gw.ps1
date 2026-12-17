<#
.SYNOPSIS
  Runs the Gradle wrapper with JDK 21, writes the full output to a log file and prints the tail.

.DESCRIPTION
  Gradle's Windows launcher can swallow console output in some terminals and agent shells.
  This helper runs gradlew.bat through cmd.exe with output redirected to a log file, waits for
  it, then prints the last lines and the exit code. Full logs: %TEMP%\rova-gradle-<timestamp>.log

  Lane mode: when the checkout lives under a `rova-lanes` worktree directory (parallel agent
  lanes), the daemon heap is capped and Kotlin compiles in-process so several lanes can build
  at once on a 16 GB machine. Override with $env:ROVA_GRADLE_LANE = '0' or '1'.

  Build slots: at most $env:ROVA_GRADLE_SLOTS (default 3) builds run at the same time across
  all checkouts on this machine. Extra builds wait for a free slot (machine-wide named
  mutexes, released automatically if a holder process dies). Set ROVA_GRADLE_SLOTS=0 to
  disable the limit.

.EXAMPLE
  ./scripts/gw.ps1 :core:common:testDebugUnitTest
  ./scripts/gw.ps1 :app:assembleDemoDebug -Tail 80
#>
param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]] $GradleArgs,
    [int] $Tail = 60
)

$root = Split-Path -Parent $PSScriptRoot
if (-not $env:JAVA_HOME -or -not (Test-Path "$env:JAVA_HOME\bin\java.exe")) {
    $env:JAVA_HOME = 'C:\Program Files\Java\jdk-21'
}
if (-not (Test-Path (Join-Path $root 'gradlew.bat'))) { throw "gradlew.bat not found in $root" }

$laneMode = if ($env:ROVA_GRADLE_LANE) { $env:ROVA_GRADLE_LANE -eq '1' } else { $root -like '*\rova-lanes\*' }
$extra = @('--console=plain')
if ($laneMode) {
    $extra += @(
        '"-Dorg.gradle.jvmargs=-Xmx1792m -XX:MaxMetaspaceSize=768m -Dfile.encoding=UTF-8 -XX:+UseParallelGC"',
        '-Dorg.gradle.workers.max=4',
        '-Pkotlin.compiler.execution.strategy=in-process'
    )
}

# --- machine-wide build slot -------------------------------------------------------------
$slots = if ($null -ne $env:ROVA_GRADLE_SLOTS) { [int]$env:ROVA_GRADLE_SLOTS } else { 3 }
$held = $null
if ($slots -gt 0) {
    $waitedSince = Get-Date
    $announced = $false
    while (-not $held) {
        for ($i = 0; $i -lt $slots -and -not $held; $i++) {
            $m = New-Object System.Threading.Mutex($false, "Local\rova-gradle-slot-$i")
            try {
                if ($m.WaitOne(0)) { $held = $m } else { $m.Dispose() }
            } catch [System.Threading.AbandonedMutexException] {
                $held = $m   # previous holder died; the slot is ours now
            }
        }
        if (-not $held) {
            if (-not $announced) { Write-Output "Waiting for a free Gradle build slot ($slots in use)..."; $announced = $true }
            Start-Sleep -Seconds 5
        }
    }
    if ($announced) { Write-Output ("Got a build slot after {0:N0} s." -f ((Get-Date) - $waitedSince).TotalSeconds) }
}

$stamp = Get-Date -Format 'yyyyMMdd-HHmmss-fff'
$log = Join-Path $env:TEMP "rova-gradle-$stamp.log"
$argLine = ($extra + ($GradleArgs | ForEach-Object { if ($_ -match '\s') { "`"$_`"" } else { $_ } })) -join ' '

Push-Location $root
try {
    cmd.exe /c "gradlew.bat $argLine > `"$log`" 2>&1"
    $code = $LASTEXITCODE
} finally {
    Pop-Location
    if ($held) { $held.ReleaseMutex(); $held.Dispose() }
}

Get-Content $log -Tail $Tail
Write-Output "----"
Write-Output "gradle exit code: $code  (full log: $log)"
# Do not call `exit` here: it can terminate the caller's session when piped.
$global:LASTEXITCODE = $code
