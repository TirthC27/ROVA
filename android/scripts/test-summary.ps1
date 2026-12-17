<#
.SYNOPSIS
  Summarises JUnit XML results of the last host (unit) test run for every module.

.DESCRIPTION
  Reads <buildRoot>\<module>\test-results\testDebugUnitTest\TEST-*.xml and prints totals per
  module plus every failing test case. The build root is the per-checkout external directory
  (%LOCALAPPDATA%\rova-android-build\<checkout-hash>, see ADR-A005).
#>
param([string] $BuildRoot)

$root = Split-Path -Parent $PSScriptRoot
if (-not $BuildRoot) {
    $base = Join-Path $env:LOCALAPPDATA 'rova-android-build'
    $BuildRoot = Get-ChildItem $base -Directory |
        Where-Object { Test-Path (Join-Path $_.FullName 'root') } |
        Sort-Object LastWriteTime -Descending | Select-Object -First 1 -ExpandProperty FullName
}
$grand = @{ tests = 0; failures = 0; errors = 0; skipped = 0 }
$failed = New-Object System.Collections.Generic.List[string]
$dirs = Get-ChildItem $BuildRoot -Recurse -Directory -Filter 'testDebugUnitTest' -ErrorAction SilentlyContinue |
    Where-Object { $_.Parent.Name -eq 'test-results' }
foreach ($dir in ($dirs | Sort-Object FullName)) {
    $module = $dir.Parent.Parent.FullName.Substring($BuildRoot.Length).Trim('\').Replace('\', ':')
    $t = 0; $f = 0; $e = 0; $s = 0
    foreach ($file in (Get-ChildItem $dir.FullName -Filter 'TEST-*.xml')) {
        $doc = New-Object System.Xml.XmlDocument
        $doc.Load($file.FullName)
        $suite = $doc.DocumentElement
        $t += [int]$suite.GetAttribute('tests'); $f += [int]$suite.GetAttribute('failures')
        $e += [int]$suite.GetAttribute('errors'); $s += [int]$suite.GetAttribute('skipped')
        foreach ($case in $suite.SelectNodes('testcase')) {
            if ($case.SelectSingleNode('failure') -or $case.SelectSingleNode('error')) {
                $failed.Add("$module  $($case.GetAttribute('classname')).$($case.GetAttribute('name'))")
            }
        }
    }
    '{0,-22} tests={1,4} failures={2} errors={3} skipped={4}' -f $module, $t, $f, $e, $s
    $grand.tests += $t; $grand.failures += $f; $grand.errors += $e; $grand.skipped += $s
}
'TOTAL                  tests={0,4} failures={1} errors={2} skipped={3}' -f $grand.tests, $grand.failures, $grand.errors, $grand.skipped
if ($failed.Count) { 'Failing tests:'; $failed | ForEach-Object { "  $_" } }
