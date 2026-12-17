<#
.SYNOPSIS
  Serves devtools/maps/data over HTTP with Range support on port 8090 (emulator: 10.0.2.2:8090).
.DESCRIPTION
  `pmtiles serve` was evaluated and not used: it serves decoded z/x/y tiles and TileJSON only, and
  explicitly does not serve raw .pmtiles files or range requests (docs.protomaps.com/pmtiles/cli),
  and it does not serve the style, glyphs, sprites or manifests. The ROVA dev style uses
  `pmtiles://http://10.0.2.2:8090/tiles/...` (MapLibre Native reads archives with range requests)
  and the offline package downloader resumes with `Range: bytes=<n>-`, so a range-capable static
  server is needed.

  Uses serve_range.py when Python 3 is available (multi-threaded). Otherwise falls back to a small
  single-threaded PowerShell TcpListener server with the same routes and Range semantics.
  Binds to 127.0.0.1 only; the Android emulator reaches host loopback at 10.0.2.2.
  Stop with Ctrl+C.
  Map API routes in the contract 0.2.0 shape (written by ./manifest.ps1):
    /api/v1/maps/regions, /api/v1/maps/regions/<id>, /api/v1/maps/regions/<id>/manifest
    (download URLs get a fresh expiry per request) and /api/v1/maps/files/<token> (Range).
  Writes nothing: it only reads devtools/maps/data.
.EXAMPLE
  ./serve.ps1
  ./serve.ps1 -ThrottleKbps 200     # slow responses to exercise pause/resume/cancel
  ./serve.ps1 -UrlTtlSeconds 60     # download URLs expire after a minute (manifest refresh path)
  ./serve.ps1 -PowerShellServer     # force the fallback server
#>
param(
    [int] $Port = 8090,
    [int] $ThrottleKbps = 0,
    [int] $UrlTtlSeconds = 3600,
    [switch] $PowerShellServer
)
. "$PSScriptRoot\lib\common.ps1"

if (-not (Test-Path (Get-DataPath 'style\rova-dev.json'))) { throw 'data/style/rova-dev.json missing. Run ./setup.ps1 and ./extract.ps1 first.' }

if (-not $PowerShellServer) {
    $python = $null
    foreach ($candidate in @(@('py', '-3'), @('python3'), @('python'))) {
        $cmd = Get-Command $candidate[0] -ErrorAction SilentlyContinue
        if ($cmd) {
            $args0 = @($candidate | Select-Object -Skip 1)
            $ver = & $cmd.Source @args0 --version 2>&1
            if ("$ver" -match 'Python 3') { $python = @($cmd.Source) + $args0; break }
        }
    }
    if ($python) {
        $exe = $python[0]
        $rest = @($python | Select-Object -Skip 1) + @((Get-MapsPath 'serve_range.py'), '--port', "$Port", '--data', $script:DataDir, '--throttle-kbps', "$ThrottleKbps", '--url-ttl-seconds', "$UrlTtlSeconds")
        & $exe @rest
        return
    }
    Write-Host 'Python 3 not found; using the PowerShell fallback server.'
}

# ---- PowerShell fallback: sequential TcpListener server (Connection: close per response) ----
$dataRoot = (Resolve-Path $script:DataDir).Path
$styleRoot = Join-Path $dataRoot 'style'
$types = @{ '.json' = 'application/json'; '.geojson' = 'application/geo+json'; '.pbf' = 'application/x-protobuf'; '.pmtiles' = 'application/octet-stream'; '.png' = 'image/png'; '.txt' = 'text/plain; charset=utf-8' }
$listener = New-Object System.Net.Sockets.TcpListener([System.Net.IPAddress]::Loopback, $Port)
$listener.Start()
Write-Host "ROVA dev map server (PowerShell) on http://127.0.0.1:$Port (emulator: http://10.0.2.2:$Port)"

function Send-Head($stream, [int] $code, [string] $reason, [hashtable] $headers) {
    $sb = New-Object System.Text.StringBuilder
    [void]$sb.Append("HTTP/1.1 $code $reason`r`n")
    foreach ($k in $headers.Keys) { [void]$sb.Append("${k}: $($headers[$k])`r`n") }
    [void]$sb.Append("Connection: close`r`nAccess-Control-Allow-Origin: *`r`n`r`n")
    $bytes = [System.Text.Encoding]::ASCII.GetBytes($sb.ToString())
    $stream.Write($bytes, 0, $bytes.Length)
}

try {
    while ($true) {
        $client = $listener.AcceptTcpClient()
        try {
            $stream = $client.GetStream()
            $reader = New-Object System.IO.StreamReader($stream, [System.Text.Encoding]::ASCII, $false, 8192, $true)
            $requestLine = $reader.ReadLine()
            if (-not $requestLine) { continue }
            $headers = @{}
            while ($true) {
                $line = $reader.ReadLine()
                if ([string]::IsNullOrEmpty($line)) { break }
                $idx = $line.IndexOf(':')
                if ($idx -gt 0) { $headers[$line.Substring(0, $idx).Trim().ToLowerInvariant()] = $line.Substring($idx + 1).Trim() }
            }
            $parts = $requestLine.Split(' ')
            $method = $parts[0]; $target = $parts[1]
            $pathOnly = [System.Uri]::UnescapeDataString(($target -split '\?')[0])
            $query = if ($target.Contains('?')) { ($target -split '\?', 2)[1] } else { '' }
            if ($query -match '(^|&)expires=(\d+)' -and [int64]$Matches[2] -lt [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()) {
                Send-Head $stream 403 'Forbidden' @{ 'Content-Length' = '0' }; continue
            }
            if ($pathOnly.StartsWith('/api/v1/maps/')) {
                $parts = @($pathOnly.Substring(13).Split('/') | Where-Object { $_ })
                $apiRoot = Join-Path $dataRoot 'api'
                $jsonFile = $null
                if ($parts.Count -eq 1 -and $parts[0] -eq 'regions') { $jsonFile = Join-Path $apiRoot 'regions.json' }
                elseif ($parts.Count -ge 2 -and $parts[0] -eq 'regions' -and $parts[1] -match '^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$') {
                    if ($parts.Count -eq 2) { $jsonFile = Join-Path $apiRoot "regions\$($parts[1])\detail.json" }
                    elseif ($parts.Count -eq 3 -and $parts[2] -eq 'manifest') { $jsonFile = Join-Path $apiRoot "regions\$($parts[1])\manifest.template.json" }
                }
                elseif ($parts.Count -eq 2 -and $parts[0] -eq 'files' -and $parts[1] -match '^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$') {
                    $index = Join-Path $apiRoot 'files.json'
                    $mapped = if (Test-Path $index) { (Read-JsonFile $index).PSObject.Properties[$parts[1]] } else { $null }
                    if (-not $mapped) { Send-Head $stream 404 'Not Found' @{ 'Content-Length' = '0' }; continue }
                    $pathOnly = '/' + $mapped.Value
                }
                if ($jsonFile) {
                    if (-not (Test-Path -LiteralPath $jsonFile)) { Send-Head $stream 404 'Not Found' @{ 'Content-Length' = '0' }; continue }
                    $body = [System.IO.File]::ReadAllText($jsonFile, [System.Text.Encoding]::UTF8)
                    $exp = [DateTimeOffset]::UtcNow.AddSeconds($UrlTtlSeconds)
                    $hostHeader = if ($headers.ContainsKey('host')) { $headers['host'] } else { "127.0.0.1:$Port" }
                    $body = $body.Replace('{{BASE}}', "http://$hostHeader").Replace('{{EXPIRES_UNIX}}', "$($exp.ToUnixTimeSeconds())").Replace('{{EXPIRES_AT}}', $exp.ToString('yyyy-MM-ddTHH:mm:ssZ'))
                    $bytes = [System.Text.Encoding]::UTF8.GetBytes($body)
                    Send-Head $stream 200 'OK' @{ 'Content-Type' = 'application/json'; 'Content-Length' = "$($bytes.Length)"; 'Cache-Control' = 'no-store' }
                    if ($method -eq 'GET') { $stream.Write($bytes, 0, $bytes.Length) }
                    Write-Host "$(Get-Date -Format HH:mm:ss) $method $pathOnly 200"
                    continue
                }
            }
            if ($pathOnly.StartsWith('/style/')) { $root = $styleRoot; $rel = $pathOnly.Substring(7) } else { $root = $dataRoot; $rel = $pathOnly.TrimStart('/') }
            $full = [System.IO.Path]::GetFullPath((Join-Path $root ($rel -replace '/', '\')))
            if (-not $full.StartsWith($root + '\') -or -not (Test-Path -LiteralPath $full -PathType Leaf)) {
                Send-Head $stream 404 'Not Found' @{ 'Content-Length' = '0' }; continue
            }
            $file = Get-Item -LiteralPath $full
            $size = $file.Length
            $start = 0; $end = $size - 1; $code = 200; $reason = 'OK'
            if ($headers.ContainsKey('range') -and $headers['range'] -match '^bytes=(\d*)-(\d*)$') {
                if ($Matches[1] -eq '') { $start = [Math]::Max(0, $size - [int64]$Matches[2]) }
                else { $start = [int64]$Matches[1]; if ($Matches[2] -ne '') { $end = [Math]::Min([int64]$Matches[2], $size - 1) } }
                if ($start -ge $size -or $start -gt $end) {
                    Send-Head $stream 416 'Range Not Satisfiable' @{ 'Content-Range' = "bytes */$size"; 'Content-Length' = '0' }; continue
                }
                $code = 206; $reason = 'Partial Content'
            }
            $length = $end - $start + 1
            $type = $types[$file.Extension.ToLowerInvariant()]; if (-not $type) { $type = 'application/octet-stream' }
            $h = @{ 'Content-Type' = $type; 'Content-Length' = "$length"; 'Accept-Ranges' = 'bytes'; 'Cache-Control' = 'no-cache'; 'ETag' = ('"{0:x}-{1:x}"' -f $size, [int64]([DateTimeOffset]$file.LastWriteTimeUtc).ToUnixTimeSeconds()) }
            if ($code -eq 206) { $h['Content-Range'] = "bytes $start-$end/$size" }
            Send-Head $stream $code $reason $h
            Write-Host "$(Get-Date -Format HH:mm:ss) $method $pathOnly $code"
            if ($method -eq 'GET') {
                $fs = [System.IO.File]::OpenRead($full)
                try {
                    [void]$fs.Seek($start, 'Begin')
                    $buffer = New-Object byte[] 65536
                    $remaining = $length
                    while ($remaining -gt 0) {
                        $read = $fs.Read($buffer, 0, [int][Math]::Min($buffer.Length, $remaining))
                        if ($read -le 0) { break }
                        $stream.Write($buffer, 0, $read)
                        $remaining -= $read
                        if ($ThrottleKbps -gt 0) { Start-Sleep -Milliseconds ([int](1000 * $read / ($ThrottleKbps * 1024))) }
                    }
                } finally { $fs.Dispose() }
            }
        } catch {
            Write-Host "request error: $($_.Exception.Message)"
        } finally {
            $client.Close()
        }
    }
} finally {
    $listener.Stop()
}
