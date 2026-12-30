# LinguaForge AI - Start All Services

Write-Host "========================================" -ForegroundColor Cyan
Write-Host " LinguaForge AI - Starting Services" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan

Write-Host "[1/4] Stopping existing processes..." -ForegroundColor Yellow
Stop-Process -Name "ollama" -Force -ErrorAction SilentlyContinue
Start-Sleep -Seconds 2

Write-Host "[2/4] Starting Ollama (CPU mode)..." -ForegroundColor Yellow
$ollamaPath = "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe"
$env:CUDA_VISIBLE_DEVICES = "-1"
$env:OLLAMA_NUM_GPU = "0"
Start-Process -FilePath $ollamaPath -ArgumentList "serve" -WindowStyle Normal
Start-Sleep -Seconds 4

Write-Host "[3/4] Starting FastAPI server..." -ForegroundColor Yellow
$serverDir = Split-Path -Parent $PSScriptRoot
$python = Join-Path $serverDir "venv\Scripts\python.exe"
Start-Process -FilePath "powershell.exe" -ArgumentList "-NoExit", "-Command", "Set-Location '$serverDir'; & '$python' -m uvicorn server.main:app --host 0.0.0.0 --port 8000" -WindowStyle Normal
Start-Sleep -Seconds 3

Write-Host "[4/4] Starting chatbot UI server..." -ForegroundColor Yellow
# The chatbot UI lives in a separate "english-game" folder next to this project
$uiDir = Join-Path (Split-Path -Parent $serverDir) "english-game"
Start-Process -FilePath "powershell.exe" -ArgumentList "-NoExit", "-Command", "Set-Location '$uiDir'; & '$python' -m http.server 3000" -WindowStyle Normal
Start-Sleep -Seconds 2

Write-Host ""
Write-Host "All services started!" -ForegroundColor Green
Write-Host ""
Write-Host "Chatbot:  http://localhost:3000/linguaforge-chat.html" -ForegroundColor Cyan
Write-Host "API:      http://127.0.0.1:8000" -ForegroundColor Cyan
Write-Host "API Key:  see AI_API_KEY in .env" -ForegroundColor Yellow
Write-Host ""

Start-Sleep -Seconds 3
Start-Process "http://localhost:3000/linguaforge-chat.html"
Write-Host "Done." -ForegroundColor Green