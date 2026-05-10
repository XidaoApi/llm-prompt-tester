"""YAML-driven test suite definitions."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


@dataclass
class Criterion:
    """Single evaluation criterion."""

    name: str
    weight: float
    description: str


@dataclass
class EvaluationConfig:
    """Configuration for how a test response is evaluated."""

    criteria: list[Criterion] = field(default_factory=list)
    judge_model: str | None = None
    judge_base_url: str | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> EvaluationConfig:
        criteria = []
        for c in data.get("criteria", []):
            criteria.append(
                Criterion(
                    name=c["name"],
                    weight=c.get("weight", 1.0),
                    description=c.get("description", ""),
                )
            )
        return cls(
            criteria=criteria,
            judge_model=data.get("judge_model"),
            judge_base_url=data.get("judge_base_url"),
        )


@dataclass
class TestCase:
    """A single prompt test case."""

    name: str
    prompt: str
    system: str | None = None
    max_tokens: int = 500
    temperature: float = 0.0
    expected_contains: list[str] = field(default_factory=list)
    expected_not_contains: list[str] = field(default_factory=list)
    evaluation: EvaluationConfig = field(default_factory=EvaluationConfig)
    tags: list[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TestCase:
        eval_config = EvaluationConfig.from_dict(data.get("evaluation", {}))
        return cls(
            name=data["name"],
            prompt=data["prompt"],
            system=data.get("system"),
            max_tokens=data.get("max_tokens", 500),
            temperature=data.get("temperature", 0.0),
            expected_contains=data.get("expected_contains", []),
            expected_not_contains=data.get("expected_not_contains", []),
            evaluation=eval_config,
            tags=data.get("tags", []),
        )


@dataclass
class ProviderConfig:
    """Configuration for an LLM provider."""

    name: str
    base_url: str
    api_key: str
    models: list[str] = field(default_factory=list)
    rate_limit: int = 10
    timeout: int = 30

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ProviderConfig:
        api_key = _resolve_env_var(data.get("api_key", ""))
        return cls(
            name=data["name"],
            base_url=data["base_url"],
            api_key=api_key,
            models=data.get("models", []),
            rate_limit=data.get("rate_limit", 10),
            timeout=data.get("timeout", 30),
        )


@dataclass
class PromptTestSuite:
    """A complete test suite with providers and test cases."""

    name: str
    description: str
    providers: list[ProviderConfig]
    tests: list[TestCase]
    tags: list[str] = field(default_factory=list)

    @classmethod
    def from_yaml(cls, path: str | Path) -> PromptTestSuite:
        """Load a test suite from a YAML file."""
        path = Path(path)
        with open(path) as f:
            data = yaml.safe_load(f)

        # Resolve env vars in the entire document
        data = _resolve_env_vars_in_dict(data)

        providers = [ProviderConfig.from_dict(p) for p in data.get("providers", [])]
        tests = [TestCase.from_dict(t) for t in data.get("tests", [])]

        return cls(
            name=data.get("name", path.stem),
            description=data.get("description", ""),
            providers=providers,
            tests=tests,
            tags=data.get("tags", []),
        )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PromptTestSuite:
        providers = [ProviderConfig.from_dict(p) for p in data.get("providers", [])]
        tests = [TestCase.from_dict(t) for t in data.get("tests", [])]
        return cls(
            name=data.get("name", "unnamed"),
            description=data.get("description", ""),
            providers=providers,
            tests=tests,
            tags=data.get("tags", []),
        )


def _resolve_env_var(value: str) -> str:
    """Resolve ${VAR} patterns in strings."""
    if not isinstance(value, str):
        return value

    def _replace(match: re.Match) -> str:
        var_name = match.group(1)
        return os.environ.get(var_name, match.group(0))

    return re.sub(r"\$\{(\w+)\}", _replace, value)


def _resolve_env_vars_in_dict(data: Any) -> Any:
    """Recursively resolve env vars in a dictionary."""
    if isinstance(data, str):
        return _resolve_env_var(data)
    elif isinstance(data, dict):
        return {k: _resolve_env_vars_in_dict(v) for k, v in data.items()}
    elif isinstance(data, list):
        return [_resolve_env_vars_in_dict(item) for item in data]
    return data
