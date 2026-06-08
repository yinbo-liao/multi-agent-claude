"""Live model provider adapters for real API integration.

Abstracts HTTP calls to DeepSeek, Anthropic, and Resonix APIs behind
a unified interface. Supports streaming, retry with exponential backoff,
health checks, and token-level cost tracking.

Architecture:
    ProviderAdapter (ABC)
      ├── DeepSeekAdapter     — OpenAI-compatible chat completions
      ├── AnthropicAdapter    — Anthropic Messages API
      └── ResonixAdapter      — Resonix reasoning API (proposed)

    ProviderFactory.create(provider_name) → ProviderAdapter

Usage:
    from orchestrator.lib.provider_adapters import ProviderFactory

    adapter = ProviderFactory.create("deepseek", api_key="sk-...")
    response = adapter.chat([
        {"role": "system", "content": "You are a helpful assistant."},
        {"role": "user", "content": "Write a function."},
    ])
    print(f"Cost: ${response.cost_usd:.4f}")
"""

import json
import os
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple


# ------------------------------------------------------------------
# Data Classes
# ------------------------------------------------------------------

@dataclass
class ProviderResponse:
    """Unified response from any provider."""
    content: str
    model: str
    provider: str
    input_tokens: int = 0
    output_tokens: int = 0
    cache_hit_tokens: int = 0
    cache_miss_tokens: int = 0
    cost_usd: float = 0.0
    latency_ms: float = 0.0
    finish_reason: str = "stop"
    raw_response: Optional[Dict] = None
    error: Optional[str] = None
    attempt: int = 1  # Which attempt succeeded


@dataclass
class ProviderConfig:
    """Configuration for a model provider."""
    provider: str
    model: str
    api_key_env: str
    endpoint: str
    max_tokens: int = 8000
    temperature: float = 0.2
    timeout: int = 120
    max_retries: int = 3
    cost_per_1k_input: float = 0.0014
    cost_per_1k_output: float = 0.0028
    cache_read_cost_per_1k: float = 0.0000028  # DeepSeek cached input
    supports_streaming: bool = False


# ------------------------------------------------------------------
# Abstract Provider Adapter
# ------------------------------------------------------------------

class ProviderAdapter(ABC):
    """Abstract base for model provider adapters."""

    def __init__(self, config: ProviderConfig, api_key: Optional[str] = None):
        self.config = config
        self.api_key = api_key or os.environ.get(config.api_key_env, "")
        self._healthy: Optional[bool] = None

    @abstractmethod
    def chat(self, messages: List[Dict[str, str]], **kwargs) -> ProviderResponse:
        """Send a chat completion request.

        Args:
            messages: List of message dicts with 'role' and 'content'.
            **kwargs: Provider-specific overrides.

        Returns:
            ProviderResponse with content, tokens, and cost.
        """
        ...

    @abstractmethod
    def health_check(self) -> bool:
        """Check if the provider API is reachable and authenticated."""
        ...

    def estimate_cost(self, input_tokens: int, output_tokens: int,
                      cache_hit: int = 0, cache_miss: int = 0) -> float:
        """Estimate cost based on token counts.

        Args:
            input_tokens: Total input tokens.
            output_tokens: Total output tokens.
            cache_hit: Tokens served from cache.
            cache_miss: Tokens not in cache.

        Returns:
            Estimated cost in USD.
        """
        cfg = self.config
        # Cache hits cost less (DeepSeek specific)
        cache_cost = (cache_hit / 1000) * cfg.cache_read_cost_per_1k
        # Non-cached input at regular rate
        regular_input = max(0, input_tokens - cache_hit)
        input_cost = (regular_input / 1000) * cfg.cost_per_1k_input
        # Output always at output rate
        output_cost = (output_tokens / 1000) * cfg.cost_per_1k_output

        return round(cache_cost + input_cost + output_cost, 6)

    @property
    def is_healthy(self) -> bool:
        """Return cached health status, checking if unknown."""
        if self._healthy is None:
            self._healthy = self.health_check()
        return self._healthy

    @staticmethod
    def _http_post(endpoint: str, headers: Dict, body: Dict,
                   timeout: int = 120) -> Tuple[int, Dict, str]:
        """Make an HTTP POST request (uses urllib to avoid extra deps).

        Returns:
            (status_code, response_dict, error_message)
        """
        import urllib.request
        import urllib.error

        data = json.dumps(body).encode("utf-8")
        req = urllib.request.Request(
            endpoint, data=data, headers=headers, method="POST"
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                response_data = json.loads(resp.read().decode("utf-8"))
                return resp.status, response_data, ""
        except urllib.error.HTTPError as e:
            error_body = ""
            try:
                error_body = e.read().decode("utf-8")[:500]
            except Exception:
                pass
            return e.code, {}, f"HTTP {e.code}: {error_body}"
        except Exception as e:
            return 0, {}, str(e)


# ------------------------------------------------------------------
# DeepSeek Adapter (OpenAI-compatible)
# ------------------------------------------------------------------

class DeepSeekAdapter(ProviderAdapter):
    """Adapter for DeepSeek API (OpenAI-compatible chat completions)."""

    def __init__(self, config: Optional[ProviderConfig] = None,
                 api_key: Optional[str] = None):
        cfg = config or ProviderConfig(
            provider="deepseek",
            model="deepseek-chat",
            api_key_env="DEEPSEEK_API_KEY",
            endpoint="https://api.deepseek.com/v1/chat/completions",
            max_tokens=8000,
            temperature=0.2,
            timeout=120,
            max_retries=3,
            cost_per_1k_input=0.0014,   # $0.14/M input
            cost_per_1k_output=0.0028,  # $0.28/M output
            cache_read_cost_per_1k=0.0000028,  # $0.0028/M cached input
            supports_streaming=False,
        )
        super().__init__(cfg, api_key)

    def chat(self, messages: List[Dict[str, str]], **kwargs) -> ProviderResponse:
        """Send chat completion to DeepSeek."""
        if not self.api_key:
            return ProviderResponse(
                content="", model=self.config.model, provider="deepseek",
                error="DEEPSEEK_API_KEY not set",
            )

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }

        body = {
            "model": kwargs.get("model", self.config.model),
            "messages": messages,
            "max_tokens": kwargs.get("max_tokens", self.config.max_tokens),
            "temperature": kwargs.get("temperature", self.config.temperature),
            "stream": False,
        }

        for attempt in range(1, self.config.max_retries + 1):
            start = time.time()
            status, data, error = self._http_post(
                self.config.endpoint, headers, body, self.config.timeout
            )
            latency = (time.time() - start) * 1000

            if status == 200:
                choice = data.get("choices", [{}])[0]
                usage = data.get("usage", {})
                input_tokens = usage.get("prompt_tokens", 0)
                output_tokens = usage.get("completion_tokens", 0)
                cache_hit = usage.get("prompt_cache_hit_tokens", 0)
                cache_miss = usage.get("prompt_cache_miss_tokens", input_tokens - cache_hit)

                cost = self.estimate_cost(input_tokens, output_tokens, cache_hit, cache_miss)

                return ProviderResponse(
                    content=choice.get("message", {}).get("content", ""),
                    model=data.get("model", self.config.model),
                    provider="deepseek",
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    cache_hit_tokens=cache_hit,
                    cache_miss_tokens=cache_miss,
                    cost_usd=cost,
                    latency_ms=round(latency, 1),
                    finish_reason=choice.get("finish_reason", "stop"),
                    raw_response=data,
                    attempt=attempt,
                )

            # Retry on rate limit or server errors
            if status in (429, 500, 502, 503) and attempt < self.config.max_retries:
                backoff = min(2 ** attempt, 30)
                time.sleep(backoff)
                continue

            return ProviderResponse(
                content="", model=self.config.model, provider="deepseek",
                error=error or f"HTTP {status}", latency_ms=round(latency, 1),
                attempt=attempt,
            )

        return ProviderResponse(
            content="", model=self.config.model, provider="deepseek",
            error="Max retries exceeded", attempt=self.config.max_retries,
        )

    def health_check(self) -> bool:
        """Verify DeepSeek API is reachable."""
        if not self.api_key:
            return False
        status, data, _ = self._http_post(
            self.config.endpoint,
            {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            {
                "model": self.config.model,
                "messages": [{"role": "user", "content": "ping"}],
                "max_tokens": 1,
            },
            timeout=10,
        )
        return status == 200


# ------------------------------------------------------------------
# Anthropic Adapter
# ------------------------------------------------------------------

class AnthropicAdapter(ProviderAdapter):
    """Adapter for Anthropic Claude API."""

    ANTHROPIC_ENDPOINT = "https://api.anthropic.com/v1/messages"

    def __init__(self, config: Optional[ProviderConfig] = None,
                 api_key: Optional[str] = None):
        cfg = config or ProviderConfig(
            provider="anthropic",
            model="claude-sonnet-4-6",
            api_key_env="ANTHROPIC_API_KEY",
            endpoint=self.ANTHROPIC_ENDPOINT,
            max_tokens=8000,
            temperature=0.3,
            timeout=180,
            max_retries=3,
            cost_per_1k_input=0.003,    # $3/M input (Sonnet)
            cost_per_1k_output=0.015,   # $15/M output
            cache_read_cost_per_1k=0.0003,  # $0.30/M cached
            supports_streaming=True,
        )
        super().__init__(cfg, api_key)

    def chat(self, messages: List[Dict[str, str]], **kwargs) -> ProviderResponse:
        """Send message to Anthropic Claude API."""
        if not self.api_key:
            return ProviderResponse(
                content="", model=self.config.model, provider="anthropic",
                error="ANTHROPIC_API_KEY not set",
            )

        headers = {
            "Content-Type": "application/json",
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
        }

        # Convert OpenAI-format messages to Anthropic format
        system_prompt = ""
        anthropic_messages = []
        for msg in messages:
            if msg["role"] == "system":
                system_prompt = msg["content"]
            else:
                anthropic_messages.append({
                    "role": msg["role"],
                    "content": msg["content"],
                })

        body: Dict[str, Any] = {
            "model": kwargs.get("model", self.config.model),
            "messages": anthropic_messages,
            "max_tokens": kwargs.get("max_tokens", self.config.max_tokens),
        }
        if system_prompt:
            body["system"] = system_prompt

        for attempt in range(1, self.config.max_retries + 1):
            start = time.time()
            status, data, error = self._http_post(
                self.config.endpoint, headers, body, self.config.timeout
            )
            latency = (time.time() - start) * 1000

            if status == 200:
                content_blocks = data.get("content", [])
                text = "".join(
                    b.get("text", "") for b in content_blocks
                    if b.get("type") == "text"
                )
                usage = data.get("usage", {})
                input_tokens = usage.get("input_tokens", 0)
                output_tokens = usage.get("output_tokens", 0)
                cache_hit = usage.get("cache_read_input_tokens", 0)
                # Anthropic doesn't separate cache miss the same way
                cache_miss = max(0, input_tokens - cache_hit)

                cost = self.estimate_cost(input_tokens, output_tokens, cache_hit, cache_miss)

                return ProviderResponse(
                    content=text,
                    model=data.get("model", self.config.model),
                    provider="anthropic",
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    cache_hit_tokens=cache_hit,
                    cache_miss_tokens=cache_miss,
                    cost_usd=cost,
                    latency_ms=round(latency, 1),
                    finish_reason=data.get("stop_reason", "end_turn"),
                    raw_response=data,
                    attempt=attempt,
                )

            if status in (429, 500, 502, 503, 529) and attempt < self.config.max_retries:
                backoff = min(2 ** attempt, 30)
                time.sleep(backoff)
                continue

            return ProviderResponse(
                content="", model=self.config.model, provider="anthropic",
                error=error or f"HTTP {status}", latency_ms=round(latency, 1),
                attempt=attempt,
            )

        return ProviderResponse(
            content="", model=self.config.model, provider="anthropic",
            error="Max retries exceeded", attempt=self.config.max_retries,
        )

    def health_check(self) -> bool:
        """Verify Anthropic API is reachable."""
        if not self.api_key:
            return False
        status, _, _ = self._http_post(
            self.config.endpoint,
            {
                "Content-Type": "application/json",
                "x-api-key": self.api_key,
                "anthropic-version": "2023-06-01",
            },
            {
                "model": self.config.model,
                "messages": [{"role": "user", "content": "ping"}],
                "max_tokens": 1,
            },
            timeout=10,
        )
        return status == 200


# ------------------------------------------------------------------
# Resonix Adapter (Proposed API)
# ------------------------------------------------------------------

class ResonixAdapter(ProviderAdapter):
    """Adapter for Resonix reasoning API (proposed interface).

    When Resonix API is published, update the endpoint and auth header.
    Currently uses the same OpenAI-compatible pattern as DeepSeek.
    """

    def __init__(self, config: Optional[ProviderConfig] = None,
                 api_key: Optional[str] = None):
        cfg = config or ProviderConfig(
            provider="resonix",
            model="resonix-reasoner-v2",
            api_key_env="RESONIX_API_KEY",
            endpoint="https://api.resonix.ai/v1/chat/completions",
            max_tokens=8000,
            temperature=0.1,
            timeout=180,
            max_retries=2,
            cost_per_1k_input=0.015,    # $15/M input
            cost_per_1k_output=0.060,   # $60/M output
            cache_read_cost_per_1k=0.008,
            supports_streaming=False,
        )
        super().__init__(cfg, api_key)

    def chat(self, messages: List[Dict[str, str]], **kwargs) -> ProviderResponse:
        """Send chat completion to Resonix."""
        if not self.api_key:
            return ProviderResponse(
                content="", model=self.config.model, provider="resonix",
                error="RESONIX_API_KEY not set",
            )

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }

        body = {
            "model": kwargs.get("model", self.config.model),
            "messages": messages,
            "max_tokens": kwargs.get("max_tokens", self.config.max_tokens),
            "temperature": kwargs.get("temperature", self.config.temperature),
        }

        for attempt in range(1, self.config.max_retries + 1):
            start = time.time()
            status, data, error = self._http_post(
                self.config.endpoint, headers, body, self.config.timeout
            )
            latency = (time.time() - start) * 1000

            if status == 200:
                choice = data.get("choices", [{}])[0]
                usage = data.get("usage", {})
                input_tokens = usage.get("prompt_tokens", 0)
                output_tokens = usage.get("completion_tokens", 0)
                cache_hit = usage.get("prompt_cache_hit_tokens", 0)
                cache_miss = max(0, input_tokens - cache_hit)

                cost = self.estimate_cost(input_tokens, output_tokens, cache_hit, cache_miss)

                return ProviderResponse(
                    content=choice.get("message", {}).get("content", ""),
                    model=data.get("model", self.config.model),
                    provider="resonix",
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    cache_hit_tokens=cache_hit,
                    cache_miss_tokens=cache_miss,
                    cost_usd=cost,
                    latency_ms=round(latency, 1),
                    finish_reason=choice.get("finish_reason", "stop"),
                    raw_response=data,
                    attempt=attempt,
                )

            if status in (429, 500, 502) and attempt < self.config.max_retries:
                backoff = min(2 ** attempt, 30)
                time.sleep(backoff)
                continue

            return ProviderResponse(
                content="", model=self.config.model, provider="resonix",
                error=error or f"HTTP {status}", latency_ms=round(latency, 1),
                attempt=attempt,
            )

        return ProviderResponse(
            content="", model=self.config.model, provider="resonix",
            error="Max retries exceeded", attempt=self.config.max_retries,
        )

    def health_check(self) -> bool:
        """Verify Resonix API is reachable."""
        if not self.api_key:
            return False
        status, _, _ = self._http_post(
            self.config.endpoint,
            {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            {
                "model": self.config.model,
                "messages": [{"role": "user", "content": "ping"}],
                "max_tokens": 1,
            },
            timeout=10,
        )
        return status == 200


# ------------------------------------------------------------------
# Provider Factory
# ------------------------------------------------------------------

class ProviderFactory:
    """Factory for creating provider adapters.

    Usage:
        adapter = ProviderFactory.create("deepseek", api_key="sk-...")
        response = adapter.chat([{"role": "user", "content": "Hello"}])
    """

    _adapters = {
        "deepseek": DeepSeekAdapter,
        "anthropic": AnthropicAdapter,
        "resonix": ResonixAdapter,
    }

    @classmethod
    def create(cls, provider: str, api_key: Optional[str] = None,
               config: Optional[ProviderConfig] = None) -> ProviderAdapter:
        """Create a provider adapter instance.

        Args:
            provider: Provider name ('deepseek', 'anthropic', 'resonix').
            api_key: API key string. Reads from env if None.
            config: ProviderConfig override.

        Returns:
            ProviderAdapter instance.

        Raises:
            ValueError: If provider is not supported.
        """
        adapter_class = cls._adapters.get(provider.lower())
        if adapter_class is None:
            raise ValueError(
                f"Unknown provider '{provider}'. "
                f"Supported: {', '.join(cls._adapters.keys())}"
            )
        return adapter_class(config=config, api_key=api_key)

    @classmethod
    def create_all(cls, api_keys: Optional[Dict[str, str]] = None) -> Dict[str, ProviderAdapter]:
        """Create adapters for all supported providers.

        Args:
            api_keys: Dict mapping provider name to API key.

        Returns:
            Dict of provider_name → ProviderAdapter.
        """
        keys = api_keys or {}
        return {
            name: cls.create(name, api_key=keys.get(name))
            for name in cls._adapters
        }

    @classmethod
    def available_providers(cls) -> List[str]:
        """List all supported provider names."""
        return list(cls._adapters.keys())
