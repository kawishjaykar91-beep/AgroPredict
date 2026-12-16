"""Multi-provider backend-only AI client abstraction.

Supports:
  - none (disabled / unconfigured; application runs deterministically without AI)
  - gemini (Google Gemini REST API via x-goog-api-key header — never logged in URL)
  - openai (OpenAI Chat Completions API)
  - openai_compatible (any OpenAI-compatible server: Groq, OpenRouter, Together, vLLM, LM Studio)
  - anthropic (Anthropic Messages API)
  - ollama (local Ollama server via /api/chat — zero paid external APIs)

Security guarantees:
  - API keys remain strictly on the backend and are never serialized to frontend responses
    or error strings or URL query strings.
  - Strict timeouts and per-user rate limiting prevent runaway usage.
"""

from __future__ import annotations

import asyncio
import logging
import threading
import time
from dataclasses import dataclass
from typing import Any

import httpx

from greenhouse.config import Settings

log = logging.getLogger(__name__)

SUPPORTED_AI_PROVIDERS = ("none", "gemini", "openai", "openai_compatible", "anthropic", "ollama")

GEMINI_APPROVED_MODELS: tuple[str, ...] = (
    "gemini-3.8-flash",
    "gemini-3.5-flash-lite",
)

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"

GEMINI_MODEL_CATALOG: dict[str, dict[str, str]] = {
    "gemini-3.8-flash": {
        "id": "gemini-3.8-flash",
        "display_name": "Gemini 3.8 Flash",
        "badge": "Advanced",
        "intended_for": (
            "Detailed reasoning and complex agricultural analysis: multi-sensor reasoning, "
            "historical trend comparisons, comparing multiple crop diseases, and water-balance planning."
        ),
    },
    "gemini-3.5-flash-lite": {
        "id": "gemini-3.5-flash-lite",
        "display_name": "Gemini 3.5 Flash-Lite",
        "badge": "Fast & Efficient",
        "intended_for": (
            "Everyday questions and simpler tasks: explaining individual sensor readings, "
            "basic weather summaries, individual disease checks, and routine chatbot conversations."
        ),
    },
}

DEFAULT_MODELS: dict[str, str] = {
    "gemini": DEFAULT_GEMINI_MODEL,
    "openai": "gpt-4o-mini",
    "openai_compatible": "gpt-4o-mini",
    "anthropic": "claude-3-5-haiku-latest",
    "ollama": "llama3.1",
}


class AiProviderUnavailableError(RuntimeError):
    """Raised when no AI provider is configured or the upstream service is unreachable/failing."""


class AiQuotaExceededError(AiProviderUnavailableError):
    """Raised when the selected model hits an upstream HTTP 429 API quota/usage limit."""


class AiInvalidModelError(ValueError):
    """Raised when a caller requests an unapproved or disallowed model identifier."""


class AiRateLimitExceededError(RuntimeError):
    """Raised when a user exceeds the configured per-minute AI request quota."""


@dataclass(frozen=True)
class AiProviderStatus:
    """Safe, credential-free AI provider status."""

    provider: str
    model: str
    available: bool
    reason: str | None = None


@dataclass(frozen=True)
class AiCompletionResult:
    """Result returned from a successful provider invocation."""

    text: str
    provider: str
    model: str


class AiUsageLimiter:
    """Thread-safe per-user per-minute token bucket for AI usage control."""

    def __init__(self, requests_per_minute: int = 20) -> None:
        self.capacity = float(max(1, requests_per_minute))
        self.refill_per_second = self.capacity / 60.0
        self._buckets: dict[str, tuple[float, float]] = {}
        self._lock = threading.Lock()

    def check(self, key: str) -> bool:
        now = time.monotonic()
        with self._lock:
            tokens, last = self._buckets.get(key, (self.capacity, now))
            tokens = min(self.capacity, tokens + (now - last) * self.refill_per_second)
            if tokens >= 1.0:
                tokens -= 1.0
                self._buckets[key] = (tokens, now)
                return True
            self._buckets[key] = (tokens, now)
            return False


def resolve_provider_status(settings: Settings) -> AiProviderStatus:
    """Inspect Settings and return safe configuration readiness without exposing credentials."""
    provider = (settings.ai_provider or "none").strip().lower()
    if provider not in SUPPORTED_AI_PROVIDERS:
        return AiProviderStatus(
            provider=provider,
            model="",
            available=False,
            reason=f"Unsupported AI_PROVIDER '{provider}'. Supported: {', '.join(SUPPORTED_AI_PROVIDERS)}.",
        )

    if provider == "none":
        return AiProviderStatus(
            provider="none",
            model="",
            available=False,
            reason=(
                "No external or local AI provider is configured (AI_PROVIDER=none). "
                "Configure AI_PROVIDER (e.g., ollama, gemini, openai, openai_compatible, or anthropic) "
                "on the backend to enable generative AI insights and chat."
            ),
        )

    model = (settings.ai_model or DEFAULT_MODELS.get(provider, "")).strip()
    has_key = bool((settings.ai_api_key or "").strip())
    base_url = (settings.ai_base_url or "").strip()

    if provider in ("gemini", "openai", "anthropic") and not has_key:
        return AiProviderStatus(
            provider=provider,
            model=model,
            available=False,
            reason=f"AI_PROVIDER is '{provider}' but AI_API_KEY is not configured on the backend.",
        )

    if provider == "gemini" and model not in GEMINI_APPROVED_MODELS:
        return AiProviderStatus(
            provider=provider,
            model=model,
            available=False,
            reason=(
                f"Configured Gemini model '{model}' is not in the approved allowlist: "
                f"{', '.join(GEMINI_APPROVED_MODELS)}."
            ),
        )

    if provider == "openai_compatible" and not base_url:
        return AiProviderStatus(
            provider=provider,
            model=model,
            available=False,
            reason="AI_PROVIDER is 'openai_compatible' but AI_BASE_URL is not configured.",
        )

    if provider == "ollama" and not model:
        model = DEFAULT_MODELS["ollama"]

    return AiProviderStatus(
        provider=provider,
        model=model,
        available=True,
        reason=None,
    )


async def generate_chat_completion(
    settings: Settings,
    messages: list[dict[str, str]],
    *,
    system_prompt: str,
    temperature: float = 0.2,
    max_tokens: int | None = None,
    model_override: str | None = None,
) -> AiCompletionResult:
    """Invoke the configured AI provider asynchronously with strict timeout & error sanitization.

    ``messages`` must be a list of ``{"role": "user"|"assistant", "content": "..."}``.
    NEVER performs automatic fallback or retries across different models.
    """
    if model_override is not None and (settings.ai_provider or "none").strip().lower() == "gemini":
        clean_override = model_override.strip()
        if clean_override not in GEMINI_APPROVED_MODELS:
            raise AiInvalidModelError(
                f"Model '{clean_override}' is not allowed. Approved Gemini models: {', '.join(GEMINI_APPROVED_MODELS)}."
            )

    status = resolve_provider_status(settings)
    if not status.available:
        raise AiProviderUnavailableError(status.reason or "AI service is unavailable.")

    provider = status.provider
    model = (model_override or status.model).strip()
    if provider == "gemini" and model not in GEMINI_APPROVED_MODELS:
        raise AiInvalidModelError(
            f"Model '{model}' is not allowed. Approved Gemini models: {', '.join(GEMINI_APPROVED_MODELS)}."
        )
    timeout = float(settings.ai_timeout_seconds or 60.0)
    if provider == "gemini" and timeout < 60.0:
        timeout = 60.0
    tok_limit = int(max_tokens or settings.ai_max_tokens or 1200)
    if provider == "gemini" and tok_limit < 2048:
        tok_limit = 2048
    api_key = (settings.ai_api_key or "").strip()
    base_url = (settings.ai_base_url or "").strip().rstrip("/")

    transient_codes = (502, 503, 504)
    max_attempts = 4 if provider == "gemini" else 1
    retry_delays = (0.75, 1.5, 2.5)

    for attempt in range(1, max_attempts + 1):
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                if provider == "gemini":
                    url = f"{base_url or 'https://generativelanguage.googleapis.com/v1beta'}/models/{model}:generateContent"
                    contents = [
                        {
                            "role": "model" if m["role"] == "assistant" else "user",
                            "parts": [{"text": m["content"]}],
                        }
                        for m in messages
                    ]
                    payload: dict[str, Any] = {
                        "systemInstruction": {"parts": [{"text": system_prompt}]},
                        "contents": contents,
                        "generationConfig": {
                            "temperature": temperature,
                            "maxOutputTokens": tok_limit,
                        },
                    }
                    resp = await client.post(
                        url,
                        headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
                        json=payload,
                    )
                    if resp.status_code in transient_codes and attempt < max_attempts:
                        delay = retry_delays[min(attempt - 1, len(retry_delays) - 1)]
                        log.warning(
                            "Transient HTTP %d from %s/%s (attempt %d/%d); retrying SAME selected model in %.1fs",
                            resp.status_code,
                            provider,
                            model,
                            attempt,
                            max_attempts,
                            delay,
                        )
                        await asyncio.sleep(delay)
                        continue
                    resp.raise_for_status()
                    data = resp.json()
                    candidates = data.get("candidates") or []
                    if not candidates:
                        raise AiProviderUnavailableError("AI provider returned no completion candidates.")
                    parts = (candidates[0].get("content") or {}).get("parts") or []
                    text = "".join(str(p.get("text", "")) for p in parts).strip()
                    if not text:
                        raise AiProviderUnavailableError("AI provider returned an empty response.")
                    return AiCompletionResult(text=text, provider=provider, model=model)

                if provider in ("openai", "openai_compatible"):
                    endpoint = (
                        f"{base_url}/chat/completions"
                        if base_url
                        else "https://api.openai.com/v1/chat/completions"
                    )
                    headers = {"Content-Type": "application/json"}
                    if api_key:
                        headers["Authorization"] = f"Bearer {api_key}"
                    oai_messages = [{"role": "system", "content": system_prompt}] + [
                        {"role": m["role"], "content": m["content"]} for m in messages
                    ]
                    resp = await client.post(
                        endpoint,
                        headers=headers,
                        json={
                            "model": model,
                            "messages": oai_messages,
                            "temperature": temperature,
                            "max_tokens": tok_limit,
                        },
                    )
                    resp.raise_for_status()
                    data = resp.json()
                    choices = data.get("choices") or []
                    if not choices:
                        raise AiProviderUnavailableError("AI provider returned no completion choices.")
                    text = str((choices[0].get("message") or {}).get("content") or "").strip()
                    if not text:
                        raise AiProviderUnavailableError("AI provider returned an empty message.")
                    return AiCompletionResult(text=text, provider=provider, model=model)

                if provider == "anthropic":
                    url = f"{base_url or 'https://api.anthropic.com/v1'}/messages"
                    resp = await client.post(
                        url,
                        headers={
                            "x-api-key": api_key,
                            "anthropic-version": "2023-06-01",
                            "Content-Type": "application/json",
                        },
                        json={
                            "model": model,
                            "system": system_prompt,
                            "messages": [{"role": m["role"], "content": m["content"]} for m in messages],
                            "temperature": temperature,
                            "max_tokens": tok_limit,
                        },
                    )
                    resp.raise_for_status()
                    data = resp.json()
                    blocks = data.get("content") or []
                    text = "".join(
                        str(b.get("text", "")) for b in blocks if isinstance(b, dict) and b.get("type") == "text"
                    ).strip()
                    if not text:
                        raise AiProviderUnavailableError("Anthropic provider returned an empty response.")
                    return AiCompletionResult(text=text, provider=provider, model=model)

                if provider == "ollama":
                    endpoint = f"{base_url or 'http://localhost:11434'}/api/chat"
                    ollama_messages = [{"role": "system", "content": system_prompt}] + [
                        {"role": m["role"], "content": m["content"]} for m in messages
                    ]
                    resp = await client.post(
                        endpoint,
                        headers={"Content-Type": "application/json"},
                        json={
                            "model": model,
                            "messages": ollama_messages,
                            "stream": False,
                            "options": {"temperature": temperature, "num_predict": tok_limit},
                        },
                    )
                    resp.raise_for_status()
                    data = resp.json()
                    text = str((data.get("message") or {}).get("content") or "").strip()
                    if not text:
                        raise AiProviderUnavailableError("Local Ollama provider returned an empty response.")
                    return AiCompletionResult(text=text, provider=provider, model=model)

        except AiProviderUnavailableError:
            raise
        except httpx.TimeoutException as exc:
            log.warning("AI provider timeout (%s/%s): %s", provider, model, type(exc).__name__)
            raise AiProviderUnavailableError(
                f"Selected model '{model}' ({provider}) timed out after {timeout:.0f}s. No automatic model switch was performed."
            ) from exc
        except httpx.HTTPStatusError as exc:
            code = exc.response.status_code
            log.warning("AI provider HTTP error (%s/%s): status=%d", provider, model, code)
            if code == 429:
                raise AiQuotaExceededError(
                    f"Selected model '{model}' is temporarily unavailable because its API usage/quota limit was reached (HTTP 429). "
                    "Please wait or manually switch to the other model."
                ) from exc
            if code in (401, 403):
                raise AiProviderUnavailableError(
                    f"AI provider ({provider}) authentication failed (HTTP {code}). Verify backend AI_API_KEY configuration."
                ) from exc
            if code in transient_codes:
                raise AiProviderUnavailableError(
                    f"Selected model '{model}' ({provider}) returned temporary HTTP {code} (service temporarily overloaded/unavailable). "
                    "Please retry in a few seconds or manually select the other model. No automatic model switch was performed."
                ) from exc
            raise AiProviderUnavailableError(
                f"Selected model '{model}' ({provider}) returned HTTP {code}."
            ) from exc
        except httpx.HTTPError as exc:
            if attempt < max_attempts and isinstance(exc, (httpx.ConnectError, httpx.RemoteProtocolError)):
                delay = retry_delays[min(attempt - 1, len(retry_delays) - 1)]
                log.warning("Transient connection error (%s/%s): %s; retrying same model", provider, model, type(exc).__name__)
                await asyncio.sleep(delay)
                continue
            log.warning("AI provider connection error (%s/%s): %s", provider, model, type(exc).__name__)
            raise AiProviderUnavailableError(
                f"Could not reach AI provider ({provider})."
            ) from exc
        except ValueError as exc:
            log.warning("AI provider invalid JSON (%s/%s)", provider, model)
            raise AiProviderUnavailableError(
                f"AI provider ({provider}) returned malformed JSON."
            ) from exc

    raise AiProviderUnavailableError(f"Unsupported AI provider: {provider}")
