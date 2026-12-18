<#
.SYNOPSIS
  Cell-level merge of docs/INTEGRATION_MATRIX.md conflicts.

.DESCRIPTION
  Kiro Local owns the "Android screen / route" (column 2) and "Android" (column 6) cells.
  Kiro Cloud owns every other cell. For each conflicted table row (keyed by the Feature cell),
  this takes the Android-owned cells from "ours" (the Android branch) and every other cell
  from "theirs" (the backend branch). Rows present on one side only are kept. Non-table
  conflict lines are kept from both sides.
#>
param([string] $Repo = (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)))

$path = Join-Path $Repo 'docs\INTEGRATION_MATRIX.md'
$utf8 = New-Object System.Text.UTF8Encoding($false)
$text = [System.IO.File]::ReadAllText($path, [System.Text.Encoding]::UTF8).Replace("`r`n", "`n")
$androidCells = @(1, 5)   # zero-based: route, Android status

function Split-Row([string] $line) { , ($line.Trim().Trim('|').Split('|') | ForEach-Object { $_.Trim() }) }

$pattern = '(?s)<<<<<<< [^\n]*\n(.*?)=======\n(.*?)>>>>>>> [^\n]*\n'
$text = [regex]::Replace($text, $pattern, {
    param($m)
    $ours = $m.Groups[1].Value.TrimEnd("`n").Split("`n") | Where-Object { $_ -ne '' }
    $theirs = $m.Groups[2].Value.TrimEnd("`n").Split("`n") | Where-Object { $_ -ne '' }
    $oursRows = @{}; $oursOther = New-Object System.Collections.Generic.List[string]
    foreach ($l in $ours) { if ($l.StartsWith('| ') -and -not $l.StartsWith('|---')) { $oursRows[(Split-Row $l)[0]] = $l } else { $oursOther.Add($l) } }
    $out = New-Object System.Collections.Generic.List[string]
    $used = @{}
    foreach ($l in $theirs) {
        if ($l.StartsWith('| ') -and -not $l.StartsWith('|---')) {
            $cells = Split-Row $l
            $key = $cells[0]
            if ($oursRows.ContainsKey($key)) {
                $o = Split-Row $oursRows[$key]
                foreach ($i in $androidCells) { if ($i -lt $cells.Count -and $i -lt $o.Count) { $cells[$i] = $o[$i] } }
                $used[$key] = $true
            }
            $out.Add('| ' + ($cells -join ' | ') + ' |')
        } else { $out.Add($l) }
    }
    foreach ($k in $oursRows.Keys) { if (-not $used.ContainsKey($k)) { $out.Add($oursRows[$k]) } }
    foreach ($l in $oursOther) { if (-not $out.Contains($l)) { $out.Add($l) } }
    ($out -join "`n") + "`n"
})
[System.IO.File]::WriteAllText($path, $text, $utf8)
if ($text -match '(?m)^(<<<<<<<|>>>>>>>) ') { 'UNRESOLVED markers remain' } else { 'matrix merged' }
