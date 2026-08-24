# ADR-009: Candidate Mutation Promotion Gate ($S_{candidate} \ge S_{baseline}$)

## Status
Accepted

## Context
When Agent C (Optimization Agent) proposes catalog and policy improvements based on failure corpus analysis, applying untested mutations directly to production catalogs risks catastrophic conversion regressions.

## Decision
All proposed optimizations must undergo the Candidate Promotion Gate:
1. Run baseline benchmark suite on current catalog state $\to S_{baseline}$.
2. Deploy proposed optimizations to an isolated candidate branch.
3. Re-run the identical 100-scenario benchmark suite on candidate $\to S_{candidate}$.
4. If $S_{candidate} \ge S_{baseline}$: Automatically promote and merge optimizations into active merchant catalog.
5. If $S_{candidate} < S_{baseline}$: Reject candidate, log `REJECTED_REGRESSION`, and rollback.

## Consequences
- Guaranteed monotonicity: conversion performance never degrades from automated optimizations.
- Verifiable proof of improvement for merchant stakeholders.
