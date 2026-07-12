[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$Root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$Python = Join-Path $Root '.venv\Scripts\python.exe'
$Frontend = Join-Path $Root 'frontend'

if (-not (Test-Path -LiteralPath $Python)) { throw 'The local .venv is missing. Run scripts/setup.ps1 first.' }
if (-not (Test-Path -LiteralPath (Join-Path $Frontend 'node_modules'))) { throw 'frontend/node_modules is missing. Run scripts/setup.ps1 first.' }

$npmCommand = Get-Command npm.cmd -ErrorAction SilentlyContinue
$npm = if ($npmCommand) { $npmCommand.Source } else { 'C:\Program Files\nodejs\npm.cmd' }
if (-not (Test-Path -LiteralPath $npm)) { throw 'npm.cmd was not found.' }

$backend = Start-Process -FilePath $Python -ArgumentList @('-m', 'uvicorn', 'patentpilot.main:create_app', '--factory', '--host', '127.0.0.1', '--port', '8000') -WorkingDirectory $Root -WindowStyle Hidden -PassThru
try {
    Start-Sleep -Milliseconds 500
    if ($backend.HasExited) { throw 'Backend development server failed to start.' }
    Push-Location $Frontend
    try {
        & $npm run dev -- --host 127.0.0.1
        if ($LASTEXITCODE -ne 0) { throw 'Frontend development server failed.' }
    }
    finally { Pop-Location }
}
finally {
    if (-not $backend.HasExited) {
        Stop-Process -Id $backend.Id
        $null = $backend.WaitForExit(5000)
    }
}
