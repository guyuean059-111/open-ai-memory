"""Model-agnostic LLM client built on the Python standard library.

oaim deliberately avoids heavy SDK dependencies. Three providers are
supported through one small interface:

* OpenAI-compatible chat endpoints (OpenAI, DeepSeek, Moonshot, vLLM,
  LM Studio, ...) - anything speaking ``POST /chat/completions``
* Anthropic Messages API
* Ollama local server

Configuration is read from environment variables so the same binary works
in CI, on a laptop and on a headless box:

    OAIM_LLM_PROVIDER   auto | openai | anthropic | ollama  (default: auto)
    OPENAI_API_KEY      required for the openai provider
    OPENAI_BASE_URL     default https://api.openai.com/v1
    OPENAI_MODEL        default gpt-4o-mini
    ANTHROPIC_API_KEY   required for the anthropic provider
    ANTHROPIC_MODEL     default claude-3-5-haiku-latest
    OLLAMA_BASE_URL     default http://localhost:11434
    OLLAMA_MODEL        default llama3.1
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

DEFAULT_TIMEOUT = 120


class LLMError(RuntimeError):
    """Raised when a provider call fails."""


class LLMClient:
    """Base interface: one method, ``chat``."""

    name = "base"

    def chat(self, messages: list[dict[str, str]], *, max_tokens: int = 1024) -> str:
        raise NotImplementedError

    def complete(
        self,
        system: str,
        user: str,
        *,
        max_tokens: int = 1024,
    ) -> str:
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ]
        return self.chat(messages, max_tokens=max_tokens)


def _post_json(url: str, payload: dict, headers: dict[str, str]) -> dict:
    body = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        url, data=body, headers={"Content-Type": "application/json", **headers}, method="POST"
    )
    try:
        with urllib.request.urlopen(request, timeout=DEFAULT_TIMEOUT) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = ""
        try:
            detail = exc.read().decode("utf-8")[:400]
        except Exception:  # noqa: BLE001 - best effort
            pass
        raise LLMError(f"HTTP {exc.code}: {detail or exc.reason}") from exc
    except urllib.error.URLError as exc:
        raise LLMError(f"connection failed: {exc.reason}") from exc


class OpenAICompatClient(LLMClient):
    """Client for any OpenAI-compatible ``/chat/completions`` endpoint."""

    name = "openai"

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
    ) -> None:
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY", "")
        self.base_url = (base_url or os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1")).rstrip("/")
        self.model = model or os.environ.get("OPENAI_MODEL", "gpt-4o-mini")

    def chat(self, messages: list[dict[str, str]], *, max_tokens: int = 1024) -> str:
        if not self.api_key:
            raise LLMError(
                "OPENAI_API_KEY is not set; export it or use the ollama provider"
            )
        payload = {"model": self.model, "messages": messages, "max_tokens": max_tokens}
        data = _post_json(
            f"{self.base_url}/chat/completions",
            payload,
            {"Authorization": f"Bearer {self.api_key}"},
        )
        try:
            return data["choices"][0]["message"]["content"].strip()
        except (KeyError, IndexError, AttributeError) as exc:
            raise LLMError(f"unexpected response shape: {str(data)[:300]}") from exc


class AnthropicClient(LLMClient):
    """Client for the Anthropic Messages API."""

    name = "anthropic"

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
    ) -> None:
        self.api_key = api_key or os.environ.get("ANTHROPIC_API_KEY", "")
        self.model = model or os.environ.get("ANTHROPIC_MODEL", "claude-3-5-haiku-latest")

    def chat(self, messages: list[dict[str, str]], *, max_tokens: int = 1024) -> str:
        if not self.api_key:
            raise LLMError(
                "ANTHROPIC_API_KEY is not set; export it or use the ollama provider"
            )
        system = "\n".join(
            m["content"] for m in messages if m.get("role") == "system"
        )
        user_messages = [
            {"role": m["role"], "content": m["content"]}
            for m in messages
            if m.get("role") != "system"
        ]
        payload: dict = {"model": self.model, "messages": user_messages, "max_tokens": max_tokens}
        if system:
            payload["system"] = system
        data = _post_json(
            "https://api.anthropic.com/v1/messages",
            payload,
            {"x-api-key": self.api_key, "anthropic-version": "2023-06-01"},
        )
        try:
            return "".join(
                block.get("text", "") for block in data["content"] if block.get("type") == "text"
            ).strip()
        except (KeyError, TypeError) as exc:
            raise LLMError(f"unexpected response shape: {str(data)[:300]}") from exc


class OllamaClient(LLMClient):
    """Client for a local Ollama server (privacy-first default when offline)."""

    name = "ollama"

    def __init__(
        self,
        base_url: str | None = None,
        model: str | None = None,
    ) -> None:
        self.base_url = (base_url or os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")).rstrip("/")
        self.model = model or os.environ.get("OLLAMA_MODEL", "llama3.1")

    def chat(self, messages: list[dict[str, str]], *, max_tokens: int = 1024) -> str:
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {"num_predict": max_tokens},
        }
        data = _post_json(f"{self.base_url}/api/chat", payload, {})
        try:
            return data["message"]["content"].strip()
        except (KeyError, TypeError) as exc:
            raise LLMError(f"unexpected response shape: {str(data)[:300]}") from exc


def detect_provider() -> str:
    """Pick a usable provider from the environment."""
    explicit = os.environ.get("OAIM_LLM_PROVIDER", "auto").lower()
    if explicit != "auto":
        return explicit
    if os.environ.get("OPENAI_API_KEY"):
        return "openai"
    if os.environ.get("ANTHROPIC_API_KEY"):
        return "anthropic"
    return "ollama"


def get_client() -> LLMClient:
    """Factory: build the right client for the current environment."""
    provider = detect_provider()
    if provider == "openai":
        return OpenAICompatClient()
    if provider == "anthropic":
        return AnthropicClient()
    if provider == "ollama":
        return OllamaClient()
    raise LLMError(f"unknown provider {provider!r}")
