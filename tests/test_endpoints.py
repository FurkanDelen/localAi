# tests/test_endpoints.py
# Automated endpoint tests for the Local English AI server.
# Run with: python tests/test_endpoints.py
# Server must be running on 127.0.0.1:8000 before running these tests.

import sys
import json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    import httpx
except ImportError:
    print("httpx not installed. Run: pip install httpx")
    sys.exit(1)

BASE_URL = "http://127.0.0.1:8000"
TIMEOUT = 180  # seconds — CPU inference is slow

passed = 0
failed = 0


def test(name: str, method: str, path: str, body: dict = None, expect_keys: list = None):
    global passed, failed
    url = f"{BASE_URL}{path}"
    print(f"\n--- {name} ---")
    try:
        with httpx.Client(timeout=TIMEOUT) as client:
            if method == "GET":
                r = client.get(url)
            else:
                r = client.post(url, json=body)

        if r.status_code not in (200, 201):
            print(f"  FAIL: HTTP {r.status_code} — {r.text[:200]}")
            failed += 1
            return

        data = r.json()
        if expect_keys:
            missing = [k for k in expect_keys if k not in data]
            if missing:
                print(f"  FAIL: Missing keys: {missing}")
                print(f"  Got: {list(data.keys())}")
                failed += 1
                return

        print(f"  PASS: HTTP {r.status_code}")
        if expect_keys:
            for k in expect_keys:
                val = data[k]
                preview = str(val)[:80] if not isinstance(val, (list, dict)) else f"[{type(val).__name__} len={len(val)}]"
                print(f"    {k}: {preview}")
        passed += 1

    except httpx.ConnectError:
        print(f"  FAIL: Cannot connect to {BASE_URL}. Is the server running?")
        failed += 1
    except Exception as e:
        print(f"  FAIL: {type(e).__name__}: {str(e)}")
        failed += 1


if __name__ == "__main__":
    print("=" * 50)
    print("Local English AI — Endpoint Tests")
    print("=" * 50)

    # 1. Health
    test("GET /health", "GET", "/health", expect_keys=["status", "model", "ollama"])

    # 2. CEFR levels
    test("GET /cefr-levels", "GET", "/cefr-levels")

    # 3. Chat
    test("POST /chat", "POST", "/chat",
         body={"messages": [{"role": "user", "content": "What is a noun? Give one example."}]},
         expect_keys=["reply", "model", "session_id"])

    # 4. Explain word
    test("POST /explain-word", "POST", "/explain-word",
         body={"word": "photosynthesis", "context": "Plants use photosynthesis to make food.", "level": "B1"},
         expect_keys=["word", "definition", "part_of_speech"])

    # 5. Extract vocabulary
    test("POST /extract-vocabulary", "POST", "/extract-vocabulary",
         body={"text": "The atmosphere contains nitrogen, oxygen, and trace amounts of carbon dioxide. These gases are essential for life on Earth.", "level": "B1", "max_words": 4},
         expect_keys=["level", "vocabulary"])

    # 6. Generate reading
    test("POST /generate-reading", "POST", "/generate-reading",
         body={"level": "A2", "topic": "Animals", "word_count": 100},
         expect_keys=["title", "level", "text", "vocabulary", "questions"])

    # 7. Generate quiz
    test("POST /generate-quiz", "POST", "/generate-quiz",
         body={"text": "The sun is a star at the center of our solar system. It provides light and heat to Earth. Without the sun, life on Earth would not exist.", "level": "A2", "num_questions": 3, "quiz_type": "multiple_choice"},
         expect_keys=["level", "quiz_type", "questions"])

    # 8. Analyze reading
    test("POST /analyze-reading", "POST", "/analyze-reading",
         body={"text": "The sun is a star at the center of our solar system. It provides light and heat to Earth.", "level": "A2"},
         expect_keys=["target_level", "analysis"])

    # 9. Preferences
    test("POST /preferences", "POST", "/preferences",
         body={"key": "test_cefr_level", "value": "B1"},
         expect_keys=["key", "value", "saved"])

    test("GET /preferences", "GET", "/preferences",
         expect_keys=["preferences"])

    # 10. Memory
    test("GET /memory", "GET", "/memory",
         expect_keys=["memories"])

    # 11. Conversations
    test("GET /conversations", "GET", "/conversations",
         expect_keys=["sessions"])

    # 12. Readings list
    test("GET /readings", "GET", "/readings",
         expect_keys=["readings"])

    print("\n" + "=" * 50)
    print(f"Results: {passed} passed, {failed} failed out of {passed+failed} tests")
    print("=" * 50)
    sys.exit(0 if failed == 0 else 1)