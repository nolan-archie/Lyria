"""Provider-neutral, multimodal LLM client.

The application deliberately owns no model SDKs.  This keeps provider choice a
configuration concern and makes local models first-class citizens.  OpenRouter
also exposes a large catalog through its OpenAI-compatible endpoint.
"""
from __future__ import annotations

import base64
import json
import os
from dataclasses import dataclass, field
from typing import Any, Iterable

import requests


class AIProviderError(RuntimeError):
    """A provider request could not be completed."""


@dataclass(frozen=True)
class AIMessage:
    role: str
    content: str
    image_urls: tuple[str, ...] = ()


@dataclass(frozen=True)
class ModelResponse:
    text: str
    model: str
    provider: str
    usage: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ProviderSettings:
    provider: str = "openrouter"
    model: str = "openai/gpt-4o-mini"
    api_key: str | None = None
    base_url: str | None = None
    timeout_seconds: float = 30.0

    @classmethod
    def from_env(cls) -> "ProviderSettings":
        provider = os.getenv("LYRIA_AI_PROVIDER", "openrouter").lower()
        defaults = {
            "openrouter": ("openai/gpt-4o-mini", "https://openrouter.ai/api/v1"),
            "openai": ("gpt-4o-mini", "https://api.openai.com/v1"),
            "ollama": ("llama3.2", "http://localhost:11434/v1"),
        }
        model, url = defaults.get(provider, ("", ""))
        return cls(
            provider=provider,
            model=os.getenv("LYRIA_AI_MODEL", model),
            api_key=os.getenv("LYRIA_AI_API_KEY") or os.getenv(f"{provider.upper()}_API_KEY"),
            base_url=os.getenv("LYRIA_AI_BASE_URL", url) or None,
            timeout_seconds=float(os.getenv("LYRIA_AI_TIMEOUT_SECONDS", "30")),
        )


class AIClient:
    """A small adapter for OpenAI-compatible, Anthropic, and Gemini APIs.

    Supported names: ``openrouter``, ``openai``, ``ollama``, ``compatible``,
    ``anthropic``, and ``google``.  Any OpenAI-compatible gateway can be used
    via ``compatible`` and ``LYRIA_AI_BASE_URL``.
    """

    def __init__(self, settings: ProviderSettings | None = None, session: requests.Session | None = None):
        self.settings = settings or ProviderSettings.from_env()
        self.session = session or requests.Session()

    def complete(self, messages: Iterable[AIMessage], *, json_mode: bool = False) -> ModelResponse:
        messages = list(messages)
        provider = self.settings.provider
        if provider in {"openrouter", "openai", "ollama", "compatible", "groq", "mistral", "together", "deepseek", "xai", "perplexity"}:
            return self._openai_compatible(messages, json_mode=json_mode)
        if provider == "anthropic":
            return self._anthropic(messages, json_mode=json_mode)
        if provider in {"google", "gemini"}:
            return self._gemini(messages, json_mode=json_mode)
        raise AIProviderError(f"Unsupported provider '{provider}'. Use compatible for any OpenAI-style API.")

    def _post(self, url: str, *, headers: dict[str, str], payload: dict[str, Any]) -> dict[str, Any]:
        try:
            response = self.session.post(url, headers=headers, json=payload, timeout=self.settings.timeout_seconds)
            response.raise_for_status()
            return response.json()
        except (requests.RequestException, ValueError) as exc:
            raise AIProviderError(f"{self.settings.provider} request failed: {exc}") from exc

    def _openai_compatible(self, messages: list[AIMessage], *, json_mode: bool) -> ModelResponse:
        base = (self.settings.base_url or "").rstrip("/")
        if not base:
            raise AIProviderError("LYRIA_AI_BASE_URL is required for this provider.")
        payload: dict[str, Any] = {"model": self.settings.model, "messages": []}
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        for message in messages:
            content: str | list[dict[str, Any]] = message.content
            if message.image_urls:
                content = [{"type": "text", "text": message.content}] + [
                    {"type": "image_url", "image_url": {"url": url}} for url in message.image_urls
                ]
            payload["messages"].append({"role": message.role, "content": content})
        headers = {"Content-Type": "application/json"}
        if self.settings.api_key:
            headers["Authorization"] = f"Bearer {self.settings.api_key}"
        data = self._post(f"{base}/chat/completions", headers=headers, payload=payload)
        try:
            return ModelResponse(data["choices"][0]["message"]["content"], self.settings.model, self.settings.provider, data.get("usage", {}))
        except (KeyError, IndexError, TypeError) as exc:
            raise AIProviderError("Provider returned an invalid chat completion payload.") from exc

    def _anthropic(self, messages: list[AIMessage], *, json_mode: bool) -> ModelResponse:
        if not self.settings.api_key:
            raise AIProviderError("Anthropic API key is not configured.")
        content = []
        for message in messages:
            blocks: list[dict[str, Any]] = [{"type": "text", "text": message.content}]
            blocks.extend({"type": "image", "source": {"type": "url", "url": url}} for url in message.image_urls)
            content.append({"role": "assistant" if message.role == "assistant" else "user", "content": blocks})
        data = self._post(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": self.settings.api_key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
            payload={"model": self.settings.model, "max_tokens": 800, "messages": content},
        )
        return ModelResponse(data["content"][0]["text"], self.settings.model, "anthropic", data.get("usage", {}))

    def _gemini(self, messages: list[AIMessage], *, json_mode: bool) -> ModelResponse:
        if not self.settings.api_key:
            raise AIProviderError("Google API key is not configured.")
        parts = [{"text": f"{message.role}: {message.content}"} for message in messages]
        payload: dict[str, Any] = {"contents": [{"parts": parts}]}
        if json_mode:
            payload["generationConfig"] = {"responseMimeType": "application/json"}
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.settings.model}:generateContent?key={self.settings.api_key}"
        data = self._post(url, headers={"content-type": "application/json"}, payload=payload)
        return ModelResponse(data["candidates"][0]["content"]["parts"][0]["text"], self.settings.model, "google", data.get("usageMetadata", {}))


def image_to_data_url(image: bytes, mime_type: str = "image/png") -> str:
    """Encode a chart screenshot for vision-capable providers."""
    return f"data:{mime_type};base64,{base64.b64encode(image).decode('ascii')}"


def parse_json_object(text: str) -> dict[str, Any]:
    """Parse a model JSON response, tolerating fenced JSON."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[1].rsplit("```", 1)[0].strip()
    value = json.loads(cleaned)
    if not isinstance(value, dict):
        raise ValueError("Expected a JSON object.")
    return value
