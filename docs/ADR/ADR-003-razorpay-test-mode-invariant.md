# ADR-003: Zero-Real-Money Safety Invariant (Test Mode Assertion)

## Status
Accepted

## Context
AgentReady is designed for testing and hardening autonomous AI agents executing commercial transactions. Under no circumstances should real money ever be transferred.

## Decision
Enforce a crash-on-boot invariant in `app/config.py` and `RazorpayAdapter`:
- `RAZORPAY_KEY_ID` MUST begin with `rzp_test_`.
- If a production key (`rzp_live_...`) or non-test key is detected during settings initialization or adapter instantiation, the backend immediately logs a critical security alert and exits with code 1 (`sys.exit(1)`).

## Consequences
- Guaranteed zero real-money movement under any accidental configuration change.
- The AI buyer agent cannot accidentally trigger financial transactions in live environments.
