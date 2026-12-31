# Builds only against a deployed, isolated test instance. No tokens or production credentials.
param([Parameter(Mandatory)][uri]$Origin, [Parameter(Mandatory)][guid]$DestinationId)
$ErrorActionPreference = 'Stop'
if ($Origin.Scheme -ne 'https' -or $Origin.UserInfo -or $Origin.PathAndQuery -ne '/' -or $Origin.Fragment) {
    throw 'Provide a clean HTTPS origin.'
}
$base = $Origin.GetLeftPart([UriPartial]::Authority)
$addresses = [Net.Dns]::GetHostAddresses($Origin.DnsSafeHost)
if (-not $addresses) { throw 'No address for the test server.' }
foreach ($address in $addresses) {
    if ($address.IsIPv4MappedToIPv6) { $address = $address.MapToIPv4() }
    if ([Net.IPAddress]::IsLoopback($address) -or $address.IsIPv6LinkLocal -or
        $address.ToString() -match '^(0\.|10\.|127\.|169\.254\.|172\.(1[6-9]|2\d|3[01])\.|192\.168\.|100\.(6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.|f[cd][\da-f]{2}:|::($|1$))') {
        throw 'This address requires a local or private network.'
    }
}
function Get-RovaTestResponse([string]$Path) {
    Invoke-RestMethod -Uri "$base$Path" -MaximumRedirection 0 -TimeoutSec 30
}
$ready = Get-RovaTestResponse '/readyz'
$info = Get-RovaTestResponse '/api/v1/environment'
if ($ready.status -ne 'ready' -or $ready.mode -ne 'demo' -or $info.mode -ne 'demo' -or
    !$info.demo_sign_in -or !$info.simulated_data -or $info.demo_accounts.key -contains 'admin') {
    throw 'Expected a healthy isolated test API without a demo admin account.'
}
$nearby = Get-RovaTestResponse "/api/v1/quiet-nearby?destination_id=$DestinationId"
if ($nearby.alternatives.Count -lt 5) { throw 'Select a seeded destination with at least five alternatives.' }
Push-Location "$PSScriptRoot/.."
try {
    if (-not $env:JAVA_HOME) { $env:JAVA_HOME = 'C:\Program Files\Java\jdk-21' }
    & .\gradlew.bat :app:assembleDemoDebug "-Prova.api.baseUrl.demo=$base"
    if ($LASTEXITCODE -ne 0) { throw 'Private test build failed.' }
} finally {
    Pop-Location
}
