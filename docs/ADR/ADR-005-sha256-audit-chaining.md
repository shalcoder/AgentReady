# ADR-005: Tamper-Evident SHA-256 Hash Chaining for Financial Audit Trail

## Status
Accepted

## Context
Financial compliance and security require an immutable, verifiable record of all decisions, state transitions, and authorization grants.

## Decision
All financial events and journey decisions are recorded in an append-only `audit_events` table where each row calculates a cryptographic SHA-256 hash:
`event_hash = SHA256(event_id + event_type + canonical_payload_json + timestamp + previous_hash)`

The chain begins with a known genesis hash `GENESIS_0000000000000000000000000000000000000000000000000000000000000000`.
A verification utility `verify_audit_chain` traverses the entire event chain to detect any data tampering or deleted rows.

## Consequences
- Immediate detection of any unauthorized modification to order amounts, approvals, or payment states.
- High trust for merchants reviewing autonomous AI actions.
