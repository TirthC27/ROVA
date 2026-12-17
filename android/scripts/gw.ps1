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

$stamp = Get-Date -Format 'yyyyMMdd-HHmmss-fff'
$log = Join-Path $env:TEMP "rova-gradle-$stamp.log"
$argLine = ($extra + ($GradleArgs | ForEach-Object { if ($_ -match '\s') { "`"$_`"" } else { $_ } })) -join ' '

Push-Location $root
try {
    cmd.exe /c "gradlew.bat $argLine > `"$log`" 2>&1"
    $code = $LASTEXITCODE
} finally {
    Pop-Location
}

Get-Content $log -Tail $Tail
Write-Output "----"
Write-Output "gradle exit code: $code  (full log: $log)"
# Do not call `exit` here: it can terminate the caller's session when piped.
$global:LASTEXITCODE = $code
