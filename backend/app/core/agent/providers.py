"""
LLM Provider Factory — Phase 4.

Provides a provider-independent abstraction returning LangChain `BaseChatModel`
instances. All credentials are read strictly from server-side Settings; API keys
are never returned to callers, included in responses, or written to logs.

Supported providers:
  - groq        (primary production provider)
  - watsonx     (secondary fallback, activated only when configured)
  - openrouter  (optional adapter)
  - ollama      (development-only local runtime)
"""

from __future__ import annotations

import re
import time
from typing import Any, Optional

import httpx
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_groq import ChatGroq
from langchain_ibm import ChatWatsonx
from langchain_ollama import ChatOllama
from langchain_openai import ChatOpenAI

from app.config import Settings, settings

SUPPORTED_PROVIDERS: tuple[str, ...] = ("groq", "watsonx", "openrouter", "ollama")
EXCLUDED_PROVIDERS: tuple[str, ...] = ("gemini", "google", "openai")

DEFAULT_MODELS: dict[str, str] = {
    "groq": "qwen/qwen3.8-27b",
    "watsonx": "ibm/granite-4-h-small",
    "openrouter": "qwen/qwen-2.5-72b-instruct",
    "ollama": "qwen2.5:7b",
}

_SECRET_PATTERNS = (
    re.compile(r"gsk_[A-Za-z0-9_-]{8,}"),
    re.compile(r"sk-(?:or-)?[A-Za-z0-9_-]{8,}"),
    re.compile(r"AIza[A-Za-z0-9_-]{12,}"),
    re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._-]{8,}"),
    re.compile(r"(?i)((?:api[_-]?key|apikey|token|secret)\s*[:=]\s*['\"]?)[A-Za-z0-9._-]{6,}"),
)


class ProviderConfigurationError(Exception):
    """Raised when the requested LLM provider is misconfigured or unsupported."""


class ProviderUnavailableError(Exception):
    """Raised when an LLM provider cannot be reached or fails at runtime."""


def redact_secrets(text: str, app_settings: Optional[Settings] = None) -> str:
    """Scrub API keys and secret patterns from strings before logging or returning errors."""
    if not text:
        return ""
    sanitized = text
    cfg = app_settings or settings
    for secret in (
        cfg.groq_api_key,
        cfg.watsonx_api_key,
        cfg.openrouter_api_key,
        cfg.openai_api_key,
        cfg.gemini_api_key,
    ):
        if secret and len(secret) >= 4:
            sanitized = sanitized.replace(secret, "[REDACTED]")
    for pattern in _SECRET_PATTERNS:
        if pattern.groups >= 1:
            sanitized = pattern.sub(r"\1[REDACTED]", sanitized)
        else:
            sanitized = pattern.sub("[REDACTED]", sanitized)
    return sanitized


class ProviderFactory:
    """Factory that instantiates `BaseChatModel` from server-side configuration."""

    @staticmethod
    def default_model_for(provider: str) -> str:
        return DEFAULT_MODELS.get(provider.lower().strip(), "qwen/qwen3.8-27b")

    @staticmethod
    def is_provider_configured(provider: str, app_settings: Optional[Settings] = None) -> bool:
        cfg = app_settings or settings
        p = provider.lower().strip()
        if p == "groq":
            return bool(cfg.groq_api_key.strip())
        if p == "watsonx":
            return bool(cfg.watsonx_api_key.strip() and cfg.watsonx_project_id.strip())
        if p == "openrouter":
            return bool(cfg.openrouter_api_key.strip())
        if p == "ollama":
            return bool(cfg.ollama_base_url.strip())
        return False

    @staticmethod
    def configured_providers(app_settings: Optional[Settings] = None) -> list[str]:
        cfg = app_settings or settings
        return [p for p in SUPPORTED_PROVIDERS if ProviderFactory.is_provider_configured(p, cfg)]

    @staticmethod
    def create_chat_model(
        provider: Optional[str] = None,
        model: Optional[str] = None,
        app_settings: Optional[Settings] = None,
    ) -> BaseChatModel:
        cfg = app_settings or settings
        active_provider = (provider or cfg.llm_provider).lower().strip()
        active_model = (model or cfg.llm_model).strip() or ProviderFactory.default_model_for(active_provider)

        if active_provider == "groq":
            if not cfg.groq_api_key.strip():
                raise ProviderConfigurationError(
                    "Groq provider selected, but GROQ_API_KEY is not configured."
                )
            return ChatGroq(
                model=active_model,
                api_key=cfg.groq_api_key.strip(),
                temperature=0.0,
                max_retries=0,
                request_timeout=cfg.llm_request_timeout_seconds,
            )

        if active_provider == "watsonx":
            if not cfg.watsonx_api_key.strip() or not cfg.watsonx_project_id.strip():
                raise ProviderConfigurationError(
                    "watsonx provider selected, but WATSONX_API_KEY or WATSONX_PROJECT_ID is missing."
                )
            return ChatWatsonx(
                model_id=active_model,
                url=cfg.watsonx_url.strip(),
                api_key=cfg.watsonx_api_key.strip(),
                project_id=cfg.watsonx_project_id.strip(),
                params={"temperature": 0.0},
            )

        if active_provider == "openrouter":
            if not cfg.openrouter_api_key.strip():
                raise ProviderConfigurationError(
                    "OpenRouter provider selected, but OPENROUTER_API_KEY is not configured."
                )
            return ChatOpenAI(
                model=active_model,
                base_url="https://openrouter.ai/api/v1",
                api_key=cfg.openrouter_api_key.strip(),
                temperature=0.0,
                max_retries=0,
                request_timeout=cfg.llm_request_timeout_seconds,
            )

        if active_provider == "ollama":
            return ChatOllama(
                model=active_model,
                base_url=cfg.ollama_base_url.strip(),
                temperature=0.0,
                client_kwargs={"timeout": cfg.llm_request_timeout_seconds},
            )

        if active_provider in EXCLUDED_PROVIDERS:
            raise ProviderConfigurationError(
                f"Provider '{active_provider}' is not enabled in QubitLab Phase 4."
            )

        raise ProviderConfigurationError(f"Unknown LLM provider: '{active_provider}'")

    @staticmethod
    def check_connectivity(
        provider: Optional[str] = None,
        model: Optional[str] = None,
        app_settings: Optional[Settings] = None,
    ) -> dict[str, Any]:
        """
        Test connectivity to the configured LLM provider without exposing secrets.
        Returns {provider, model, reachable, latency_ms, message}.
        """
        cfg = app_settings or settings
        active_provider = (provider or cfg.llm_provider).lower().strip()
        active_model = (model or cfg.llm_model).strip() or ProviderFactory.default_model_for(active_provider)

        if active_provider not in SUPPORTED_PROVIDERS:
            return {
                "provider": active_provider,
                "model": active_model,
                "reachable": False,
                "latency_ms": 0,
                "message": f"Unsupported provider '{active_provider}'.",
            }

        if not ProviderFactory.is_provider_configured(active_provider, cfg):
            return {
                "provider": active_provider,
                "model": active_model,
                "reachable": False,
                "latency_ms": 0,
                "message": f"Provider '{active_provider}' is not configured on the server.",
            }

        start = time.perf_counter()
        try:
            if active_provider == "ollama":
                url = f"{cfg.ollama_base_url.rstrip('/')}/api/tags"
                resp = httpx.get(url, timeout=5.0)
                resp.raise_for_status()
                latency_ms = int((time.perf_counter() - start) * 1000)
                data = resp.json()
                models = [m.get("name", "") for m in data.get("models", [])]
                model_found = any(
                    m == active_model or m.split(":")[0] == active_model.split(":")[0]
                    for m in models
                )
                msg = (
                    f"Ollama is reachable and model '{active_model}' is available."
                    if model_found
                    else f"Ollama is reachable, but model '{active_model}' was not found locally."
                )
                return {
                    "provider": active_provider,
                    "model": active_model,
                    "reachable": True,
                    "latency_ms": latency_ms,
                    "message": msg,
                }

            if active_provider == "groq":
                resp = httpx.get(
                    "https://api.groq.com/openai/v1/models",
                    headers={"Authorization": f"Bearer {cfg.groq_api_key.strip()}"},
                    timeout=8.0,
                )
                resp.raise_for_status()
                latency_ms = int((time.perf_counter() - start) * 1000)
                return {
                    "provider": active_provider,
                    "model": active_model,
                    "reachable": True,
                    "latency_ms": latency_ms,
                    "message": f"Groq API is reachable ({active_model}).",
                }

            if active_provider == "openrouter":
                resp = httpx.get(
                    "https://openrouter.ai/api/v1/models",
                    headers={"Authorization": f"Bearer {cfg.openrouter_api_key.strip()}"},
                    timeout=8.0,
                )
                resp.raise_for_status()
                latency_ms = int((time.perf_counter() - start) * 1000)
                return {
                    "provider": active_provider,
                    "model": active_model,
                    "reachable": True,
                    "latency_ms": latency_ms,
                    "message": f"OpenRouter API is reachable ({active_model}).",
                }

            # watsonx fallback check via model instantiation + lightweight ping
            chat_model = ProviderFactory.create_chat_model(active_provider, active_model, cfg)
            chat_model.invoke("ping")
            latency_ms = int((time.perf_counter() - start) * 1000)
            return {
                "provider": active_provider,
                "model": active_model,
                "reachable": True,
                "latency_ms": latency_ms,
                "message": f"Provider '{active_provider}' is reachable.",
            }
        except Exception as exc:
            latency_ms = int((time.perf_counter() - start) * 1000)
            safe_msg = redact_secrets(str(exc), cfg)
            return {
                "provider": active_provider,
                "model": active_model,
                "reachable": False,
                "latency_ms": latency_ms,
                "message": f"Cannot reach '{active_provider}': {safe_msg}",
            }
