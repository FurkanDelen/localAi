# scripts/start_server.ps1
# Start the Local AI server.
# Run this from the local-ai directory in PowerShell.
# Usage: .\scripts\start_server.ps1

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = Split-Path -Parent $ScriptDir

Set-Location $ProjectRoot

$VenvPython = Join-Path $ProjectRoot "venv\Scripts\python.exe"

if (-not (Test-Path $VenvPython)) {
    Write-Error "Virtual environment not found. Run setup first."
    exit 1
}

# Load .env if it exists
$EnvFile = Join-Path $ProjectRoot "config\.env"
if (Test-Path $EnvFile) {
    Get-Content $EnvFile | ForEach-Object {
        if ($_ -match "^\s*([^#][^=]+)=(.*)$") {
            [System.Environment]::SetEnvironmentVariable($matches[1].Trim(), $matches[2].Trim())
        }
    }
    Write-Host ".env loaded from config\.env" -ForegroundColor Green
}

Write-Host "Starting Local English AI Server..." -ForegroundColor Cyan
Write-Host "Model: $($env:OLLAMA_MODEL ?? 'qwen2.5:7b-instruct-q4_K_M')" -ForegroundColor Cyan
Write-Host "Bound to: 127.0.0.1:8000 (local only)" -ForegroundColor Green
Write-Host "API docs: http://127.0.0.1:8000/docs" -ForegroundColor Cyan
Write-Host ""
Write-Host "Make sure Ollama is running in another terminal:" -ForegroundColor Yellow
Write-Host "  ollama serve" -ForegroundColor Yellow
Write-Host ""

& $VenvPython -m uvicorn server.main:app --host 127.0.0.1 --port 8000 --reload