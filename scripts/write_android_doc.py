"""Writes integration/ANDROID_INTEGRATION.md"""
import pathlib

content = """\
# LinguaForge Android Integration Guide

## Architecture

```
Android Phone (LinguaForge)
        |
        | HTTP + X-API-Key header
        | Same WiFi network only
        v
PC Local AI Server (192.168.1.12:8000)
        |
        v
Ollama (127.0.0.1:11434) -- Qwen2.5 7B local inference
```

## Security Model

| Layer | Protection |
|---|---|
| Network | Same WiFi LAN only - not internet-facing |
| Authentication | X-API-Key header on every request |
| Binding | 0.0.0.0:8000 (LAN) or 127.0.0.1:8000 (local only) |
| Data | All inference local - no cloud AI calls |
| Secrets | API key in .env - never hardcoded |

Risk: any device on your WiFi that knows the key can access the server.
Use only on trusted home networks. HTTP (not HTTPS) - not encrypted in transit.
For maximum security, use WireGuard VPN (see below).

---

## Quick Setup

### 1 - Get your PC LAN IP

```powershell
Invoke-RestMethod http://127.0.0.1:8000/integration/info | ConvertTo-Json
```

Note the android_base_url value - example: http://192.168.1.12:8000

### 2 - Start in LAN mode

```powershell
cd C:\\Users\\furka\\Desktop\\english-game\\local-ai
.\\scripts\\start_lan.ps1
```

### 3 - Verify LAN mode

```powershell
Invoke-RestMethod http://127.0.0.1:8000/integration/status | ConvertTo-Json
```

Expected: mode=lan, lan_ready=true, api_key_required=true

### 4 - Allow port through Windows Firewall (run as Administrator once)

```powershell
New-NetFirewallRule -DisplayName "Local AI Server" -Direction Inbound -Protocol TCP -LocalPort 8000 -Action Allow
```

To remove later:
```powershell
Remove-NetFirewallRule -DisplayName "Local AI Server"
```

### 5 - Configure LinguaForge Android app

| Setting | Value |
|---|---|
| Base URL | http://192.168.1.12:8000 |
| API Key Header | X-API-Key |
| API Key Value | value from .env AI_API_KEY |

---

## Android Kotlin/Retrofit Example

```kotlin
// ApiKeyInterceptor.kt
class ApiKeyInterceptor(private val apiKey: String) : Interceptor {
    override fun intercept(chain: Interceptor.Chain): Response {
        val request = chain.request().newBuilder()
            .addHeader("X-API-Key", apiKey)
            .addHeader("Content-Type", "application/json")
            .build()
        return chain.proceed(request)
    }
}

// NetworkModule.kt
val okHttpClient = OkHttpClient.Builder()
    .addInterceptor(ApiKeyInterceptor(BuildConfig.LOCAL_AI_API_KEY))
    .connectTimeout(30, TimeUnit.SECONDS)
    .readTimeout(180, TimeUnit.SECONDS)
    .build()
```

Store the API key in local.properties (never in source control):
```
LOCAL_AI_API_KEY=261cc3e770538ad153c7a937daf8ec5c43cbf8ec03ce0afbf3640bca8e272d4f
LOCAL_AI_BASE_URL=http://192.168.1.12:8000
```

---

## Key Endpoints for LinguaForge

### Health check (no auth required)
GET /health

### Generate reading
POST /generate-reading
{"level":"B2","topic":"Technology","word_count":400}

### Extract vocabulary
POST /extract-vocabulary
{"text":"...","level":"B1","max_words":10}

### Explain a word
POST /explain-word
{"word":"photosynthesis","context":"Plants use photosynthesis.","level":"B1"}

### Generate quiz
POST /generate-quiz
{"text":"...","level":"B2","num_questions":5,"quiz_type":"multiple_choice"}

### Chatbot (stateful)
POST /chatbot
{"message":"...","session_id":"user_123","temperature":0.7}

---

## Recommended Timeouts

| Endpoint | Timeout |
|---|---|
| /health | 5s |
| /explain-word | 60s |
| /extract-vocabulary | 90s |
| /generate-quiz | 120s |
| /generate-reading | 180s |
| /chatbot | 120s |

CPU inference is slow. Always show a loading indicator.

---

## Switching Modes

### Local only (development)
Set in .env: INTEGRATION_MODE=local, AI_SERVER_HOST=127.0.0.1
Run: .\\scripts\\start_local.ps1

### LAN mode (Android)
Set in .env: INTEGRATION_MODE=lan, AI_SERVER_HOST=0.0.0.0, AI_API_KEY=<key>
Run: .\\scripts\\start_lan.ps1

---

## Optional: WireGuard VPN (Maximum Security)

1. Install WireGuard on PC: https://www.wireguard.com/install/
2. Install WireGuard on Android phone
3. Create tunnel between phone and PC
4. Keep server on 127.0.0.1 (local mode)
5. Android accesses PC through encrypted VPN tunnel

Benefits: server never exposed to full LAN, traffic encrypted end-to-end.

---

## Troubleshooting

### Android cannot connect
1. Both devices on same WiFi?
2. Windows Firewall rule added for port 8000?
3. Server in LAN mode? Check /integration/status
4. Try URL in phone browser: http://192.168.1.12:8000/health

### 401 Unauthorized
- X-API-Key header present on every request?
- Key value matches AI_API_KEY in .env exactly?

### Slow responses
- CPU inference takes 30-180 seconds
- Show loading spinner in Android UI
- Use shorter prompts for real-time features

### PC IP changed
- Run /integration/info to get new IP
- Update Android app settings
- Set static IP for PC in router settings
"""

out = pathlib.Path("C:/Users/furka/Desktop/english-game/local-ai/integration/ANDROID_INTEGRATION.md")
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(content, encoding="utf-8")
print(f"Written {out} ({len(content)} bytes)")