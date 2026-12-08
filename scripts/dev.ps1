# Start the full local demo stack in separate PowerShell windows.
$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

Write-Host "==> Starting Cassandra (docker compose up -d)"
docker compose up -d
if ($LASTEXITCODE -ne 0) {
    throw "docker compose up failed"
}

Write-Host "==> Waiting for opsagent-cassandra to report healthy (up to 3 minutes)"
$deadline = (Get-Date).AddMinutes(3)
$healthy = $false
while ((Get-Date) -lt $deadline) {
    $status = docker inspect --format '{{.State.Health.Status}}' opsagent-cassandra 2>$null
    if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($status)) {
        Write-Host "  status: (container not ready)"
    }
    elseif ($status -eq "healthy") {
        Write-Host "  status: healthy"
        $healthy = $true
        break
    }
    else {
        Write-Host "  status: $status"
    }
    Start-Sleep -Seconds 5
}

if (-not $healthy) {
    throw "Cassandra did not become healthy within 3 minutes."
}

Write-Host "==> Applying schema (python -m opsagent.db.init)"
& .\.venv\Scripts\python.exe -m opsagent.db.init
if ($LASTEXITCODE -ne 0) {
    throw "opsagent.db.init failed"
}

Write-Host "==> Opening service windows"

$runnerCommand = '$host.UI.RawUI.WindowTitle = "Ops Agent - runner"; .\.venv\Scripts\python.exe -m opsagent.runner'
$workerCommand = '$host.UI.RawUI.WindowTitle = "Ops Agent - worker"; .\.venv\Scripts\python.exe -m opsagent.agent worker'
$apiCommand = '$host.UI.RawUI.WindowTitle = "Ops Agent - api"; .\.venv\Scripts\python.exe -m opsagent.api'
$dashboardCommand = '$host.UI.RawUI.WindowTitle = "Ops Agent - dashboard"; npm run dev'

Start-Process powershell -WorkingDirectory $root -ArgumentList "-NoExit -Command `"$runnerCommand`""
Start-Process powershell -WorkingDirectory $root -ArgumentList "-NoExit -Command `"$workerCommand`""
Start-Process powershell -WorkingDirectory $root -ArgumentList "-NoExit -Command `"$apiCommand`""
Start-Process powershell -WorkingDirectory (Join-Path $root "dashboard") -ArgumentList "-NoExit -Command `"$dashboardCommand`""

Write-Host ""
Write-Host "All services are starting in separate windows."
Write-Host "Dashboard: http://localhost:3000"
Write-Host "API docs:  http://localhost:8000/docs"
