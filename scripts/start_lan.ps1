# scripts/start_lan.ps1
# Start the Local English AI server in LAN mode.
# Allows Android app (LinguaForge) on the same WiFi to connect.
#
# SECURITY:
#   - Only run on trusted home/private WiFi
#   - Requires AI_API_KEY to be set in .env
#   - Never expose to public internet
#
# Run from project root: .\scripts\start_lan.ps1

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot

Write-Host ""
Write-Host "=== Local English AI — LAN Mode ===" -ForegroundColor Cyan
Write-Host "Project: $ProjectRoot" -ForegroundColor Gray
Write-Host ""
Write-Host "SECURITY REMINDER:" -ForegroundColor Yellow
Write-Host "  - Only use on trusted home/private WiFi" -ForegroundColor Yellow
Write-Host "  - Never run this on public or shared networks" -ForegroundColor Yellow
Write-Host ""

# Load .env to check configuration
$envFile = "$ProjectRoot\.env"
if (-not (Test-Path $envFile)) {
    Write-Host "ERROR: .env file not found at $envFile" -ForegroundColor Red
    Write-Host "Copy .env.example to .env and configure it first." -ForegroundColor Red
    exit 1
}

# Check Ollama
try {
    $null = Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/tags" -TimeoutSec 3
    Write-Host "[OK] Ollama is running." -ForegroundColor Green
} catch {
    Write-Host "[..] Starting Ollama (CPU mode)..." -ForegroundColor Yellow
    $env:CUDA_VISIBLE_DEVICES = "-1"
    $env:OLLAMA_NUM_GPU = "0"
    Start-Process -FilePath "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe" -ArgumentList "serve" -WindowStyle Minimized
    Start-Sleep -Seconds 4
    Write-Host "[OK] Ollama started." -ForegroundColor Green
}

# Get local IP for display
$localIP = (Get-NetIPAddress -AddressFamily IPv4 | Where-Object {
    $_.InterfaceAlias -notlike "*Loopback*" -and
    $_.InterfaceAlias -notlike "*WSL*" -and
    $_.IPAddress -notlike "169.*"
} | Select-Object -First 1).IPAddress

Write-Host ""
Write-Host "[OK] Starting server in LAN mode..." -ForegroundColor Green
Write-Host "     Local access  : http://127.0.0.1:8000" -ForegroundColor Gray
Write-Host "     Android access: http://${localIP}:8000" -ForegroundColor Cyan
Write-Host "     API docs       : http://127.0.0.1:8000/docs" -ForegroundColor Gray
Write-Host ""
Write-Host "[i]  Android app must include header: X-API-Key: <your key>" -ForegroundColor Gray
Write-Host "[i]  Press CTRL+C to stop." -ForegroundColor Gray
Write-Host ""

Set-Location $ProjectRoot
& "$ProjectRoot\venv\Scripts\python.exe" -m uvicorn server.main:app --host 0.0.0.0 --port 8000