# ADR-004: Pure Integer Minor Unit Arithmetic (Paise)

## Status
Accepted

## Context
Floating point representations (`0.1 + 0.2 != 0.3`) introduce precision drift in currency calculations, leading to reconciliation discrepancies and security vulnerabilities.

## Decision
All monetary values across the database (`BIGINT`), domain logic (`int`), API contracts, and Razorpay integrations are represented strictly in integer minor units (paise for INR: 1 INR = 100 paise).
Floating point types are strictly forbidden in price calculation routines (`TotalCalculator`).

## Consequences
- Zero floating-point arithmetic errors.
- Bit-for-bit exact matching between catalog prices, proposals, policy limits, and Razorpay orders.
- Integer arithmetic is natively supported by 64-bit SQL `BIGINT`.
