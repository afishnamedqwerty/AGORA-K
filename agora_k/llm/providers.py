"""Frontier LLM API Provider Clients (Zero external dependencies; stdlib urllib).

Supports native wire protocols for:
- Anthropic Messages API (Claude family; extracts native `thinking` blocks)
- OpenAI Chat Completions API (GPT / o-series; extracts `reasoning_content`)
- Google Gemini GenerateContent API (Gemini family; extracts `thought: true` parts)
- xAI Grok API (OpenAI-compatible wire protocol)
- DeepSeek API (OpenAI-compatible wire protocol + `reasoning_content`)
- Mistral API (OpenAI-compatible wire protocol)
- OpenRouter API (OpenAI-compatible multi-provider gateway)
- Local / Custom OpenAI-compatible endpoints (vLLM, Ollama, LiteLLM, TGI)
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Tuple


class FrontierProvider(str, Enum):
    ANTHROPIC = "anthropic"
    OPENAI = "openai"
    GEMINI = "gemini"
    XAI = "xai"
    DEEPSEEK = "deepseek"
    MISTRAL = "mistral"
    OPENROUTER = "openrouter"
    OLLAMA = "ollama"
    OPENAI_COMPATIBLE = "openai_compatible"


@dataclass(frozen=True)
class ProviderPreset:
    provider: FrontierProvider
    wire_protocol: str  # "anthropic", "openai_chat", "gemini"
    default_base_url: str
    default_api_key_env: str
    default_model: str
    extra_headers: Tuple[Tuple[str, str], ...] = ()


PROVIDER_PRESETS: Dict[FrontierProvider, ProviderPreset] = {
    FrontierProvider.ANTHROPIC: ProviderPreset(
        provider=FrontierProvider.ANTHROPIC,
        wire_protocol="anthropic",
        default_base_url="https://api.anthropic.com/v1/messages",
        default_api_key_env="ANTHROPIC_API_KEY",
        default_model="claude-sonnet-4-6",
        extra_headers=(("anthropic-version", "2023-06-01"),),
    ),
    FrontierProvider.OPENAI: ProviderPreset(
        provider=FrontierProvider.OPENAI,
        wire_protocol="openai_chat",
        default_base_url="https://api.openai.com/v1/chat/completions",
        default_api_key_env="OPENAI_API_KEY",
        default_model="gpt-5",
    ),
    FrontierProvider.GEMINI: ProviderPreset(
        provider=FrontierProvider.GEMINI,
        wire_protocol="gemini",
        default_base_url="https://generativelanguage.googleapis.com/v1beta",
        default_api_key_env="GEMINI_API_KEY",
        default_model="gemini-2.5-pro",
    ),
    FrontierProvider.XAI: ProviderPreset(
        provider=FrontierProvider.XAI,
        wire_protocol="openai_chat",
        default_base_url="https://api.x.ai/v1/chat/completions",
        default_api_key_env="XAI_API_KEY",
        default_model="grok-3",
    ),
    FrontierProvider.DEEPSEEK: ProviderPreset(
        provider=FrontierProvider.DEEPSEEK,
        wire_protocol="openai_chat",
        default_base_url="https://api.deepseek.com/v1/chat/completions",
        default_api_key_env="DEEPSEEK_API_KEY",
        default_model="deepseek-reasoner",
    ),
    FrontierProvider.MISTRAL: ProviderPreset(
        provider=FrontierProvider.MISTRAL,
        wire_protocol="openai_chat",
        default_base_url="https://api.mistral.ai/v1/chat/completions",
        default_api_key_env="MISTRAL_API_KEY",
        default_model="mistral-large-latest",
    ),
    FrontierProvider.OPENROUTER: ProviderPreset(
        provider=FrontierProvider.OPENROUTER,
        wire_protocol="openai_chat",
        default_base_url="https://openrouter.ai/api/v1/chat/completions",
        default_api_key_env="OPENROUTER_API_KEY",
        default_model="anthropic/claude-sonnet-4-6",
    ),
    FrontierProvider.OLLAMA: ProviderPreset(
        provider=FrontierProvider.OLLAMA,
        wire_protocol="openai_chat",
        default_base_url="http://localhost:11434/v1/chat/completions",
        default_api_key_env="",
        default_model="llama3.3:70b",
    ),
    FrontierProvider.OPENAI_COMPATIBLE: ProviderPreset(
        provider=FrontierProvider.OPENAI_COMPATIBLE,
        wire_protocol="openai_chat",
        default_base_url="http://localhost:8000/v1/chat/completions",
        default_api_key_env="OPENAI_API_KEY",
        default_model="local-model",
    ),
}


@dataclass(frozen=True)
class FrontierEndpointConfig:
    """Configuration for a single frontier LLM endpoint."""

    provider: FrontierProvider
    model: str
    api_key: str = ""
    api_key_env: str = ""
    base_url: str = ""
    temperature: float = 0.0
    max_tokens: int = 1200
    timeout_seconds: int = 60
    max_retries: int = 3
    retry_backoff_seconds: float = 1.5
    enable_thinking: bool = False
    thinking_budget_tokens: int = 1024
    extra_headers: Dict[str, str] = field(default_factory=dict)
    extra_body: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "FrontierEndpointConfig":
        prov = FrontierProvider(str(data["provider"]).lower())
        preset = PROVIDER_PRESETS[prov]
        return cls(
            provider=prov,
            model=str(data.get("model") or preset.default_model),
            api_key=str(data.get("api_key", "")),
            api_key_env=str(data.get("api_key_env") or preset.default_api_key_env),
            base_url=str(data.get("base_url") or preset.default_base_url),
            temperature=float(data.get("temperature", 0.0)),
            max_tokens=int(data.get("max_tokens", 1200)),
            timeout_seconds=int(data.get("timeout_seconds", 60)),
            max_retries=int(data.get("max_retries", 3)),
            retry_backoff_seconds=float(data.get("retry_backoff_seconds", 1.5)),
            enable_thinking=bool(data.get("enable_thinking", False)),
            thinking_budget_tokens=int(data.get("thinking_budget_tokens", 1024)),
            extra_headers=dict(data.get("extra_headers", {})),
            extra_body=dict(data.get("extra_body", {})),
        )

    def resolved_api_key(self) -> str:
        if self.api_key:
            return self.api_key
        preset = PROVIDER_PRESETS[self.provider]
        env_name = self.api_key_env or preset.default_api_key_env
        if env_name:
            val = os.environ.get(env_name, "")
            if val:
                return val
            # Fallback for Gemini GOOGLE_API_KEY
            if self.provider == FrontierProvider.GEMINI:
                return os.environ.get("GOOGLE_API_KEY", "")
        return ""

    def resolved_url(self) -> str:
        preset = PROVIDER_PRESETS[self.provider]
        base = (self.base_url or preset.default_base_url).rstrip("/")
        if preset.wire_protocol == "gemini":
            if ":generateContent" in base:
                return base
            return f"{base}/models/{self.model}:generateContent"
        return base

    def to_dict(self) -> Dict[str, Any]:
        return {
            "provider": self.provider.value,
            "model": self.model,
            "api_key_env": self.api_key_env or PROVIDER_PRESETS[self.provider].default_api_key_env,
            "base_url": self.resolved_url(),
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "enable_thinking": self.enable_thinking,
        }


@dataclass(frozen=True)
class CompletionResult:
    """Normalized response returned by any frontier LLM provider."""

    provider: FrontierProvider
    model: str
    text: str
    thinking: str = ""
    usage: Dict[str, int] = field(default_factory=dict)
    raw_response: Dict[str, Any] = field(default_factory=dict)


HTTPTransportFn = Callable[[str, Dict[str, str], Dict[str, Any], int], Dict[str, Any]]


def _default_urllib_transport(
    url: str,
    headers: Dict[str, str],
    payload: Dict[str, Any],
    timeout_seconds: int,
) -> Dict[str, Any]:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
        return json.loads(resp.read().decode("utf-8"))


class FrontierLLMClient:
    """Unified multi-provider frontier LLM client with retries and native CoT extraction."""

    def __init__(
        self,
        config: FrontierEndpointConfig,
        transport: Optional[HTTPTransportFn] = None,
    ) -> None:
        self.config = config
        self.preset = PROVIDER_PRESETS[config.provider]
        self._transport = transport or _default_urllib_transport

    def build_request(
        self,
        system_prompt: str,
        user_prompt: str,
    ) -> Tuple[str, Dict[str, str], Dict[str, Any]]:
        """Construct provider-specific (url, headers, JSON payload)."""
        url = self.config.resolved_url()
        api_key = self.config.resolved_api_key()
        headers: Dict[str, str] = {"Content-Type": "application/json"}
        for k, v in self.preset.extra_headers:
            headers[k] = v
        headers.update(self.config.extra_headers)

        proto = self.preset.wire_protocol
        if proto == "anthropic":
            if api_key:
                headers["x-api-key"] = api_key
            payload: Dict[str, Any] = {
                "model": self.config.model,
                "max_tokens": self.config.max_tokens,
                "system": system_prompt,
                "messages": [{"role": "user", "content": user_prompt}],
            }
            if self.config.enable_thinking:
                payload["thinking"] = {
                    "type": "enabled",
                    "budget_tokens": self.config.thinking_budget_tokens,
                }
            else:
                payload["temperature"] = self.config.temperature
            payload.update(self.config.extra_body)
            return url, headers, payload

        if proto == "gemini":
            if api_key:
                headers["x-goog-api-key"] = api_key
            gen_cfg: Dict[str, Any] = {
                "temperature": self.config.temperature,
                "maxOutputTokens": self.config.max_tokens,
            }
            if self.config.enable_thinking:
                gen_cfg["thinkingConfig"] = {
                    "includeThoughts": True,
                    "thinkingBudget": self.config.thinking_budget_tokens,
                }
            payload = {
                "systemInstruction": {"parts": [{"text": system_prompt}]},
                "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                "generationConfig": gen_cfg,
            }
            payload.update(self.config.extra_body)
            return url, headers, payload

        # Default: openai_chat wire protocol (OpenAI, xAI, DeepSeek, Mistral, OpenRouter, Ollama, vLLM)
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        payload = {
            "model": self.config.model,
            "temperature": self.config.temperature,
            "max_tokens": self.config.max_tokens,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        payload.update(self.config.extra_body)
        return url, headers, payload

    def parse_response(self, raw: Dict[str, Any]) -> CompletionResult:
        """Extract visible text, native reasoning/thinking trace, and token usage."""
        proto = self.preset.wire_protocol
        if proto == "anthropic":
            text_parts: List[str] = []
            think_parts: List[str] = []
            for block in raw.get("content", []):
                btype = block.get("type")
                if btype == "thinking":
                    think_parts.append(str(block.get("thinking", "")))
                elif btype == "text":
                    text_parts.append(str(block.get("text", "")))
            usage_raw = raw.get("usage", {})
            usage = {
                "input_tokens": int(usage_raw.get("input_tokens", 0)),
                "output_tokens": int(usage_raw.get("output_tokens", 0)),
            }
            return CompletionResult(
                provider=self.config.provider,
                model=self.config.model,
                text="\n".join(text_parts).strip(),
                thinking="\n".join(think_parts).strip(),
                usage=usage,
                raw_response=raw,
            )

        if proto == "gemini":
            text_parts = []
            think_parts = []
            candidates = raw.get("candidates", [])
            if candidates:
                parts = candidates[0].get("content", {}).get("parts", [])
                for part in parts:
                    if part.get("thought") is True:
                        think_parts.append(str(part.get("text", "")))
                    elif "text" in part:
                        text_parts.append(str(part.get("text", "")))
            usage_meta = raw.get("usageMetadata", {})
            usage = {
                "input_tokens": int(usage_meta.get("promptTokenCount", 0)),
                "output_tokens": int(usage_meta.get("candidatesTokenCount", 0)),
            }
            return CompletionResult(
                provider=self.config.provider,
                model=self.config.model,
                text="\n".join(text_parts).strip(),
                thinking="\n".join(think_parts).strip(),
                usage=usage,
                raw_response=raw,
            )

        # openai_chat protocol
        choices = raw.get("choices", [])
        msg = choices[0].get("message", {}) if choices else {}
        text = str(msg.get("content") or "").strip()
        thinking = str(msg.get("reasoning_content") or msg.get("reasoning") or "").strip()
        usage_raw = raw.get("usage", {})
        usage = {
            "input_tokens": int(usage_raw.get("prompt_tokens", 0)),
            "output_tokens": int(usage_raw.get("completion_tokens", 0)),
        }
        return CompletionResult(
            provider=self.config.provider,
            model=self.config.model,
            text=text,
            thinking=thinking,
            usage=usage,
            raw_response=raw,
        )

    def complete(self, system_prompt: str, user_prompt: str) -> CompletionResult:
        """Execute a completion request with exponential backoff on transient HTTP errors."""
        url, headers, payload = self.build_request(system_prompt, user_prompt)
        last_exc: Optional[Exception] = None
        for attempt in range(max(1, self.config.max_retries)):
            try:
                raw = self._transport(url, headers, payload, self.config.timeout_seconds)
                return self.parse_response(raw)
            except urllib.error.HTTPError as exc:
                last_exc = exc
                retryable = exc.code in (408, 429, 500, 502, 503, 504)
                if not retryable or attempt + 1 >= self.config.max_retries:
                    body = ""
                    try:
                        body = exc.read().decode("utf-8", errors="replace")[:300]
                    except Exception:
                        pass
                    raise RuntimeError(
                        f"Frontier API error ({self.config.provider.value}/{self.config.model}) "
                        f"HTTP {exc.code}: {body}"
                    ) from exc
                time.sleep(self.config.retry_backoff_seconds * (2 ** attempt))
            except Exception as exc:
                last_exc = exc
                if attempt + 1 >= self.config.max_retries:
                    raise
                time.sleep(self.config.retry_backoff_seconds * (2 ** attempt))
        raise RuntimeError(f"Frontier API failed after retries: {last_exc}")


def list_supported_providers() -> List[Dict[str, str]]:
    """Return metadata for every supported frontier provider preset."""
    return [
        {
            "provider": p.provider.value,
            "wire_protocol": p.wire_protocol,
            "default_model": p.default_model,
            "api_key_env": p.default_api_key_env or "(none required)",
            "default_base_url": p.default_base_url,
        }
        for p in PROVIDER_PRESETS.values()
    ]
