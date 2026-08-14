$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$SystemPython = "D:\python\python.exe"

if (-not (Test-Path $SystemPython)) {
    $SystemPython = (Get-Command python.exe -ErrorAction Stop).Source
}

if (-not (Test-Path (Join-Path $ProjectRoot ".venv\Scripts\python.exe"))) {
    & $SystemPython -m venv (Join-Path $ProjectRoot ".venv")
}

& (Join-Path $ProjectRoot ".venv\Scripts\python.exe") -m pip install --disable-pip-version-check -e "$ProjectRoot\backend[dev]"
& (Join-Path $ProjectRoot ".venv\Scripts\python.exe") -m alembic -c "$ProjectRoot\backend\alembic.ini" upgrade head
Push-Location $ProjectRoot
try {
    npm install --no-audit --no-fund
} finally {
    Pop-Location
}

New-Item -ItemType Directory -Force -Path "E:\SemiScopeData" | Out-Null
Write-Host "SemiScope CN local environment is ready."
