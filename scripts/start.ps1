# scripts/start.ps1
# Start the Local English AI server (CPU mode, privacy-safe).
# Run from the project root: .\scripts\start.ps1

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot

Write-Host "=== Local English AI Server ===" -ForegroundColor Cyan
Write-Host "Project: $ProjectRoot" -ForegroundColor Gray
Write-Host "Mode: CPU (GPU can be enabled by removing CUDA_VISIBLE_DEVICES)" -ForegroundColor Gray
Write-Host ""

# Check Ollama
$ollamaRunning = $false
try {
    $response = Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/tags" -TimeoutSec 3
    $ollamaRunning = $true
    Write-Host "[OK] Ollama is already running." -ForegroundColor Green
} catch {
    Write-Host "[..] Starting Ollama in CPU mode..." -ForegroundColor Yellow
    $env:CUDA_VISIBLE_DEVICES = "-1"
    $env:OLLAMA_NUM_GPU = "0"
    Start-Process -FilePath "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe" -ArgumentList "serve" -WindowStyle Minimized
    Start-Sleep -Seconds 3
    Write-Host "[OK] Ollama started." -ForegroundColor Green
}

Write-Host ""
Write-Host "[..] Starting FastAPI server on 127.0.0.1:8000..." -ForegroundColor Yellow
Write-Host "[i]  API docs: http://127.0.0.1:8000/docs" -ForegroundColor Gray
Write-Host "[i]  Press CTRL+C to stop." -ForegroundColor Gray
Write-Host ""

Set-Location $ProjectRoot
& "$ProjectRoot\venv\Scripts\python.exe" -m uvicorn server.main:app --host 127.0.0.1 --port 8000 --reload