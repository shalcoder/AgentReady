# ADR-002: Zero-Cost AI Abstraction & Multi-Provider Strategy

## Status
Accepted

## Context
AI-Commerce agents must be evaluated without prohibitive API costs or vendor lock-in. Different runtime environments require different AI execution strategies: local development and offline benchmarks use Ollama or deterministic rule-based simulation, while cloud deployments may optionally leverage managed LLMs.

## Decision
Implement a uniform `AIProvider` abstraction with three distinct engines:
1. `OllamaProvider`: Local open-weight models (e.g. `qwen2.5:14b`) running at zero API cost.
2. `GeminiProvider`: Structured JSON generation using Google Gemini structured outputs.
3. `DemoBuyerProvider`: 100% deterministic rule-based buyer engine guaranteeing zero API costs and bit-for-bit test repeatability.

The fallback chain automatically degrades to `DemoBuyerProvider` upon LLM timeout or unresolvable schema violations.

## Consequences
- Guaranteed zero dollar cost for continuous CI/CD and benchmark execution.
- Deterministic reproducibility for automated evaluation.
- Pluggable model upgrades without changing governance or payment infrastructure.
