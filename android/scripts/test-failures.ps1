<#
.SYNOPSIS
  Writes the failure messages of the last host test run of one module to a text file and prints it.
.EXAMPLE
  ./scripts/test-failures.ps1 -Module core:network
#>
param([Parameter(Mandatory = $true)][string] $Module, [int] $MaxChars = 1500)

$base = Join-Path $env:LOCALAPPDATA 'rova-android-build'
$buildRoot = Get-ChildItem $base -Directory | Where-Object { Test-Path (Join-Path $_.FullName 'root') } |
    Sort-Object LastWriteTime -Descending | Select-Object -First 1 -ExpandProperty FullName
$dir = Join-Path $buildRoot (($Module.Replace(':', '\')) + '\test-results\testDebugUnitTest')
$out = New-Object System.Collections.Generic.List[string]
if (-not (Test-Path $dir)) { $out.Add("no results in $dir") }
else {
    foreach ($x in (Get-ChildItem $dir -Filter 'TEST-*.xml')) {
        $doc = New-Object System.Xml.XmlDocument
        $doc.Load($x.FullName)
        foreach ($c in $doc.DocumentElement.SelectNodes('testcase')) {
            $f = $c.SelectSingleNode('failure'); if (-not $f) { $f = $c.SelectSingleNode('error') }
            if ($f) {
                $msg = $f.GetAttribute('message'); if (-not $msg) { $msg = $f.InnerText }
                $out.Add("== $($c.GetAttribute('classname')).$($c.GetAttribute('name'))")
                $out.Add($msg.Substring(0, [Math]::Min($MaxChars, $msg.Length)))
            }
        }
    }
    if ($out.Count -eq 0) { $out.Add('no failures') }
}
$file = Join-Path $env:TEMP 'rova-test-failures.txt'
$out | Set-Content $file
Get-Content $file
