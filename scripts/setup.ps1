[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$Root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$VenvPython = Join-Path $Root '.venv\Scripts\python.exe'
$Frontend = Join-Path $Root 'frontend'

function Resolve-Python312 {
    $candidates = @()
    if ($env:PATENTPILOT_PYTHON) {
        $candidates += [pscustomobject]@{ Path = $env:PATENTPILOT_PYTHON; Prefix = @() }
    }
    $pythonCommand = Get-Command python.exe -ErrorAction SilentlyContinue
    if ($pythonCommand) {
        $candidates += [pscustomobject]@{ Path = $pythonCommand.Source; Prefix = @() }
    }
    $pyCommand = Get-Command py.exe -ErrorAction SilentlyContinue
    if ($pyCommand) {
        $candidates += [pscustomobject]@{ Path = $pyCommand.Source; Prefix = @('-3.12') }
    }
    $codexPython = Join-Path $env:USERPROFILE '.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe'
    if (Test-Path -LiteralPath $codexPython) {
        $candidates += [pscustomobject]@{ Path = $codexPython; Prefix = @() }
    }

    foreach ($candidate in $candidates) {
        if (-not (Test-Path -LiteralPath $candidate.Path)) { continue }
        $version = & $candidate.Path @($candidate.Prefix) -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
        if ($LASTEXITCODE -eq 0 -and $version.Trim() -eq '3.12') { return $candidate }
    }
    throw 'Python 3.12 runtime was not found. Set PATENTPILOT_PYTHON to a trusted Python 3.12 executable.'
}

function Resolve-NpmCmd {
    $command = Get-Command npm.cmd -ErrorAction SilentlyContinue
    if ($command) { return $command.Source }
    $default = 'C:\Program Files\nodejs\npm.cmd'
    if (Test-Path -LiteralPath $default) { return $default }
    throw 'npm.cmd was not found.'
}

$runtime = Resolve-Python312
if (Test-Path -LiteralPath $VenvPython) {
    $venvVersion = & $VenvPython -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
    if ($LASTEXITCODE -ne 0 -or $venvVersion.Trim() -ne '3.12') {
        throw 'The existing .venv is not a usable Python 3.12 environment. It was not deleted.'
    }
}
elseif (Test-Path -LiteralPath (Join-Path $Root '.venv')) {
    throw 'An incomplete .venv directory exists. It was not deleted.'
}
else {
    & $runtime.Path @($runtime.Prefix) -m venv (Join-Path $Root '.venv')
    if ($LASTEXITCODE -ne 0) { throw 'Failed to create the Python virtual environment.' }
}

Push-Location $Root
try {
    & $VenvPython -m pip install --disable-pip-version-check --requirement 'requirements.lock'
    if ($LASTEXITCODE -ne 0) { throw 'Backend locked dependency installation failed.' }
    & $VenvPython -m pip install --disable-pip-version-check --no-deps --editable '.'
    if ($LASTEXITCODE -ne 0) { throw 'Backend package installation failed.' }
}
finally { Pop-Location }

$npm = Resolve-NpmCmd
if (-not (Test-Path -LiteralPath (Join-Path $Frontend 'package-lock.json'))) {
    throw 'frontend/package-lock.json is missing; refusing an unlocked installation.'
}
$env:npm_config_cache = Join-Path $env:TEMP 'patentpilot-npm-cache'
Push-Location $Frontend
try {
    & $npm ci --no-audit --no-fund
    if ($LASTEXITCODE -ne 0) { throw 'Frontend dependency installation failed.' }
}
finally { Pop-Location }

Write-Host 'PatentPilot local dependencies are installed.'
