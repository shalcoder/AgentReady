# ADR-001: Modular Monolith Architecture vs Microservices

## Status
Accepted

## Context
AgentReady requires sub-millisecond data coordination across catalog search, real-time inventory reservation, policy evaluation, 12-stage governance checks, and payment execution. Distributed microservices introduce network latency, distributed transaction failure modes (2PC / saga overhead), and non-zero hosting costs.

## Decision
Adopt a Modular Monolith architecture within a single FastAPI application. Boundaries between modules (`catalog`, `inventory`, `policy`, `governance`, `payment`, `audit`) are enforced strictly at the Python package level with explicit domain interfaces and dependency injection.

## Consequences
- Zero inter-service network hops and zero distributed lock overhead.
- Single database transaction guarantees atomicity between inventory reservation, order creation, and audit recording.
- Extremely low cost: runs entirely within a single small container or local machine.
