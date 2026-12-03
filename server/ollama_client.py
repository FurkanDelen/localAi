# server/ollama_client.py
# Low-level client for communicating with the local Ollama server.
# All requests go to 127.0.0.1:11434 — nothing leaves the machine.

import json
import logging
import httpx
from typing import Optional

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config.settings import OLLAMA_BASE_URL, OLLAMA_MODEL, OLLAMA_TIMEOUT, VERBOSE_LOGGING

logger = logging.getLogger(__name__)


class OllamaClient:
    """
    Thin wrapper around Ollama's local HTTP API.
    All inference happens locally — no external API calls.
    """

    def __init__(
        self,
        base_url: str = OLLAMA_BASE_URL,
        model: str = OLLAMA_MODEL,
        timeout: int = OLLAMA_TIMEOUT,
    ):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    def _log_prompt(self, prompt: str) -> None:
        if VERBOSE_LOGGING:
            logger.debug("Prompt sent to Ollama:\n%s", prompt)
        else:
            logger.debug(
                "Prompt sent to Ollama (length=%d chars). "
                "Enable AI_VERBOSE_LOGGING to see content.", len(prompt)
            )

    def health(self) -> dict:
        """Check whether the Ollama server is reachable."""
        try:
            with httpx.Client(timeout=5) as client:
                response = client.get(f"{self.base_url}/api/tags")
                response.raise_for_status()
                data = response.json()
                models = [m["name"] for m in data.get("models", [])]
                return {
                    "ollama_reachable": True,
                    "available_models": models,
                    "active_model": self.model,
                    "model_available": self.model in models,
                }
        except Exception as e:
            logger.warning("Ollama health check failed: %s", str(e))
            return {
                "ollama_reachable": False,
                "available_models": [],
                "active_model": self.model,
                "model_available": False,
                "error": str(e),
            }

    def generate(
        self,
        prompt: str,
        system: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 400,
    ) -> str:
        """
        Send a prompt to the local Ollama model and return the response text.
        Uses the /api/generate endpoint (single-turn completion).
        """
        self._log_prompt(prompt)

        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "keep_alive": "30m",
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
                "num_ctx": 2048,
            },
        }
        if system:
            payload["system"] = system

        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.post(f"{self.base_url}/api/generate", json=payload)
                response.raise_for_status()
                data = response.json()
                result = data.get("response", "").strip()
                logger.debug("Ollama response received (length=%d chars).", len(result))
                return result
        except httpx.TimeoutException:
            logger.error("Ollama request timed out after %d seconds.", self.timeout)
            raise RuntimeError(
                f"The local model took too long to respond (timeout: {self.timeout}s). "
                "Try increasing OLLAMA_TIMEOUT or using a smaller model."
            )
        except httpx.ConnectError:
            logger.error("Cannot connect to Ollama at %s.", self.base_url)
            raise RuntimeError(
                f"Cannot reach the local Ollama server at {self.base_url}. "
                "Make sure Ollama is running: run 'ollama serve' in a terminal."
            )
        except Exception as e:
            logger.error("Ollama generate error: %s", str(e))
            raise RuntimeError(f"Local model error: {str(e)}")

    def chat(
        self,
        messages: list[dict],
        temperature: float = 0.7,
        max_tokens: int = 400,
    ) -> str:
        """
        Send a multi-turn conversation to the local Ollama model.
        messages format: [{"role": "user"|"assistant"|"system", "content": "..."}]
        """
        if VERBOSE_LOGGING:
            logger.debug("Chat messages: %s", json.dumps(messages, indent=2))
        else:
            logger.debug("Chat request sent to Ollama (%d messages).", len(messages))

        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "keep_alive": "30m",
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
                "num_ctx": 2048,
            },
        }

        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.post(f"{self.base_url}/api/chat", json=payload)
                response.raise_for_status()
                data = response.json()
                result = data.get("message", {}).get("content", "").strip()
                logger.debug("Ollama chat response (length=%d chars).", len(result))
                return result
        except httpx.TimeoutException:
            logger.error("Ollama chat timed out after %d seconds.", self.timeout)
            raise RuntimeError(
                f"The local model took too long to respond (timeout: {self.timeout}s)."
            )
        except httpx.ConnectError:
            logger.error("Cannot connect to Ollama at %s.", self.base_url)
            raise RuntimeError(
                f"Cannot reach the local Ollama server at {self.base_url}. "
                "Make sure Ollama is running."
            )
        except Exception as e:
            logger.error("Ollama chat error: %s", str(e))
            raise RuntimeError(f"Local model error: {str(e)}")

    def chat_stream(
        self,
        messages: list[dict],
        temperature: float = 0.7,
        max_tokens: int = 400,
    ):
        """
        Stream a multi-turn conversation using /api/generate (more stable).
        Converts messages list to a single prompt string.
        Yields text chunks as they arrive.
        """
        # Build prompt from messages
        system_content = None
        prompt_parts = []
        for m in messages:
            role = m.get("role", "")
            content = m.get("content", "")
            if role == "system":
                system_content = content
            elif role == "user":
                prompt_parts.append(f"User: {content}")
            elif role == "assistant":
                prompt_parts.append(f"Assistant: {content}")
        prompt_parts.append("Assistant:")
        prompt = "\n".join(prompt_parts)

        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": True,
            "keep_alive": "30m",
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
                "num_ctx": 2048,
            },
        }
        if system_content:
            payload["system"] = system_content
        try:
            with httpx.Client(timeout=self.timeout) as client:
                with client.stream("POST", f"{self.base_url}/api/generate", json=payload) as r:
                    r.raise_for_status()
                    for line in r.iter_lines():
                        if not line:
                            continue
                        try:
                            chunk = json.loads(line)
                            token = chunk.get("response", "")
                            if token:
                                yield token
                            if chunk.get("done"):
                                break
                        except json.JSONDecodeError:
                            continue
        except httpx.ConnectError:
            raise RuntimeError(f"Cannot reach Ollama at {self.base_url}.")
        except Exception as e:
            raise RuntimeError(f"Streaming error: {str(e)}")

    def generate_stream(
        self,
        prompt: str,
        system: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 400,
    ):
        """
        Stream a single-turn generation from Ollama.
        Yields text chunks as they arrive.
        """
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": True,
            "keep_alive": "30m",
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
                "num_ctx": 2048,
            },
        }
        if system:
            payload["system"] = system
        try:
            with httpx.Client(timeout=self.timeout) as client:
                with client.stream("POST", f"{self.base_url}/api/generate", json=payload) as r:
                    r.raise_for_status()
                    for line in r.iter_lines():
                        if not line:
                            continue
                        try:
                            chunk = json.loads(line)
                            token = chunk.get("response", "")
                            if token:
                                yield token
                            if chunk.get("done"):
                                break
                        except json.JSONDecodeError:
                            continue
        except httpx.ConnectError:
            raise RuntimeError(f"Cannot reach Ollama at {self.base_url}.")
        except Exception as e:
            raise RuntimeError(f"Streaming error: {str(e)}")
            raise RuntimeError(f"Local model error: {str(e)}")