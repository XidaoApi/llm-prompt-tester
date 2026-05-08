"""LLM Prompt Tester — Test and compare prompts across multiple providers."""

__version__ = "1.0.0"

from .suite import PromptTestSuite, TestCase, EvaluationCriteria
from .runner import run_suite, TestResult
from .report import generate_report, ReportFormat

__all__ = [
    "PromptTestSuite",
    "TestCase",
    "EvaluationCriteria",
    "run_suite",
    "TestResult",
    "generate_report",
    "ReportFormat",
]
