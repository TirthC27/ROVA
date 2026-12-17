# Shared helpers for the ROVA development map stack (Windows PowerShell 5.1 compatible).
# Dot-source from the scripts in devtools/maps:  . "$PSScriptRoot\lib\common.ps1"

Set-StrictMode -Version 2.0
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
# PowerShell 5.1 defaults to TLS 1.0/1.1 on some machines; GitHub and Protomaps require TLS 1.2+.
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

$script:MapsRoot = Split-Path -Parent $PSScriptRoot
$script:DataDir = Join-Path $script:MapsRoot 'data'
$script:ToolsDir = Join-Path $script:MapsRoot 'tools'
# A unique, honest User-Agent so upstream operators can identify (and contact) this tool.
$script:UserAgent = 'ROVA-Android-devtools/0.1 (+https://github.com/ ; lane-d dev map stack; small one-off extracts)'
$script:Utf8NoBom = New-Object System.Text.UTF8Encoding($false)

function Get-MapsPath([string] $relative) { Join-Path $script:MapsRoot $relative }
function Get-DataPath([string] $relative) { Join-Path $script:DataDir $relative }

function New-Dir([string] $path) {
    if (-not (Test-Path $path)) { New-Item -ItemType Directory -Path $path -Force | Out-Null }
    return (Resolve-Path $path).Path
}

function Write-Utf8File([string] $path, [string] $text) {
    New-Dir (Split-Path -Parent $path) | Out-Null
    [System.IO.File]::WriteAllText($path, $text, $script:Utf8NoBom)
}

function ConvertTo-JsonText($value) { $value | ConvertTo-Json -Depth 32 }

function Read-JsonFile([string] $path) {
    [System.IO.File]::ReadAllText($path, [System.Text.Encoding]::UTF8) | ConvertFrom-Json
}

function Get-Sha256Hex([string] $path) { (Get-FileHash -Algorithm SHA256 -Path $path).Hash.ToLowerInvariant() }

function Read-Regions { Read-JsonFile (Get-MapsPath 'regions.json') }

function Get-PmtilesExe {
    $exe = Join-Path $script:ToolsDir 'pmtiles.exe'
    if (-not (Test-Path $exe)) { throw "pmtiles.exe not found in $script:ToolsDir. Run ./setup.ps1 first." }
    return $exe
}

<#
  Downloads a URL to a file with a polite retry policy (exponential backoff, at most 4 attempts).
  If -ExpectedSha256 is given the file is verified and deleted on mismatch.
#>
function Invoke-PoliteDownload {
    param(
        [Parameter(Mandatory)] [string] $Uri,
        [Parameter(Mandatory)] [string] $OutFile,
        [string] $ExpectedSha256
    )
    New-Dir (Split-Path -Parent $OutFile) | Out-Null
    $tmp = "$OutFile.part"
    $delay = 2
    for ($attempt = 1; $attempt -le 4; $attempt++) {
        try {
            Invoke-WebRequest -UseBasicParsing -Uri $Uri -OutFile $tmp -Headers @{ 'User-Agent' = $script:UserAgent } -TimeoutSec 300
            break
        } catch {
            if ($attempt -eq 4) { throw "Download failed after $attempt attempts: $Uri :: $($_.Exception.Message)" }
            Write-Host "  retry $attempt for $Uri in ${delay}s ($($_.Exception.Message))"
            Start-Sleep -Seconds $delay
            $delay *= 2
        }
    }
    if ($ExpectedSha256) {
        $actual = Get-Sha256Hex $tmp
        if ($actual -ne $ExpectedSha256.ToLowerInvariant()) {
            Remove-Item $tmp -Force
            throw "SHA-256 mismatch for $Uri. expected $ExpectedSha256, got $actual"
        }
    }
    Move-Item -Force $tmp $OutFile
}
