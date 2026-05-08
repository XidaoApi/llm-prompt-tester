"""Generate comparison reports from test results."""

from __future__ import annotations

import json
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any

from .runner import TestResult


class ReportFormat(Enum):
    """Supported report output formats."""

    TERMINAL = "terminal"
    MARKDOWN = "markdown"
    HTML = "html"
    JSON = "json"
    JUNIT = "junit"


def generate_report(
    results: list[TestResult],
    format: ReportFormat = ReportFormat.TERMINAL,
    output: str | Path | None = None,
) -> str:
    """Generate a report from test results."""
    if format == ReportFormat.TERMINAL:
        report = _terminal_report(results)
    elif format == ReportFormat.MARKDOWN:
        report = _markdown_report(results)
    elif format == ReportFormat.HTML:
        report = _html_report(results)
    elif format == ReportFormat.JSON:
        report = _json_report(results)
    elif format == ReportFormat.JUNIT:
        report = _junit_report(results)
    else:
        raise ValueError(f"Unknown format: {format}")

    if output:
        Path(output).write_text(report)

    return report


def _terminal_report(results: list[TestResult]) -> str:
    """Generate a terminal-friendly report."""
    lines = []
    lines.append("=" * 80)
    lines.append("  LLM PROMPT TEST RESULTS")
    lines.append("=" * 80)

    # Group by test name
    by_test: dict[str, list[TestResult]] = {}
    for r in results:
        by_test.setdefault(r.test_name, []).append(r)

    total_cost = 0.0
    total_passed = 0
    total_failed = 0

    for test_name, test_results in by_test.items():
        lines.append(f"\n📝 {test_name}")
        lines.append("-" * 60)

        for r in sorted(test_results, key=lambda x: x.score, reverse=True):
            status = "✅" if r.passed else "❌"
            if r.error:
                lines.append(
                    f"  {status} {r.provider}/{r.model}: ERROR — {r.error}"
                )
                total_failed += 1
            else:
                lines.append(
                    f"  {status} {r.provider}/{r.model}: "
                    f"score={r.score:.2f}  latency={r.latency_ms}ms  "
                    f"cost=${r.cost:.6f}  tokens={r.input_tokens}+{r.output_tokens}"
                )
                if r.criteria_scores:
                    for name, score in r.criteria_scores.items():
                        lines.append(f"       {name}: {score:.2f}")
                total_cost += r.cost
                if r.passed:
                    total_passed += 1
                else:
                    total_failed += 1

    lines.append("\n" + "=" * 80)
    lines.append(f"  SUMMARY: {total_passed} passed, {total_failed} failed")
    lines.append(f"  TOTAL COST: ${total_cost:.6f}")
    lines.append("=" * 80)

    return "\n".join(lines)


def _markdown_report(results: list[TestResult]) -> str:
    """Generate a Markdown report."""
    lines = []
    lines.append("# LLM Prompt Test Results\n")

    # Summary table
    lines.append("## Summary\n")
    lines.append("| Provider | Model | Score | Latency | Cost | Status |")
    lines.append("|----------|-------|-------|---------|------|--------|")

    for r in sorted(results, key=lambda x: (x.provider, x.model, x.test_name)):
        status = "✅" if r.passed else "❌"
        if r.error:
            lines.append(
                f"| {r.provider} | {r.model} | — | {r.latency_ms}ms | — | ❌ Error |"
            )
        else:
            lines.append(
                f"| {r.provider} | {r.model} | {r.score:.2f} | "
                f"{r.latency_ms}ms | ${r.cost:.6f} | {status} |"
            )

    # Detailed results
    lines.append("\n## Detailed Results\n")
    by_test: dict[str, list[TestResult]] = {}
    for r in results:
        by_test.setdefault(r.test_name, []).append(r)

    for test_name, test_results in by_test.items():
        lines.append(f"### {test_name}\n")
        for r in test_results:
            lines.append(f"**{r.provider}/{r.model}** — Score: {r.score:.2f}\n")
            if r.error:
                lines.append(f"Error: {r.error}\n")
            else:
                lines.append(f"Response:\n```\n{r.response[:500]}\n```\n")

    # Cost analysis
    lines.append("## Cost Analysis\n")
    total_cost = sum(r.cost for r in results if not r.error)
    lines.append(f"Total cost: ${total_cost:.6f}\n")
    lines.append("| Provider | Model | Cost | Tokens |")
    lines.append("|----------|-------|------|--------|")
    for r in sorted(results, key=lambda x: x.cost, reverse=True):
        if not r.error:
            lines.append(
                f"| {r.provider} | {r.model} | ${r.cost:.6f} | "
                f"{r.input_tokens}+{r.output_tokens} |"
            )

    return "\n".join(lines)


def _html_report(results: list[TestResult]) -> str:
    """Generate an HTML report."""
    rows = []
    for r in results:
        status = "✅ Pass" if r.passed else "❌ Fail"
        if r.error:
            status = f"❌ Error"
            rows.append(
                f"<tr><td>{r.provider}</td><td>{r.model}</td>"
                f"<td>{r.test_name}</td><td>—</td><td>{r.latency_ms}ms</td>"
                f"<td>—</td><td>{status}: {r.error}</td></tr>"
            )
        else:
            rows.append(
                f"<tr><td>{r.provider}</td><td>{r.model}</td>"
                f"<td>{r.test_name}</td><td>{r.score:.2f}</td>"
                f"<td>{r.latency_ms}ms</td><td>${r.cost:.6f}</td>"
                f"<td>{status}</td></tr>"
            )

    total_cost = sum(r.cost for r in results if not r.error)
    passed = sum(1 for r in results if r.passed)

    return f"""<!DOCTYPE html>
<html>
<head><title>LLM Prompt Test Results</title>
<style>
body {{ font-family: -apple-system, sans-serif; max-width: 1200px; margin: 0 auto; padding: 20px; }}
table {{ border-collapse: collapse; width: 100%; }}
th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
th {{ background: #f5f5f5; }}
.summary {{ display: flex; gap: 20px; margin: 20px 0; }}
.card {{ padding: 15px; border-radius: 8px; background: #f9f9f9; flex: 1; text-align: center; }}
</style></head>
<body>
<h1>🧪 LLM Prompt Test Results</h1>
<div class="summary">
<div class="card"><h3>{passed}/{len(results)}</h3><p>Tests Passed</p></div>
<div class="card"><h3>${total_cost:.6f}</h3><p>Total Cost</p></div>
<div class="card"><h3>{len(set(r.provider for r in results))}</h3><p>Providers</p></div>
</div>
<table>
<tr><th>Provider</th><th>Model</th><th>Test</th><th>Score</th><th>Latency</th><th>Cost</th><th>Status</th></tr>
{"".join(rows)}
</table>
</body></html>"""


def _json_report(results: list[TestResult]) -> str:
    """Generate a JSON report."""
    data = {
        "results": [
            {
                "test_name": r.test_name,
                "provider": r.provider,
                "model": r.model,
                "score": r.score,
                "latency_ms": r.latency_ms,
                "ttft_ms": r.ttft_ms,
                "input_tokens": r.input_tokens,
                "output_tokens": r.output_tokens,
                "cost": r.cost,
                "passed": r.passed,
                "criteria_scores": r.criteria_scores,
                "error": r.error,
                "response": r.response[:1000],
            }
            for r in results
        ],
        "summary": {
            "total": len(results),
            "passed": sum(1 for r in results if r.passed),
            "failed": sum(1 for r in results if not r.passed),
            "total_cost": sum(r.cost for r in results if not r.error),
        },
    }
    return json.dumps(data, indent=2)


def _junit_report(results: list[TestResult]) -> str:
    """Generate a JUnit XML report for CI/CD integration."""
    test_cases = []
    for r in results:
        if r.error:
            test_cases.append(
                f'    <testcase name="{r.test_name} @ {r.provider}/{r.model}" '
                f'time="{r.latency_ms / 1000:.3f}">'
                f'\n      <failure message="{_xml_escape(r.error)}"/>'
                f"\n    </testcase>"
            )
        elif not r.passed:
            test_cases.append(
                f'    <testcase name="{r.test_name} @ {r.provider}/{r.model}" '
                f'time="{r.latency_ms / 1000:.3f}">'
                f'\n      <failure message="Score {r.score:.2f} below threshold"/>'
                f"\n    </testcase>"
            )
        else:
            test_cases.append(
                f'    <testcase name="{r.test_name} @ {r.provider}/{r.model}" '
                f'time="{r.latency_ms / 1000:.3f}"/>'
            )

    failures = sum(1 for r in results if not r.passed)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<testsuites>
  <testsuite name="LLM Prompt Tests" tests="{len(results)}" failures="{failures}">
{chr(10).join(test_cases)}
  </testsuite>
</testsuites>"""


def _xml_escape(s: str) -> str:
    """Escape special XML characters."""
    return (
        s.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&apos;")
    )
