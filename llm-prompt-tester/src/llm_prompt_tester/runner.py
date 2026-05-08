"""Execute test suites against LLM providers."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Any

import httpx

from .suite import PromptTestSuite, TestCase, ProviderConfig, Criterion


# 2026 pricing per 1M tokens (input, output)
MODEL_PRICING: dict[str, tuple[float, float]] = {
    # OpenAI
    "gpt-5.5": (15.0, 45.0),
    "gpt-5.5-mini": (1.5, 6.0),
    "gpt-5.4": (10.0, 30.0),
    "gpt-4.1": (2.0, 8.0),
    "gpt-4.1-mini": (0.4, 1.6),
    "gpt-4.1-nano": (0.1, 0.4),
    "o3": (2.0, 8.0),
    "o3-mini": (1.1, 4.4),
    "o4-mini": (1.1, 4.4),
    # Anthropic
    "claude-4.7": (15.0, 75.0),
    "claude-4.7-sonnet": (3.0, 15.0),
    "claude-4.5-sonnet": (3.0, 15.0),
    "claude-4.5-haiku": (0.8, 4.0),
    "claude-opus-4": (15.0, 75.0),
    "claude-sonnet-4": (3.0, 15.0),
    "claude-haiku-3.5": (0.8, 4.0),
    # Google
    "gemini-3.0-pro": (1.25, 10.0),
    "gemini-2.5-pro": (1.25, 10.0),
    "gemini-2.5-flash": (0.15, 0.6),
    "gemini-2.0-flash": (0.1, 0.4),
    # DeepSeek
    "deepseek-v4": (0.27, 1.1),
    "deepseek-v3": (0.27, 1.1),
    "deepseek-r1": (0.55, 2.19),
    # Mistral
    "mistral-large": (2.0, 6.0),
    "mistral-small": (0.1, 0.3),
    "codestral": (0.3, 0.9),
    # Qwen
    "qwen3-235b": (0.6, 2.4),
    "qwen3-32b": (0.3, 1.2),
    "qwq-32b": (0.3, 1.2),
    # Xiaomi
    "mimo-v2.5-pro": (0.5, 2.0),
    "mimo-v2.5": (0.3, 1.2),
    # Kimi
    "kimi-k2.5": (0.6, 2.4),
    # xAI
    "grok-3": (3.0, 15.0),
    "grok-3-mini": (0.3, 0.5),
}


@dataclass
class TestResult:
    """Result of running a single test case against a provider/model."""

    test_name: str
    provider: str
    model: str
    response: str
    score: float = 0.0
    latency_ms: int = 0
    ttft_ms: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cost: float = 0.0
    passed_contains: bool = True
    passed_not_contains: bool = True
    criteria_scores: dict[str, float] = field(default_factory=dict)
    error: str | None = None
    raw_response: dict[str, Any] = field(default_factory=dict)

    @property
    def passed(self) -> bool:
        return self.error is None and self.passed_contains and self.passed_not_contains


class PromptTestRunner:
    """Run test cases against LLM providers."""

    def __init__(
        self,
        suite: PromptTestSuite,
        providers: list[str] | None = None,
        tests: list[str] | None = None,
        threshold: float = 0.0,
        judge_model: str | None = None,
        judge_base_url: str | None = None,
        judge_api_key: str | None = None,
    ):
        self.suite = suite
        self.threshold = threshold
        self.judge_model = judge_model
        self.judge_base_url = judge_base_url
        self.judge_api_key = judge_api_key

        # Filter providers if specified
        if providers:
            self.providers = [
                p for p in suite.providers if p.name in providers
            ]
        else:
            self.providers = suite.providers

        # Filter tests if specified
        if tests:
            self.test_cases = [
                t for t in suite.tests if t.name in tests
            ]
        else:
            self.test_cases = suite.tests

    def run(self) -> list[TestResult]:
        """Run all test cases against all providers/models."""
        results = []
        total = len(self.test_cases) * sum(
            len(p.models) for p in self.providers
        )
        current = 0

        for provider in self.providers:
            for model in provider.models:
                for test in self.test_cases:
                    current += 1
                    print(
                        f"  [{current}/{total}] {test.name} @ "
                        f"{provider.name}/{model}... ",
                        end="",
                        flush=True,
                    )
                    result = self._run_single(test, provider, model)
                    if result.error:
                        print(f"❌ {result.error}")
                    else:
                        print(f"✓ score={result.score:.2f} "
                              f"latency={result.latency_ms}ms "
                              f"cost=${result.cost:.6f}")
                    results.append(result)

        return results

    def _run_single(
        self, test: TestCase, provider: ProviderConfig, model: str
    ) -> TestResult:
        """Run a single test case against a provider/model."""
        start = time.perf_counter()

        try:
            messages = []
            if test.system:
                messages.append({"role": "system", "content": test.system})
            messages.append({"role": "user", "content": test.prompt})

            payload = {
                "model": model,
                "messages": messages,
                "max_tokens": test.max_tokens,
                "temperature": test.temperature,
                "stream": False,
            }

            headers = {
                "Authorization": f"Bearer {provider.api_key}",
                "Content-Type": "application/json",
            }

            url = f"{provider.base_url.rstrip('/')}/chat/completions"

            with httpx.Client(timeout=provider.timeout) as client:
                ttft_start = time.perf_counter()
                resp = client.post(url, json=payload, headers=headers)
                ttft = int((time.perf_counter() - ttft_start) * 1000)

            latency = int((time.perf_counter() - start) * 1000)

            if resp.status_code != 200:
                return TestResult(
                    test_name=test.name,
                    provider=provider.name,
                    model=model,
                    response="",
                    latency_ms=latency,
                    error=f"HTTP {resp.status_code}: {resp.text[:200]}",
                )

            data = resp.json()
            response_text = data["choices"][0]["message"]["content"]
            usage = data.get("usage", {})
            input_tokens = usage.get("prompt_tokens", 0)
            output_tokens = usage.get("completion_tokens", 0)

            # Calculate cost
            cost = self._calculate_cost(model, input_tokens, output_tokens)

            # Check expected contains/not-contains
            passed_contains = all(
                exp.lower() in response_text.lower()
                for exp in test.expected_contains
            )
            passed_not_contains = all(
                exp.lower() not in response_text.lower()
                for exp in test.expected_not_contains
            )

            # Evaluate quality if criteria defined
            score = 0.0
            criteria_scores = {}
            if test.evaluation.criteria:
                score, criteria_scores = self._evaluate_quality(
                    test, response_text
                )
            elif passed_contains and passed_not_contains:
                score = 1.0

            return TestResult(
                test_name=test.name,
                provider=provider.name,
                model=model,
                response=response_text,
                score=score,
                latency_ms=latency,
                ttft_ms=ttft,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                cost=cost,
                passed_contains=passed_contains,
                passed_not_contains=passed_not_contains,
                criteria_scores=criteria_scores,
                raw_response=data,
            )

        except Exception as e:
            latency = int((time.perf_counter() - start) * 1000)
            return TestResult(
                test_name=test.name,
                provider=provider.name,
                model=model,
                response="",
                latency_ms=latency,
                error=str(e),
            )

    def _calculate_cost(
        self, model: str, input_tokens: int, output_tokens: int
    ) -> float:
        """Calculate cost based on 2026 pricing."""
        # Try exact match first, then partial match
        pricing = MODEL_PRICING.get(model)
        if not pricing:
            for key, value in MODEL_PRICING.items():
                if key in model or model in key:
                    pricing = value
                    break

        if not pricing:
            return 0.0

        input_rate, output_rate = pricing
        return (input_tokens * input_rate + output_tokens * output_rate) / 1_000_000

    def _evaluate_quality(
        self, test: TestCase, response: str
    ) -> tuple[float, dict[str, float]]:
        """Use an LLM judge to evaluate response quality."""
        judge_url = (
            self.judge_base_url
            or test.evaluation.judge_base_url
            or "https://api.global.xidao.online/v1"
        )
        judge_key = self.judge_api_key or ""
        judge_model = (
            self.judge_model
            or test.evaluation.judge_model
            or "claude-4.7-sonnet"
        )

        criteria_text = "\n".join(
            f"- {c.name} (weight {c.weight}): {c.description}"
            for c in test.evaluation.criteria
        )

        judge_prompt = f"""You are evaluating an LLM response. Score each criterion from 0.0 to 1.0.

ORIGINAL PROMPT:
{test.prompt}

EXPECTED BEHAVIOR:
{criteria_text}

ACTUAL RESPONSE:
{response}

Score each criterion. Respond ONLY with valid JSON:
{{"scores": {{"criterion_name": 0.0, ...}}, "overall": 0.0}}"""

        try:
            headers = {
                "Authorization": f"Bearer {judge_key}",
                "Content-Type": "application/json",
            }
            payload = {
                "model": judge_model,
                "messages": [{"role": "user", "content": judge_prompt}],
                "max_tokens": 300,
                "temperature": 0.0,
            }

            with httpx.Client(timeout=60) as client:
                resp = client.post(
                    f"{judge_url.rstrip('/')}/chat/completions",
                    json=payload,
                    headers=headers,
                )

            if resp.status_code != 200:
                return 0.0, {}

            judge_response = resp.json()["choices"][0]["message"]["content"]

            # Parse JSON from response
            # Try to find JSON in the response
            json_match = judge_response
            if "```" in judge_response:
                import re
                match = re.search(r"```(?:json)?\s*(.*?)```", judge_response, re.DOTALL)
                if match:
                    json_match = match.group(1)

            scores_data = json.loads(json_match)
            criteria_scores = scores_data.get("scores", {})

            # Calculate weighted score
            weighted_score = 0.0
            total_weight = 0.0
            for criterion in test.evaluation.criteria:
                if criterion.name in criteria_scores:
                    weighted_score += (
                        criteria_scores[criterion.name] * criterion.weight
                    )
                    total_weight += criterion.weight

            if total_weight > 0:
                overall = weighted_score / total_weight
            else:
                overall = scores_data.get("overall", 0.0)

            return overall, criteria_scores

        except Exception:
            # Fall back to simple contains check
            if test.expected_contains:
                passed = all(
                    exp.lower() in response.lower()
                    for exp in test.expected_contains
                )
                return (1.0 if passed else 0.0), {}
            return 0.0, {}


def run_suite(
    suite: PromptTestSuite,
    providers: list[str] | None = None,
    tests: list[str] | None = None,
    threshold: float = 0.0,
    judge_model: str | None = None,
    judge_base_url: str | None = None,
    judge_api_key: str | None = None,
) -> list[TestResult]:
    """Run a test suite and return results."""
    runner = PromptTestRunner(
        suite=suite,
        providers=providers,
        tests=tests,
        threshold=threshold,
        judge_model=judge_model,
        judge_base_url=judge_base_url,
        judge_api_key=judge_api_key,
    )
    return runner.run()
