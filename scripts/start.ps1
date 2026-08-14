param(
    [switch]$NoBrowser
)

$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$LogRoot = Join-Path $ProjectRoot "logs"
$DataRoot = "E:\SemiScopeData"

New-Item -ItemType Directory -Force -Path $LogRoot, $DataRoot | Out-Null

if (-not (Test-Path $Python)) {
    throw "Python environment is missing. Run scripts\setup.ps1 first."
}
if (-not (Test-Path (Join-Path $ProjectRoot "node_modules"))) {
    throw "Web dependencies are missing. Run scripts\setup.ps1 first."
}

function Test-Port([int]$Port) {
    return $null -ne (Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue)
}

if (-not (Test-Port 8765)) {
    Start-Process `
        -FilePath $Python `
        -ArgumentList @("-m", "uvicorn", "semiscope.main:app", "--host", "127.0.0.1", "--port", "8765") `
        -WorkingDirectory $ProjectRoot `
        -WindowStyle Hidden `
        -RedirectStandardOutput (Join-Path $LogRoot "backend.out.log") `
        -RedirectStandardError (Join-Path $LogRoot "backend.err.log")
}

if (-not (Test-Port 3000)) {
    $Npm = (Get-Command npm.cmd -ErrorAction Stop).Source
    Start-Process `
        -FilePath $Npm `
        -ArgumentList @("run", "dev", "--", "--host", "127.0.0.1", "--port", "3000") `
        -WorkingDirectory $ProjectRoot `
        -WindowStyle Hidden `
        -RedirectStandardOutput (Join-Path $LogRoot "frontend.out.log") `
        -RedirectStandardError (Join-Path $LogRoot "frontend.err.log")
}

$Ready = $false
for ($Attempt = 0; $Attempt -lt 40; $Attempt++) {
    try {
        $Response = Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:8765/api/health" -TimeoutSec 2
        if ($Response.StatusCode -eq 200 -and (Test-Port 3000)) {
            $Ready = $true
            break
        }
    } catch {
        Start-Sleep -Milliseconds 500
    }
}

if (-not $Ready) {
    throw "Services did not become ready. Check the logs folder."
}

if (-not $NoBrowser) {
    Start-Process "http://127.0.0.1:3000"
}
Write-Host "SemiScope CN is ready: http://127.0.0.1:3000"
Write-Host "AI remains disabled; local collection, gates, and reports are available."
