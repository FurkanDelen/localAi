# tests/test_api.ps1
# Quick API smoke tests using PowerShell's Invoke-RestMethod.
# Run after starting the server and Ollama.
# Usage: .\tests\test_api.ps1

$BaseUrl = "http://127.0.0.1:8000"

function Test-Endpoint {
    param($Name, $Method, $Url, $Body)
    Write-Host "`n=== $Name ===" -ForegroundColor Cyan
    try {
        if ($Body) {
            $result = Invoke-RestMethod -Method $Method -Uri $Url `
                -ContentType "application/json" `
                -Body ($Body | ConvertTo-Json -Depth 10) `
                -TimeoutSec 180
        } else {
            $result = Invoke-RestMethod -Method $Method -Uri $Url -TimeoutSec 10
        }
        Write-Host "SUCCESS" -ForegroundColor Green
        $result | ConvertTo-Json -Depth 10 | Write-Host
    } catch {
        Write-Host "FAILED: $($_.Exception.Message)" -ForegroundColor Red
    }
}

# 1. Health check
Test-Endpoint -Name "GET /health" -Method GET -Url "$BaseUrl/health"

# 2. CEFR levels
Test-Endpoint -Name "GET /cefr-levels" -Method GET -Url "$BaseUrl/cefr-levels"

# 3. Chat
Test-Endpoint -Name "POST /chat" -Method POST -Url "$BaseUrl/chat" -Body @{
    messages = @(
        @{ role = "user"; content = "What does 'vocabulary' mean?" }
    )
    temperature = 0.7
}

# 4. Generate reading (A1 — fast, short)
Test-Endpoint -Name "POST /generate-reading (A1)" -Method POST -Url "$BaseUrl/generate-reading" -Body @{
    level = "A1"
    topic = "My Family"
    word_count = 80
}

# 5. Explain word
Test-Endpoint -Name "POST /explain-word" -Method POST -Url "$BaseUrl/explain-word" -Body @{
    word = "diligent"
    context = "She was a diligent student who always finished her homework on time."
    level = "B1"
}

Write-Host "`nAll tests completed." -ForegroundColor Cyan