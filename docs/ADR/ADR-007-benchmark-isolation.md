# ADR-007: Benchmark State Snapshot & Guaranteed Isolation

## Status
Accepted

## Context
Running 100 benchmark scenarios involving stock depletion mutations, price drift, and policy alterations must not contaminate subsequent benchmark cases or the live merchant catalog.

## Decision
The `BenchmarkRunner` executes every case inside a transactional snapshot-and-restore wrapper:
1. Capture in-memory snapshot of merchant inventory levels and variant prices.
2. Apply scenario-specific mutations.
3. Run the buyer agent journey and capture decision telemetry.
4. Execute `finally: restore_merchant_state_snapshot()` guaranteed rollback.

## Consequences
- 100% clean state for each test scenario.
- Deterministic, repeatable benchmark results regardless of execution order.
