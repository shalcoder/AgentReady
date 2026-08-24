# ADR-006: Hard Separation Between AI Proposal & Deterministic Execution

## Status
Accepted

## Context
LLMs are probabilistic by nature and prone to hallucinations, prompt injections, and invalid numerical inferences. Allowing LLMs direct access to execute payments or modify database states introduces critical security and financial failure modes.

## Decision
Enforce a hard architectural boundary:
- **AI Agent Layer**: Produces structured `OrderProposal` data objects using only read-only search/inspect tools (`ALLOWED_BUYER_TOOLS`). All tool outputs are validated through Pydantic schemas.
- **Deterministic Governance & Payment Gate Layer**: Autonomous deterministic software executing 12 rigid invariant checks and the 14-step payment gate sequence.
- Tools like `execute_payment`, `refund`, `change_price`, `change_inventory` are strictly excluded from the AI tool registry and blocked by permissions.

## Consequences
- AI agents cannot hallucinate payments or manipulate pricing/inventory.
- Financial execution is 100% deterministic, auditable, and repeatable.
