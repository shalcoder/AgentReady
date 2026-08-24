# ADR-008: Idempotency Key Architecture & Unique Database Constraints

## Status
Accepted

## Context
Network retries, duplicate webhook deliveries, and concurrent agent calls risk double payments or duplicate order creation.

## Decision
- Every `Order` and `WebhookEvent` table enforces a database-level `UNIQUE` constraint on `idempotency_key` and `provider_event_id`.
- The Governance Engine check 11 (`IDEMPOTENCY`) queries the database for existing orders with the same idempotency key and returns `IDEMPOTENT_RETURN` with the existing order ID rather than creating a duplicate or throwing an uncaught error.
- The webhook receiver persists the event record *before* invoking business handlers to ensure atomic deduplication.

## Consequences
- Impossible to create duplicate orders or process duplicate webhook events.
- Resilient recovery across distributed network reconnects.
