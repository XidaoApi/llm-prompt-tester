"""CLI entry point for llm-prompt-tester."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .report import ReportFormat, generate_report
from .runner import run_suite
from .suite import PromptTestSuite


def main(argv: list[str] | None = None) -> int:
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        prog="llm-prompt-test",
        description="Test and compare LLM prompts across multiple providers",
    )
    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # Run command
    run_parser = subparsers.add_parser("run", help="Run a test suite")
    run_parser.add_argument("suite", help="Path to YAML test suite file")
    run_parser.add_argument(
        "--providers", nargs="*", help="Filter to specific providers"
    )
    run_parser.add_argument(
        "--tests", nargs="*", help="Filter to specific test names"
    )
    run_parser.add_argument(
        "--threshold", type=float, default=0.0, help="Minimum quality threshold"
    )
    run_parser.add_argument(
        "--format",
        choices=["terminal", "markdown", "html", "json", "junit"],
        default="terminal",
        help="Output format",
    )
    run_parser.add_argument("--output", help="Output file path")
    run_parser.add_argument("--judge-model", help="LLM model for quality scoring")
    run_parser.add_argument("--judge-url", help="Base URL for judge model")
    run_parser.add_argument("--judge-key", help="API key for judge model")

    # Compare command
    compare_parser = subparsers.add_parser(
        "compare", help="Compare two run results"
    )
    compare_parser.add_argument("run_a", help="First run JSON file")
    compare_parser.add_argument("run_b", help="Second run JSON file")

    # Models command
    models_parser = subparsers.add_parser(
        "models", help="List known model pricing"
    )
    models_parser.add_argument("--provider", help="Filter by provider name")

    args = parser.parse_args(argv)

    if args.command == "run":
        return _run_command(args)
    elif args.command == "compare":
        return _compare_command(args)
    elif args.command == "models":
        return _models_command(args)
    else:
        parser.print_help()
        return 1


def _run_command(args: argparse.Namespace) -> int:
    """Execute the run command."""
    suite_path = Path(args.suite)
    if not suite_path.exists():
        print(f"Error: Suite file not found: {suite_path}", file=sys.stderr)
        return 1

    suite = PromptTestSuite.from_yaml(suite_path)
    print(f"Loaded suite: {suite.name}")
    print(f"  Providers: {len(suite.providers)}")
    print(f"  Tests: {len(suite.tests)}")
    print()

    results = run_suite(
        suite=suite,
        providers=args.providers,
        tests=args.tests,
        threshold=args.threshold,
        judge_model=args.judge_model,
        judge_base_url=args.judge_url,
        judge_api_key=args.judge_key,
    )

    format = ReportFormat(args.format)
    report = generate_report(results, format=format, output=args.output)

    if args.format == "terminal" or not args.output:
        print(report)

    # Exit with failure if any tests below threshold
    if args.threshold > 0:
        failed = [
            r for r in results
            if r.score < args.threshold and not r.error
        ]
        if failed:
            print(
                f"\n❌ {len(failed)} tests below threshold ({args.threshold})",
                file=sys.stderr,
            )
            return 1

    # Exit with failure if any errors
    errors = [r for r in results if r.error]
    if errors:
        print(f"\n❌ {len(errors)} tests had errors", file=sys.stderr)
        return 1

    return 0


def _compare_command(args: argparse.Namespace) -> int:
    """Compare two run result files."""
    try:
        with open(args.run_a) as f:
            run_a = json.load(f)
        with open(args.run_b) as f:
            run_b = json.load(f)
    except FileNotFoundError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1

    results_a = {r["test_name"] + r["provider"] + r["model"]: r for r in run_a["results"]}
    results_b = {r["test_name"] + r["provider"] + r["model"]: r for r in run_b["results"]}

    print("=" * 80)
    print("  COMPARISON: Run A vs Run B")
    print("=" * 80)
    print(f"  Run A: {args.run_a}")
    print(f"  Run B: {args.run_b}")
    print()

    for key in sorted(set(results_a.keys()) | set(results_b.keys())):
        a = results_a.get(key)
        b = results_b.get(key)
        if a and b:
            score_diff = b.get("score", 0) - a.get("score", 0)
            latency_diff = b.get("latency_ms", 0) - a.get("latency_ms", 0)
            cost_diff = b.get("cost", 0) - a.get("cost", 0)
            arrow = "↑" if score_diff > 0 else "↓" if score_diff < 0 else "="
            print(
                f"  {a['test_name']:30} {a['provider']}/{a['model']:20} "
                f"score: {a.get('score', 0):.2f} → {b.get('score', 0):.2f} {arrow} "
                f"latency: {a.get('latency_ms', 0)} → {b.get('latency_ms', 0)}ms"
            )

    return 0


def _models_command(args: argparse.Namespace) -> int:
    """List known model pricing."""
    from .runner import MODEL_PRICING

    print("Known model pricing (per 1M tokens):")
    print(f"{'Model':30} {'Input':>10} {'Output':>10}")
    print("-" * 52)

    for model, (input_price, output_price) in sorted(MODEL_PRICING.items()):
        if args.provider:
            if args.provider.lower() not in model.lower():
                # Check provider-specific prefixes
                provider_map = {
                    "openai": ["gpt", "o3", "o4"],
                    "anthropic": ["claude"],
                    "google": ["gemini"],
                    "deepseek": ["deepseek"],
                    "mistral": ["mistral", "codestral"],
                    "qwen": ["qwen", "qwq"],
                    "xiaomi": ["mimo"],
                    "kimi": ["kimi"],
                    "xai": ["grok"],
                }
                prefixes = provider_map.get(args.provider.lower(), [])
                if not any(model.startswith(p) for p in prefixes):
                    continue

        print(f"  {model:28} ${input_price:>8.2f}  ${output_price:>8.2f}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
