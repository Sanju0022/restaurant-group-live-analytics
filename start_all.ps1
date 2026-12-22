# One-command startup for the Saffron Group dashboards.
# Brings up Postgres, seeds it if empty, starts the live streamer, and opens
# both dashboards in their own windows.
#
# Usage:  .\start_all.ps1

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

function Test-DockerRunning {
    docker ps *> $null
    return $?
}

Write-Host "Checking Docker Desktop..." -ForegroundColor Cyan
if (-not (Test-DockerRunning)) {
    Write-Host "Docker daemon not reachable - launching Docker Desktop..." -ForegroundColor Yellow
    $dockerExe = "C:\Program Files\Docker\Docker\Docker Desktop.exe"
    if (Test-Path $dockerExe) {
        Start-Process $dockerExe
    } else {
        Write-Host "Could not find Docker Desktop at '$dockerExe'. Start it manually, then re-run this script." -ForegroundColor Red
        exit 1
    }
    $waited = 0
    while (-not (Test-DockerRunning)) {
        if ($waited -ge 90) {
            Write-Host "Docker still not ready after 90s. Start it manually, then re-run this script." -ForegroundColor Red
            exit 1
        }
        Start-Sleep -Seconds 3
        $waited += 3
    }
}
Write-Host "Docker is up." -ForegroundColor Green

Write-Host "Starting Postgres container..." -ForegroundColor Cyan
docker compose up -d

Write-Host "Waiting for Postgres to be healthy..." -ForegroundColor Cyan
$waited = 0
while ($true) {
    $status = docker inspect --format='{{.State.Health.Status}}' saffron_live_db 2>$null
    if ($status -eq "healthy") { break }
    if ($waited -ge 60) {
        Write-Host "Postgres didn't become healthy within 60s. Check 'docker compose logs'." -ForegroundColor Red
        exit 1
    }
    Start-Sleep -Seconds 2
    $waited += 2
}
Write-Host "Postgres is healthy." -ForegroundColor Green

Write-Host "Checking whether the historical dataset is loaded..." -ForegroundColor Cyan
$countOutput = python streaming/check_seeded.py
$histCount = 0
[int]::TryParse(($countOutput | Select-Object -Last 1), [ref]$histCount) | Out-Null
if ($histCount -eq 0) {
    Write-Host "Seeding historical dataset (dataset/*.csv -> Postgres)..." -ForegroundColor Cyan
    python streaming/seed_from_csv.py
} else {
    Write-Host "Historical dataset already loaded ($histCount orders) - skipping seed." -ForegroundColor Green
}

Write-Host "Starting the live streamer in a new window..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$PSScriptRoot'; python streaming/producer.py"
Start-Sleep -Milliseconds 800

Write-Host "Starting app_live.py on port 8501..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$PSScriptRoot'; python -m streamlit run app_live.py --server.port 8501"
Start-Sleep -Milliseconds 800

Write-Host "Starting app.py on port 8504..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$PSScriptRoot'; python -m streamlit run app.py --server.port 8504"

Write-Host ""
Write-Host "Waiting for both dashboards to come up..." -ForegroundColor Cyan
function Wait-Port($port, $label, $timeoutSec = 45) {
    $waited = 0
    while ($waited -lt $timeoutSec) {
        if ((Test-NetConnection -ComputerName localhost -Port $port -WarningAction SilentlyContinue -InformationLevel Quiet)) {
            Write-Host "  $label is up: http://localhost:$port" -ForegroundColor Green
            return $true
        }
        Start-Sleep -Seconds 2
        $waited += 2
    }
    Write-Host "  $label didn't come up on port $port within ${timeoutSec}s - check its terminal window for errors." -ForegroundColor Red
    return $false
}
$liveOk = Wait-Port 8501 "app_live.py (Executive alerts)"
$mainOk = Wait-Port 8504 "app.py (full analysis suite)"

Write-Host ""
if ($liveOk -and $mainOk) {
    Write-Host "All set." -ForegroundColor Green
} else {
    Write-Host "One or more dashboards did not start cleanly - see warnings above." -ForegroundColor Yellow
}
Write-Host "  Live Operations & Executive Alerts:  http://localhost:8501"
Write-Host "  Full analysis suite:                 http://localhost:8504"
Write-Host "  Streamer is running in its own window - close it to stop streaming."
Write-Host "  Stop Postgres later with:  docker compose down"
