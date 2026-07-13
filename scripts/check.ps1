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
Invoke-Checked $Python @('-m', 'pytest', 'backend\tests', '-k', 'not bundle_wide_reference_scan_budget_fails_closed_before_expensive_validation and not repeated_clause_coverage_reuses_block_local_assertion_index', '--cov=patentpilot', '--cov-report=term-missing', '--cov-fail-under=80') $Root
Invoke-Checked $Python @('-m', 'pytest', 'backend\tests\domain\test_anti_fabrication.py::test_bundle_wide_reference_scan_budget_fails_closed_before_expensive_validation', 'backend\tests\domain\test_anti_fabrication.py::test_repeated_clause_coverage_reuses_block_local_assertion_index', '-q') $Root
Invoke-Checked $Python @('-m', 'pip', 'check') $Root
Invoke-Checked $npm @('run', 'format:check') $Frontend
Invoke-Checked $npm @('run', 'lint') $Frontend
Invoke-Checked $npm @('run', 'typecheck') $Frontend
Invoke-Checked $npm @('run', 'test:coverage') $Frontend
Invoke-Checked $npm @('run', 'build') $Frontend
Invoke-Checked $npm @('audit', '--omit=dev', '--audit-level=high') $Frontend

$server = $null
$previousEnv = $env:PATENTPILOT_ENV
$previousPort = $env:PATENTPILOT_PORT
try {
    $listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, 0)
    $listener.Start()
    $smokePort = ([System.Net.IPEndPoint] $listener.LocalEndpoint).Port
    $listener.Stop()
    $env:PATENTPILOT_ENV = 'production'
    $env:PATENTPILOT_PORT = [string] $smokePort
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
    $spa = Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:$smokePort/" -TimeoutSec 5
    if ($spa.StatusCode -ne 200 -or $spa.Content -notmatch '<div id="root"></div>' -or $spa.Headers['Content-Security-Policy'] -notmatch "default-src 'self'") {
        throw 'Production same-origin SPA smoke failed.'
    }
}
finally {
    if ($server -and -not $server.HasExited) {
        Stop-Process -Id $server.Id
        $null = $server.WaitForExit(5000)
    }
    $env:PATENTPILOT_ENV = $previousEnv
    $env:PATENTPILOT_PORT = $previousPort
}

Write-Host 'PatentPilot checks passed.'
