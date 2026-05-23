# Agent runner library
# Provides reusable components for the orchestrator

from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class AgentConfig:
    name: str
    model: str
    max_turns: int
    cost_cap: float
    temperature: float = 0.3
    tools: List[str] = field(default_factory=list)


def load_agent_config(yaml_path: str) -> AgentConfig:
    """Load agent configuration from a YAML file."""
    import yaml
    with open(yaml_path) as f:
        data = yaml.safe_load(f)
    return AgentConfig(
        name=data["name"],
        model=data["model"],
        max_turns=data.get("max_turns", 25),
        cost_cap=data.get("cost_cap", 2.00),
        temperature=data.get("temperature", 0.3),
        tools=data.get("tools", []),
    )
