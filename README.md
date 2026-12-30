# Local AI

A self-hosted AI server for learning English. It runs a language model on your own computer through
[Ollama](https://ollama.com) and exposes it as a REST API, so conversations and learning history stay on your machine.

## Features

- **Chat and teacher mode** - conversations with session memory, plus a tutor that explains grammar and evaluates answers, with streaming responses
- **Learning engine** - tracks mistakes and mastery per topic, plans what to study next, schedules vocabulary reviews
- **Content generation** - reading passages by CEFR level, vocabulary extraction, quizzes
- **RAG** - answers grounded in the Markdown files in `knowledge/` or in your own documents (optional)
- **LAN access** - use it from a phone on the same Wi-Fi, protected by an API key

## Tech stack

Python, FastAPI, Ollama (`qwen2.5:7b-instruct` by default), SQLite, ChromaDB and sentence-transformers for RAG.

## Getting started

Requirements: Python 3.10+ and a running Ollama installation.

```bash
git clone https://github.com/FurkanDelen/localAi.git
cd localAi
ollama pull qwen2.5:7b-instruct-q4_K_M

pip install -r requirements.txt          # core server
pip install -r config/requirements.txt   # optional: adds the RAG dependencies

cp .env.example .env
uvicorn server.main:app --host 127.0.0.1 --port 8000
```

On Windows, `scripts/start.ps1` starts Ollama and the server together.

Interactive API documentation is at <http://127.0.0.1:8000/docs>.

```bash
curl -X POST http://127.0.0.1:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"messages": [{"role": "user", "content": "Explain the past simple tense."}]}'
```

## Configuration

Settings are read from `.env`:

| Variable | Default | Description |
|---|---|---|
| `AI_SERVER_HOST` | `127.0.0.1` | Address the server listens on |
| `AI_SERVER_PORT` | `8000` | Port |
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | Ollama address |
| `OLLAMA_MODEL` | `qwen2.5:7b-instruct-q4_K_M` | Model to use |
| `INTEGRATION_MODE` | `local` | `local` for this computer only, `lan` for the local network |
| `AI_API_KEY` | empty | Required in `lan` mode, sent as the `X-API-Key` header |

For LAN access, set `INTEGRATION_MODE=lan`, generate a key and run `scripts/start_lan.ps1`:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

See [integration/ANDROID_INTEGRATION.md](integration/ANDROID_INTEGRATION.md) for the phone setup.

## Project structure

| Path | Contents |
|---|---|
| `server/` | FastAPI app, request routing, teacher and chatbot logic, prompts |
| `learning/` | Error tracking, mastery, study planning |
| `rag/` | Document loading, chunking, vector store, retrieval |
| `memory/` | Short-term and long-term memory |
| `data/` | SQLite access layer (the database itself is not committed) |
| `knowledge/` | Grammar, vocabulary and exam notes used by RAG |
| `integration/` | API key check and LAN information |
| `config/` | Settings |
| `scripts/` | Start scripts and benchmarks |
| `tests/` | Offline regression suite and live API tests |

## Tests

The regression suite needs neither Ollama nor a running server. Its RAG checks need the optional
dependencies and an indexed knowledge base:

```bash
python scripts/index_knowledge_base.py
python tests/regression/run_regression.py
```

The other files in `tests/` are scripts, and several of them need the server to be running.

## License

[MIT](LICENSE)
