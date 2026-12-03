# GPU mode (default) — RTX 4060 Laptop
# Ollama detects GPU automatically.
# Do NOT set CUDA_VISIBLE_DEVICES when using GPU.
Write-Host "Starting Ollama with GPU..." -ForegroundColor Green
& "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe" serve