# LLM Prompt Tester

🧪 Test and compare LLM prompts across multiple providers — automated quality scoring, latency benchmarks, and cost analysis.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)
![Stars](https://img.shields.io/github/stars/XidaoApi/llm-prompt-tester?style=social)
![Last Commit](https://img.shields.io/github/last-commit/XidaoApi/llm-prompt-tester)
[![Release](https://img.shields.io/github/v/release/XidaoApi/llm-prompt-tester)](https://github.com/XidaoApi/llm-prompt-tester/releases)

## Why This Exists

When you're migrating between LLM providers or optimizing prompts, you need to know:
- Does the same prompt produce equivalent quality across providers?
- Which provider gives the best latency for your use case?
- What's the real cost difference between models?

This tool automates that comparison. Define test cases in YAML, run them across providers, and get a clear comparison report.

## Features

- **Multi-provider testing** — Run the same prompts against OpenAI, Anthropic, Google, DeepSeek, Mistral, and any OpenAI-compatible API
- **YAML-driven test suites** — Define prompts, expected behaviors, and evaluation criteria in simple YAML files
- **Automated quality scoring** — Use an LLM-as-judge to evaluate response quality on accuracy, relevance, format compliance, and safety
- **Latency benchmarks** — Measure TTFT (time to first token) and total response time per provider
- **Cost analysis** — Calculate per-test and total costs using 2026 pricing for 30+ models
- **Diff reports** — Side-by-side comparison of responses with highlighted differences
- **CI/CD integration** — Fail builds when quality drops below thresholds
- **Markdown/HTML reports** — Generate shareable comparison reports

## Quick Start

```bash
pip install llm-prompt-tester

# Or install from source
git clone https://github.com/XidaoApi/llm-prompt-tester.git
cd llm-prompt-tester
pip install -e .
```

### 1. Create a test suite

```yaml
# tests/basic.yaml
name: "Basic Prompt Comparison"
description: "Compare simple prompts across providers"

providers:
  - name: xidao
    base_url: https://api.global.xidao.online/v1
    api_key: ${XIDAO_API_KEY}
    models:
      - claude-4.7
      - gpt-5.5
      - deepseek-v4

  - name: openai
    base_url: https://api.openai.com/v1
    api_key: ${OPENAI_API_KEY}
    models:
      - gpt-5.5

tests:
  - name: "Simple factual question"
    prompt: "What is the capital of France?"
    expected_contains: ["Paris"]
    max_tokens: 100
    evaluation:
      criteria:
        - name: accuracy
          weight: 0.5
          description: "Answer is factually correct"
        - name: conciseness
          weight: 0.3
          description: "Answer is brief and to the point"
        - name: format
          weight: 0.2
          description: "Answer is well-formatted"

  - name: "Code generation"
    prompt: "Write a Python function to calculate fibonacci numbers up to n"
    expected_contains: ["def ", "fibonacci"]
    max_tokens: 500
    evaluation:
      criteria:
        - name: correctness
          weight: 0.6
          description: "Code is syntactically correct and functional"
        - name: efficiency
          weight: 0.2
          description: "Uses reasonable algorithm"
        - name: documentation
          weight: 0.2
          description: "Has docstring and comments"
```

### 2. Run the tests

```bash
# Run all tests
llm-prompt-test run tests/basic.yaml

# Run against specific providers
llm-prompt-test run tests/basic.yaml --providers xidao openai

# Run specific tests
llm-prompt-test run tests/basic.yaml --tests "Simple factual question"

# Generate HTML report
llm-prompt-test run tests/basic.yaml --format html --output report.html

# Set quality threshold (fail if below)
llm-prompt-test run tests/basic.yaml --threshold 0.7
```

### 3. View results

```bash
# Terminal output
llm-prompt-test run tests/basic.yaml --format terminal

# Compare last two runs
llm-prompt-test compare run-1.json run-2.json

# List available models from a provider
llm-prompt-test models --provider xidao
```

## Configuration

### Environment Variables

```bash
# Provider API keys
export XIDAO_API_KEY="your-xidao-key"
export OPENAI_API_KEY="your-openai-key"
export ANTHROPIC_API_KEY="your-anthropic-key"
export DEEPSEEK_API_KEY="your-deepseek-key"

# Optional: Judge model for quality scoring
export JUDGE_MODEL="claude-4.7"
export JUDGE_BASE_URL="https://api.global.xidao.online/v1"
```

### Provider Configuration

```yaml
# config.yaml
providers:
  xidao:
    base_url: https://api.global.xidao.online/v1
    api_key: ${XIDAO_API_KEY}
    rate_limit: 10  # requests per second
    timeout: 30     # seconds

  openai:
    base_url: https://api.openai.com/v1
    api_key: ${OPENAI_API_KEY}
    rate_limit: 20
    timeout: 30

  anthropic:
    base_url: https://api.anthropic.com/v1
    api_key: ${ANTHROPIC_API_KEY}
    rate_limit: 10
    timeout: 60
```

## Example: Comparing Providers for Customer Support

```yaml
name: "Customer Support Prompt Comparison"
description: "Test which provider handles support queries best"

providers:
  - name: xidao
    base_url: https://api.global.xidao.online/v1
    api_key: ${XIDAO_API_KEY}
    models: [claude-4.7, gpt-5.5, gemini-3.0-pro]

tests:
  - name: "Refund request"
    system: "You are a helpful customer support agent for an e-commerce company. Be empathetic and professional."
    prompt: "I ordered a laptop 3 days ago and it arrived with a cracked screen. I need a refund."
    evaluation:
      criteria:
        - name: empathy
          weight: 0.3
          description: "Shows understanding of customer frustration"
        - name: action_clarity
          weight: 0.4
          description: "Clearly explains next steps for refund"
        - name: policy_compliance
          weight: 0.3
          description: "Follows standard refund policies"

  - name: "Technical question"
    system: "You are a technical support specialist."
    prompt: "My WiFi keeps disconnecting every 10 minutes. I've tried restarting the router."
    evaluation:
      criteria:
        - name: diagnostic_depth
          weight: 0.5
          description: "Asks relevant follow-up questions"
        - name: solution_quality
          weight: 0.5
          description: "Provides actionable troubleshooting steps"
```

## CI/CD Integration

```yaml
# .github/workflows/llm-quality.yml
name: LLM Quality Gates
on: [push, pull_request]

jobs:
  test-prompts:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - run: pip install llm-prompt-tester
      - run: llm-prompt-test run tests/ --threshold 0.8 --format junit --output results.xml
        env:
          XIDAO_API_KEY: ${{ secrets.XIDAO_API_KEY }}
      - uses: dorny/test-reporter@v1
        if: always()
        with:
          name: LLM Quality Results
          path: results.xml
          reporter: java-junit
```

## Programmatic Usage

```python
from llm_prompt_tester import PromptTestSuite, run_suite

# Load suite from YAML
suite = PromptTestSuite.from_yaml("tests/basic.yaml")

# Run and get results
results = run_suite(
    suite,
    providers=["xidao", "openai"],
    threshold=0.7
)

# Access results
for result in results:
    print(f"{result.test_name} @ {result.provider}/{result.model}")
    print(f"  Score: {result.score:.2f}")
    print(f"  Latency: {result.latency_ms}ms")
    print(f"  Cost: ${result.cost:.6f}")
    print(f"  Response: {result.response[:100]}...")
```

## Related Projects

| Project | Description |
|---------|-------------|
| [llm-api-bench](https://github.com/XidaoApi/llm-api-bench) | Benchmark LLM providers on latency, throughput, cost, and quality |
| [llm-cost-calculator](https://github.com/XidaoApi/llm-cost-calculator) | Compare pricing across 50+ providers |
| [llm-output-checker-action](https://github.com/XidaoApi/llm-output-checker-action) | Validate LLM responses in CI/CD |
| [llm-failover-router-demo](https://github.com/XidaoApi/llm-failover-router-demo) | Production failover with circuit breakers |

## License

MIT — see [LICENSE](LICENSE) for details.
