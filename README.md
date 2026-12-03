# 🤖 Local AI Server

Tamamen **yerel** çalışan, gizliliğe önem veren bir yapay zeka sunucusu.  
Verileriniz hiçbir zaman dışarıya çıkmaz — her şey kendi bilgisayarınızda kalır.

---

## 🚀 Özellikler

- 🔒 **%100 Yerel** — Hiçbir veri dış sunuculara gönderilmez
- 🧠 **Ollama Entegrasyonu** — `qwen2.5`, `llama3`, `mistral` gibi modelleri destekler
- 💬 **Çok Turlu Konuşma** — Oturum bazlı konuşma hafızası
- 📚 **RAG Desteği** — Kendi bilgi tabanınızı ekleyip sorgulayabilirsiniz
- 🎓 **Öğretmen Modu** — Dil öğrenimi için özel öğretici AI modu
- 📊 **Profil Adaptasyonu** — Kullanıcı profiline göre yanıt uyarlaması
- 🔌 **REST API** — FastAPI tabanlı, hızlı ve modern API
- 📱 **Android / LAN Erişimi** — Aynı ağdaki cihazlardan erişim desteği

---

## 🛠️ Kurulum

### Gereksinimler

- Python 3.10+
- [Ollama](https://ollama.com) kurulu ve çalışıyor olmalı

### 1. Modeli İndir

```bash
ollama pull qwen2.5:7b-instruct-q4_K_M
```

### 2. Bağımlılıkları Kur

```bash
pip install -r requirements.txt
```

### 3. Ortam Değişkenlerini Ayarla

```bash
cp .env.example .env
# .env dosyasını düzenle
```

### 4. Sunucuyu Başlat

```bash
# Windows
./scripts/start.ps1

# veya direkt Python ile
uvicorn server.main:app --host 127.0.0.1 --port 8000
```

---

## ⚙️ Yapılandırma (`.env`)

| Değişken | Açıklama | Varsayılan |
|---|---|---|
| `AI_SERVER_HOST` | Sunucu adresi | `127.0.0.1` |
| `AI_SERVER_PORT` | Port | `8000` |
| `OLLAMA_BASE_URL` | Ollama adresi | `http://127.0.0.1:11434` |
| `OLLAMA_MODEL` | Kullanılacak model | `qwen2.5:7b-instruct-q4_K_M` |
| `INTEGRATION_MODE` | `local` veya `lan` | `local` |
| `AI_API_KEY` | LAN modu için API key | — |

---

## 📁 Proje Yapısı

```
local-ai/
├── server/          # FastAPI uygulama çekirdeği
│   ├── main.py          # Uygulama giriş noktası
│   ├── orchestrator.py  # İstek yönlendirme
│   ├── teacher.py       # Öğretmen modu
│   ├── chatbot.py       # Sohbet mantığı
│   ├── rag/             # Retrieval-Augmented Generation
│   └── ...
├── config/          # Yapılandırma dosyaları
├── data/            # Yerel veritabanı (git'e eklenmez)
├── knowledge/       # Bilgi tabanı dosyaları
├── memory/          # Konuşma hafızası (git'e eklenmez)
├── models/          # Model dosyaları (git'e eklenmez)
├── scripts/         # Başlatma ve yardımcı scriptler
├── tests/           # Test dosyaları
├── training/        # Model fine-tuning verileri
├── .env.example     # Örnek yapılandırma
└── requirements.txt # Python bağımlılıkları
```

---

## 🔌 API Kullanımı

Sunucu başladıktan sonra `http://localhost:8000/docs` adresinden Swagger UI'ya erişebilirsiniz.

```bash
# Örnek sohbet isteği
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Merhaba!", "session_id": "test"}'
```

---

## 🌐 LAN / Android Erişimi

Aynı Wi-Fi ağındaki telefonunuzdan erişmek için:

1. `.env` dosyasında `INTEGRATION_MODE=lan` yap
2. `AI_API_KEY` için güçlü bir key oluştur:
   ```bash
   python -c "import secrets; print(secrets.token_hex(32))"
   ```
3. `scripts/start_lan.ps1` ile başlat

---

## 🧪 Testler

```bash
# Tüm testleri çalıştır
python -m pytest tests/

# API testleri
./tests/test_api.ps1

# Benchmark
python scripts/benchmark.py
```

---

## 📄 Lisans

MIT License — kişisel ve ticari kullanıma açık.