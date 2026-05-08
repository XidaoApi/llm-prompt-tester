"""Tests for llm-prompt-tester package."""

import json
from pathlib import Path

import pytest

from llm_prompt_tester.suite import (
    Criterion,
    EvaluationConfig,
    PromptTestSuite,
    ProviderConfig,
    TestCase,
    _resolve_env_var,
)


class TestSuiteParsing:
    """Test YAML suite loading and parsing."""

    def test_parse_provider_config(self):
        data = {
            "name": "test",
            "base_url": "https://api.example.com/v1",
            "api_key": "test-key",
            "models": ["model-a", "model-b"],
        }
        provider = ProviderConfig.from_dict(data)
        assert provider.name == "test"
        assert provider.base_url == "https://api.example.com/v1"
        assert provider.api_key == "test-key"
        assert provider.models == ["model-a", "model-b"]
        assert provider.rate_limit == 10  # default
        assert provider.timeout == 30  # default

    def test_parse_test_case(self):
        data = {
            "name": "test-1",
            "prompt": "What is 2+2?",
            "expected_contains": ["4"],
            "max_tokens": 100,
            "evaluation": {
                "criteria": [
                    {"name": "accuracy", "weight": 0.5, "description": "Correct answer"},
                    {"name": "brevity", "weight": 0.5, "description": "Short answer"},
                ]
            },
        }
        test = TestCase.from_dict(data)
        assert test.name == "test-1"
        assert test.prompt == "What is 2+2?"
        assert test.expected_contains == ["4"]
        assert test.max_tokens == 100
        assert len(test.evaluation.criteria) == 2
        assert test.evaluation.criteria[0].name == "accuracy"
        assert test.evaluation.criteria[0].weight == 0.5

    def test_parse_evaluation_config(self):
        data = {
            "criteria": [
                {"name": "quality", "weight": 1.0, "description": "Good stuff"},
            ],
            "judge_model": "gpt-5.5",
        }
        config = EvaluationConfig.from_dict(data)
        assert len(config.criteria) == 1
        assert config.judge_model == "gpt-5.5"

    def test_parse_suite_from_dict(self):
        data = {
            "name": "test-suite",
            "description": "A test suite",
            "providers": [
                {
                    "name": "test-provider",
                    "base_url": "https://api.test.com/v1",
                    "api_key": "key123",
                    "models": ["model-a"],
                }
            ],
            "tests": [
                {
                    "name": "test-1",
                    "prompt": "Hello",
                }
            ],
        }
        suite = PromptTestSuite.from_dict(data)
        assert suite.name == "test-suite"
        assert len(suite.providers) == 1
        assert len(suite.tests) == 1


class TestEnvVarResolution:
    """Test environment variable resolution."""

    def test_resolve_existing_env_var(self, monkeypatch):
        monkeypatch.setenv("TEST_VAR", "hello")
        result = _resolve_env_var("${TEST_VAR}")
        assert result == "hello"

    def test_resolve_missing_env_var(self):
        result = _resolve_env_var("${NONEXISTENT_VAR_XYZ}")
        assert result == "${NONEXISTENT_VAR_XYZ}"

    def test_resolve_mixed_string(self, monkeypatch):
        monkeypatch.setenv("HOST", "api.example.com")
        result = _resolve_env_var("https://${HOST}/v1")
        assert result == "https://api.example.com/v1"

    def test_resolve_non_string(self):
        assert _resolve_env_var(42) == 42
        assert _resolve_env_var(None) is None


class TestCostCalculation:
    """Test cost calculation logic."""

    def test_known_model_cost(self):
        from llm_prompt_tester.runner import PromptTestRunner, PromptTestSuite

        suite = PromptTestSuite(name="t", description="t", providers=[], tests=[])
        runner = PromptTestRunner(suite=suite)

        # GPT-5.5: $15/M input, $45/M output
        cost = runner._calculate_cost("gpt-5.5", 1000, 500)
        expected = (1000 * 15.0 + 500 * 45.0) / 1_000_000
        assert abs(cost - expected) < 0.0001

    def test_unknown_model_cost(self):
        from llm_prompt_tester.runner import PromptTestRunner, PromptTestSuite

        suite = PromptTestSuite(name="t", description="t", providers=[], tests=[])
        runner = PromptTestRunner(suite=suite)

        cost = runner._calculate_cost("unknown-model-xyz", 1000, 500)
        assert cost == 0.0

    def test_partial_model_match(self):
        from llm_prompt_tester.runner import PromptTestRunner, PromptTestSuite

        suite = PromptTestSuite(name="t", description="t", providers=[], tests=[])
        runner = PromptTestRunner(suite=suite)

        # Should match "claude-4.7" via partial match
        cost = runner._calculate_cost("claude-4.7-custom", 1000, 500)
        assert cost > 0.0


class TestReportGeneration:
    """Test report generation."""

    def test_json_report(self):
        from llm_prompt_tester.report import ReportFormat, generate_report
        from llm_prompt_tester.runner import TestResult

        results = [
            TestResult(
                test_name="test-1",
                provider="xidao",
                model="gpt-5.5",
                response="Paris",
                score=1.0,
                latency_ms=200,
                cost=0.001,
                input_tokens=10,
                output_tokens=5,
            )
        ]
        report = generate_report(results, format=ReportFormat.JSON)
        data = json.loads(report)
        assert data["summary"]["total"] == 1
        assert data["summary"]["passed"] == 1

    def test_markdown_report(self):
        from llm_prompt_tester.report import ReportFormat, generate_report
        from llm_prompt_tester.runner import TestResult

        results = [
            TestResult(
                test_name="test-1",
                provider="xidao",
                model="gpt-5.5",
                response="Hello",
                score=0.9,
                latency_ms=150,
                cost=0.002,
                input_tokens=20,
                output_tokens=10,
            )
        ]
        report = generate_report(results, format=ReportFormat.MARKDOWN)
        assert "# LLM Prompt Test Results" in report
        assert "xidao" in report
        assert "gpt-5.5" in report

    def test_junit_report(self):
        from llm_prompt_tester.report import ReportFormat, generate_report
        from llm_prompt_tester.runner import TestResult

        results = [
            TestResult(
                test_name="test-1",
                provider="xidao",
                model="gpt-5.5",
                response="Hello",
                score=0.9,
                latency_ms=150,
                cost=0.002,
            )
        ]
        report = generate_report(results, format=ReportFormat.JUNIT)
        assert '<?xml version="1.0"' in report
        assert "tests=\"1\"" in report


class TestSuiteFromYaml:
    """Test loading suites from YAML files."""

    def test_load_example_suite(self):
        suite_path = Path(__file__).parent.parent / "examples" / "basic.yaml"
        if suite_path.exists():
            suite = PromptTestSuite.from_yaml(suite_path)
            assert suite.name == "Basic Prompt Comparison"
            assert len(suite.providers) > 0
            assert len(suite.tests) > 0
            assert len(suite.tests[0].evaluation.criteria) > 0
