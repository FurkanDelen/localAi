# scripts/start_local.ps1
# Start the Local English AI server in localhost-only mode (most private).
# Android app CANNOT connect in this mode.
# Use for development and testing on this PC only.
#
# Run from project root: .\scripts\start_local.ps1

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot

Write-Host ""
Write-Host "=== Local English AI — Local Mode ===" -ForegroundColor Cyan
Write-Host "Binding to 127.0.0.1 only. No external access." -ForegroundColor Gray
Write-Host ""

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

Write-Host ""
Write-Host "[OK] Starting server on http://127.0.0.1:8000" -ForegroundColor Green
Write-Host "[i]  API docs: http://127.0.0.1:8000/docs" -ForegroundColor Gray
Write-Host "[i]  Press CTRL+C to stop." -ForegroundColor Gray
Write-Host ""

Set-Location $ProjectRoot

# Force local mode regardless of .env
$env:INTEGRATION_MODE = "local"
$env:AI_SERVER_HOST = "127.0.0.1"

& "$ProjectRoot\venv\Scripts\python.exe" -m uvicorn server.main:app --host 127.0.0.1 --port 8000