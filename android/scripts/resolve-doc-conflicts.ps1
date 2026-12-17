<#
.SYNOPSIS
  Resolves merge conflicts in shared Markdown docs when integrating parallel lane branches.

.DESCRIPTION
  Lanes append their own sections and edit only their own table rows, so conflicts are
  normally "both sides appended" or "different rows of the same table changed".
  For every conflict hunk in each unmerged *.md file:
    - Table hunks (every line starts with "|"): rows are merged three-way by their first
      cell (the row key). For each key: if one side left the base row unchanged, the other
      side's version wins; if both changed it, the incoming lane's row wins (lanes own their
      rows). Rows added by either side are kept in order.
    - Other hunks: both sides are kept, ours first, then theirs (union of appended sections).
  Files that still contain conflict markers afterwards are reported and left unresolved.
  Only Markdown files are touched; code conflicts must be resolved by hand.
#>
param([string] $Repo = (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)))

$utf8 = New-Object System.Text.UTF8Encoding($false)
Push-Location $Repo
try {
    $files = git diff --name-only --diff-filter=U | Where-Object { $_ -like '*.md' }
    foreach ($file in $files) {
        $base = @{}
        $baseText = (cmd.exe /c "git show :1:`"$file`" 2>nul") -join "`n"
        foreach ($l in $baseText.Split("`n")) { if ($l.StartsWith('|')) { $k = ($l.Trim('|').Split('|')[0]).Trim(); if ($k -and -not $base.ContainsKey($k)) { $base[$k] = $l } } }

        $full = Join-Path $Repo $file
        $text = [System.IO.File]::ReadAllText($full, [System.Text.Encoding]::UTF8).Replace("`r`n", "`n")
        $pattern = '(?s)<<<<<<< [^\n]*\n(.*?)=======\n(.*?)>>>>>>> [^\n]*\n'
        $text = [regex]::Replace($text, $pattern, {
            param($m)
            $ours = $m.Groups[1].Value.TrimEnd("`n")
            $theirs = $m.Groups[2].Value.TrimEnd("`n")
            $oursLines = if ($ours) { $ours.Split("`n") } else { @() }
            $theirsLines = if ($theirs) { $theirs.Split("`n") } else { @() }
            $isTable = (($oursLines + $theirsLines) | Where-Object { $_ -and -not $_.StartsWith('|') }).Count -eq 0
            if (-not $isTable) {
                $parts = @($ours, $theirs) | Where-Object { $_ }
                return ($parts -join "`n`n") + "`n"
            }
            $key = { param($l) ($l.Trim('|').Split('|')[0]).Trim() }
            $theirsByKey = [ordered]@{}; foreach ($l in $theirsLines) { $theirsByKey[(& $key $l)] = $l }
            $out = New-Object System.Collections.Generic.List[string]
            $seen = @{}
            foreach ($l in $oursLines) {
                $k = & $key $l; $seen[$k] = $true
                if ($theirsByKey.Contains($k)) {
                    $t = $theirsByKey[$k]
                    if ($base.ContainsKey($k) -and $base[$k] -eq $l) { $out.Add($t) } else { if ($base.ContainsKey($k) -and $base[$k] -eq $t) { $out.Add($l) } else { $out.Add($t) } }
                } else { $out.Add($l) }
            }
            foreach ($k in $theirsByKey.Keys) { if (-not $seen.ContainsKey($k)) { $out.Add($theirsByKey[$k]) } }
            return ($out -join "`n") + "`n"
        })
        [System.IO.File]::WriteAllText($full, $text, $utf8)
        if ($text -match '(?m)^(<<<<<<<|>>>>>>>) ') { Write-Output "UNRESOLVED: $file" } else { git add -- $file; Write-Output "resolved: $file" }
    }
} finally { Pop-Location }
