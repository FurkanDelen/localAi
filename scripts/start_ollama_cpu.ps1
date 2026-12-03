# scripts/start_ollama_cpu.ps1
# Start Ollama in CPU-only mode.
# Use this if GPU inference fails with CUDA errors.
# Usage: .\scripts\start_ollama_cpu.ps1

Write-Host "Stopping any running Ollama processes..." -ForegroundColor Yellow
Stop-Process -Name "ollama" -Force -ErrorAction SilentlyContinue
Start-Sleep -Seconds 2

Write-Host "Starting Ollama in CPU-only mode..." -ForegroundColor Cyan
Write-Host "This is slower than GPU mode but fully functional." -ForegroundColor Yellow
Write-Host "Press Ctrl+C to stop." -ForegroundColor Yellow
Write-Host ""

$env:CUDA_VISIBLE_DEVICES = "-1"
$env:OLLAMA_NUM_GPU = "0"

$OllamaExe = "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe"

if (-not (Test-Path $OllamaExe)) {
    Write-Error "Ollama not found at $OllamaExe"
    exit 1
}

& $OllamaExe serve