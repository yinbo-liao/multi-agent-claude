"""Sub-Agent CLI configuration loader.

Reads .claude/config/subagent.yaml and provides typed access
to model routing, prompts, gate, and logging configuration.

Usage:
    from tools.subagent.core.config import SubAgentConfig

    config = SubAgentConfig()
    coding_model = config.get_model("coding")
    print(coding_model["endpoint"])
"""

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml


# Default configuration paths
DEFAULT_CONFIG_PATHS = [
    ".claude/config/subagent.yaml",
]

# Sensible defaults when config file is missing
DEFAULT_CONFIG: Dict[str, Any] = {
    "models": {
        "reasoning": {
            "provider": "resonix",
            "model": "resonix-reasoner-v2",
            "api_key_env": "RESONIX_API_KEY",
            "endpoint": "https://api.resonix.ai/v1/chat/completions",
            "max_tokens": 8000,
            "temperature": 0.1,
            "timeout": 120,
            "cost_per_1k_input": 0.015,
            "cost_per_1k_output": 0.060,
        },
        "coding": {
            "provider": "deepseek",
            "model": "deepseek-coder-v2",
            "api_key_env": "DEEPSEEK_API_KEY",
            "endpoint": "https://api.deepseek.com/v1/chat/completions",
            "max_tokens": 8000,
            "temperature": 0.2,
            "timeout": 60,
            "cost_per_1k_input": 0.0014,
            "cost_per_1k_output": 0.0028,
        },
        "review": {
            "provider": "deepseek",
            "model": "deepseek-chat-v2",
            "api_key_env": "DEEPSEEK_API_KEY",
            "endpoint": "https://api.deepseek.com/v1/chat/completions",
            "max_tokens": 4000,
            "temperature": 0.1,
            "timeout": 60,
            "cost_per_1k_input": 0.0014,
            "cost_per_1k_output": 0.0028,
        },
    },
    "routing": {
        "spec_generation": "reasoning",
        "architecture_design": "reasoning",
        "security_audit": "reasoning",
        "performance_analysis": "reasoning",
        "backend_code": "coding",
        "frontend_code": "coding",
        "test_generation": "coding",
        "code_review": "review",
        "default": "coding",
    },
    "logging": {
        "level": "INFO",
        "file": ".claude/logs/subagent.log",
        "format": "json",
    },
}


@dataclass
class ModelConfig:
    """Typed model configuration."""
    provider: str
    model: str
    api_key_env: str
    endpoint: str
    max_tokens: int = 8000
    temperature: float = 0.2
    timeout: int = 60
    cost_per_1k_input: float = 0.0014
    cost_per_1k_output: float = 0.0028


class SubAgentConfig:
    """Loads and provides access to Sub-Agent CLI configuration."""

    def __init__(self, config_path: Optional[str] = None):
        """Initialize configuration.

        Args:
            config_path: Path to subagent.yaml. If None, searches default locations.
        """
        self.config_path = config_path
        self._config: Dict[str, Any] = {}
        self._load()

    def _load(self) -> None:
        """Load configuration from YAML file or use defaults."""
        paths_to_try = [self.config_path] if self.config_path else DEFAULT_CONFIG_PATHS

        loaded = False
        for path in paths_to_try:
            if path and Path(path).exists():
                try:
                    with open(path, "r", encoding="utf-8") as f:
                        self._config = yaml.safe_load(f) or {}
                    loaded = True
                    break
                except (yaml.YAMLError, OSError):
                    pass

        if not loaded:
            self._config = DEFAULT_CONFIG.copy()

    # ---- Model access ----

    def get_model(self, model_type: str) -> Dict[str, Any]:
        """Get configuration for a specific model type.

        Args:
            model_type: One of 'reasoning', 'coding', 'review'.

        Returns:
            Dict with model configuration. Empty dict if type not found.
        """
        models = self._config.get("models", {})
        return models.get(model_type, {}).copy()

    def get_model_config(self, model_type: str) -> Optional[ModelConfig]:
        """Get typed ModelConfig for a model type.

        Args:
            model_type: One of 'reasoning', 'coding', 'review'.

        Returns:
            ModelConfig or None if type not found.
        """
        m = self.get_model(model_type)
        if not m:
            return None
        return ModelConfig(
            provider=m.get("provider", "unknown"),
            model=m.get("model", "unknown"),
            api_key_env=m.get("api_key_env", ""),
            endpoint=m.get("endpoint", ""),
            max_tokens=m.get("max_tokens", 8000),
            temperature=m.get("temperature", 0.2),
            timeout=m.get("timeout", 60),
            cost_per_1k_input=m.get("cost_per_1k_input", 0.0014),
            cost_per_1k_output=m.get("cost_per_1k_output", 0.0028),
        )

    def get_api_key(self, model_type: str) -> Optional[str]:
        """Resolve API key from environment variable.

        Args:
            model_type: Model type to get key for.

        Returns:
            API key string or None if not found.
        """
        m = self.get_model(model_type)
        env_var = m.get("api_key_env", "")
        if env_var:
            return os.environ.get(env_var)
        return None

    # ---- Routing ----

    def get_route(self, task_type: str) -> str:
        """Determine which model should handle a task type.

        Args:
            task_type: Type of task (e.g., 'backend_code', 'spec_generation').

        Returns:
            Model type string ('reasoning', 'coding', or 'review').
        """
        routing = self._config.get("routing", {})
        return routing.get(task_type, routing.get("default", "coding"))

    # ---- Paths ----

    @property
    def specs_dir(self) -> str:
        return self._config.get("specs_dir", "specs")

    @property
    def output_dir(self) -> str:
        return self._config.get("output_dir", ".subagent-output")

    @property
    def gate_dir(self) -> str:
        return self._config.get("gate_dir", ".claude/gates")

    @property
    def memory_dir(self) -> str:
        return self._config.get("memory_dir", ".claude/memory")

    @property
    def prompts_dir(self) -> str:
        return self._config.get("prompts_dir", "tools/subagent/prompts")

    # ---- Logging ----

    def get_logging_config(self) -> Dict[str, str]:
        """Get logging configuration."""
        return self._config.get("logging", DEFAULT_CONFIG["logging"]).copy()

    # ---- Full config ----

    def get_all(self) -> Dict[str, Any]:
        """Return the full configuration dict (read-only copy)."""
        return self._config.copy()
