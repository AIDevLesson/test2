[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$Root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$Python = Join-Path $Root '.venv\Scripts\python.exe'
$Frontend = Join-Path $Root 'frontend'

function Resolve-NpmCmd {
    $command = Get-Command npm.cmd -ErrorAction SilentlyContinue
    if ($command) { return $command.Source }
    $default = 'C:\Program Files\nodejs\npm.cmd'
    if (Test-Path -LiteralPath $default) { return $default }
    throw 'npm.cmd was not found.'
}

function Invoke-Checked {
    param(
        [Parameter(Mandatory)] [string] $FilePath,
        [Parameter(Mandatory)] [string[]] $ArgumentList,
        [Parameter(Mandatory)] [string] $WorkingDirectory
    )
    Push-Location $WorkingDirectory
    try {
        & $FilePath @ArgumentList
        if ($LASTEXITCODE -ne 0) { throw "Command failed with exit code $LASTEXITCODE." }
    }
    finally { Pop-Location }
}

if (-not (Test-Path -LiteralPath $Python)) { throw 'The local .venv is missing. Run scripts/setup.ps1 first.' }
if (-not (Test-Path -LiteralPath (Join-Path $Frontend 'node_modules'))) { throw 'frontend/node_modules is missing. Run scripts/setup.ps1 first.' }
$npm = Resolve-NpmCmd

Invoke-Checked $Python @('-m', 'ruff', 'format', '--check', 'backend') $Root
Invoke-Checked $Python @('-m', 'ruff', 'check', 'backend') $Root
Invoke-Checked $Python @('-m', 'mypy', 'backend\patentpilot', 'backend\tests') $Root
Invoke-Checked $Python @('-m', 'pytest', 'backend\tests', '--cov=patentpilot', '--cov-report=term-missing', '--cov-fail-under=80') $Root
Invoke-Checked $Python @('-m', 'pip', 'check') $Root
Invoke-Checked $npm @('run', 'format:check') $Frontend
Invoke-Checked $npm @('run', 'lint') $Frontend
Invoke-Checked $npm @('run', 'typecheck') $Frontend
Invoke-Checked $npm @('run', 'test:coverage') $Frontend
Invoke-Checked $npm @('run', 'build') $Frontend

$server = $null
try {
    $listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, 0)
    $listener.Start()
    $smokePort = ([System.Net.IPEndPoint] $listener.LocalEndpoint).Port
    $listener.Stop()
    $server = Start-Process -FilePath $Python -ArgumentList @('-m', 'uvicorn', 'patentpilot.main:create_app', '--factory', '--host', '127.0.0.1', '--port', $smokePort) -WorkingDirectory $Root -WindowStyle Hidden -PassThru
    $health = $null
    for ($attempt = 0; $attempt -lt 40; $attempt++) {
        if ($server.HasExited) { throw 'Backend smoke process exited before becoming ready.' }
        try {
            $health = Invoke-RestMethod -Uri "http://127.0.0.1:$smokePort/api/v1/health" -TimeoutSec 2
            break
        }
        catch { Start-Sleep -Milliseconds 250 }
    }
    if (-not $health -or $health.status -ne 'ok') { throw 'Backend HTTP health smoke failed.' }

    if ($server.HasExited) { throw 'Backend smoke process exited unexpectedly.' }
    $runtime = Invoke-RestMethod -Uri "http://127.0.0.1:$smokePort/api/v1/runtime" -TimeoutSec 5
    if ($runtime.status -ne 'ready' -or $runtime.jurisdiction -ne 'KR' -or $runtime.ai_provider -ne 'mock' -or $runtime.external_ai_enabled -ne $false -or $runtime.outbound_network_enabled -ne $false -or $runtime.application_outbound_guard_enabled -ne $true -or $runtime.prior_art_status -ne 'not_searched') {
        throw 'Backend runtime safety smoke failed.'
    }
}
finally {
    if ($server -and -not $server.HasExited) {
        Stop-Process -Id $server.Id
        $null = $server.WaitForExit(5000)
    }
}

Write-Host 'PatentPilot checks passed.'
