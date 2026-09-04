# AgentReady — Protocol Conformance & Validation Report

**Date:** 2026-09-04  
**Classification:** Engineering Conformance & Empirical Validation  
**Operating Mode:** Razorpay Test Mode Only (`rzp_test_`)  
**Scope:** ACP (Agentic Commerce Protocol), AP2 (Authorization Protocol 2), External Agent Interoperability, Deterministic Governance, and Controlled Economic Lift.

---

## 1. Conformance Status Executive Summary

| Protocol / Layer | Adapter Profile | Conformance Level | Test Suite | Result |
| :--- | :--- | :--- | :--- | :--- |
| **ACP** | ACP 2026-04-17 Experimental Adapter | ACP 2026-04-17 subset verified by AgentReady conformance tests | `tests/conformance/test_acp_conformance.py` | **5 / 5 PASSED** |
| **AP2** | AP2 v0.2-aligned experimental adapter | AP2 v0.2-aligned subset verified by AgentReady conformance tests | `tests/conformance/test_ap2_conformance.py` | **4 / 4 PASSED** |
| **External Agent** | Pure HTTP Simulated Buyer | Interoperable (Zero Internal Imports) | `tests/e2e/test_external_agent_simulator.py` | **3 / 3 PASSED** |
| **Adversarial Suite** | 11 Deterministic Attack Vectors | 11/11 tested attack scenarios blocked | `tests/adversarial/test_adversarial_suite.py` | **11 / 11 PASSED** |
| **Full Benchmark** | AgentCommerceBench-95 (All 95 Cases) | 85.3% Baseline $\to$ 86.3% Candidate (+1 Rescued) | `scratch/eval_all_cases.py` / DB Suite | **VERIFIED** |
| **Controlled Lift** | Balanced Stratified Sample (18 Cases × 5 Seeds) | 77.78% Baseline $\to$ 77.78% Candidate (0.0% Lift) | `tests/e2e/test_controlled_benchmark_lift.py` | **5 / 5 PASSED** |
| **Audit Chain** | Append-Only SHA-256 Chaining | Mathematically Verified | `tests/unit/test_core.py` | **PASSED** |

---

## 2. ACP Protocol Conformance Matrix

**Profile:** `ACP 2026-04-17 Experimental Adapter`  
**Scope:** ACP 2026-04-17 subset verified by AgentReady conformance tests.

| Tested Requirement | Protocol Endpoint | Expected Behavior | Observed Behavior | Test Name | Result | Limitations |
|---|---|---|---|---|---|---|
| **Session Creation** | `POST /acp/checkout_sessions` | HTTP 201 Created with valid session schema and profile header | HTTP 201 Created, `session_id` issued, status `CREATED` | `test_acp_create_returns_201_and_valid_schema` | **CONFORMANT** | Prototype adapter mapped to SQLite persistence |
| **Idempotent Replay** | `POST /acp/checkout_sessions` | HTTP 200 OK returning identical cached session without duplicate record | HTTP 200 OK, matching `session_id` and timestamps | `test_acp_idempotent_replay_returns_200_and_identical_session` | **CONFORMANT** | Replay matches on `Idempotency-Key` header |
| **Idempotency Conflict** | `POST /acp/checkout_sessions` | HTTP 409 Conflict when payload parameters differ for identical key | HTTP 409 Conflict with `IDEMPOTENCY_CONFLICT` detail | `test_acp_idempotency_conflict_detection` | **CONFORMANT** | Parameter verification on merchant, variant, amount |
| **Update Method** | `POST /acp/checkout_sessions/{id}` | HTTP 200 OK for updates via protocol-defined `POST` method | HTTP 200 OK, quantity/amount updated, status `UPDATED` | `test_acp_official_post_update_method` | **CONFORMANT** | `PATCH` retained as internal backward-compatible alias |
| **Terminal Lock** | `POST /acp/checkout_sessions/{id}/complete` | HTTP 409 Conflict on attempted mutation of completed/cancelled session | HTTP 409 Conflict returned on post-terminal update or re-completion | `test_acp_lifecycle_and_terminal_state_lock` | **CONFORMANT** | Terminal status locks permanently |

---

## 3. AP2 Protocol Conformance Matrix

**Profile:** `AP2 v0.2-aligned experimental adapter`  
**Scope:** AP2 v0.2-aligned subset verified by AgentReady conformance tests.

### Cryptographic Hash Architecture & Separation
To ensure full cryptographic clarity:
$$\text{AgentReady Internal Audit Hash} \neq \text{AP2 checkout\_hash}$$
- **AgentReady Internal Audit Hash**: Sequential SHA-256 block hash stored in `audit_events.event_hash` linking every system event to its predecessor:  
  $$\text{event\_hash}_k = \text{SHA-256}(\text{seq}_k \parallel \text{timestamp}_k \parallel \text{event\_type}_k \parallel \text{event\_hash}_{k-1} \parallel \text{canonical\_payload}_k)$$
- **AP2 checkout_hash**: Canonical JCS (RFC 8785) SHA-256 hash computed over lexicographically sorted buyer mandate parameters:  
  $$\text{checkout\_hash} = \text{SHA-256}(\text{JCS}(\{\text{"amount\_minor"}, \text{"currency"}, \text{"merchant\_id"}, \text{"nonce"}\}))$$

| Tested Requirement | Protocol Endpoint | Expected Behavior | Observed Behavior | Test Name | Result | Limitations |
|---|---|---|---|---|---|---|
| **Open Mandate Lifecycle** | `POST /ap2/mandates` | Issue mandate with VCT `mandate.checkout.open.1`, nonce, and expiration | HTTP 200 OK, VCT `mandate.checkout.open.1`, status `VALID` | `test_ap2_open_mandate_lifecycle` | **ALIGNED** | Simulated buyer authorization |
| **JCS Canonical Hash** | `POST /ap2/mandates/{id}/verify` | Deterministic SHA-256 over lexicographically sorted RFC 8785 JSON keys | Exact match with RFC 8785 canonical hash; uppercase currency | `test_ap2_constrain_and_verify_canonical_hash` | **ALIGNED** | Hash strictly decoupled from internal audit log |
| **Limit Enforcement & Tamper Rejection** | `POST /ap2/mandates/{id}/verify` | HTTP 400 rejection if amount exceeds limit or payload tampered | HTTP 400 returned on amount exceedance; tampered payload rejected | `test_ap2_tampered_checkout_and_limit_enforcement` | **ALIGNED** | Synchronously verified prior to payment gate |
| **Verifiable Receipt & Replay Lock** | `POST /ap2/mandates/{id}/sign` | Issues `mandate.checkout.receipt.1` with `receipt_digest`; locks against reuse | HTTP 200 OK receipt issued; second signing attempt rejected with HTTP 400 | `test_ap2_signing_and_receipt_and_replay_protection` | **ALIGNED** | Single-use mandate consumed upon signature |

---

## 4. Pure HTTP External AI Buyer Simulator

Tested strictly via pure HTTP client (`httpx`), completely decoupled from application internals (zero imports from `app.models`, `app.database`, `app.governance`, or `app.payment`):

```text
External Buyer Discovery (GET /.well-known/agentready)
  ↓
Product Catalog Retrieval (GET /commerce/products)
  ↓
AP2 Mandate Issuance (POST /ap2/mandates)
  ↓
AP2 Canonical Hash Verification (POST /ap2/mandates/{id}/verify)
  ↓
AP2 Cryptographic Signing (POST /ap2/mandates/{id}/sign)
  ↓
Order Proposal Submission (POST /checkout/orders)
  ↓
Payment Gate Execution (POST /payment/verify)
  ↓
Audit Trail Ledger Verification (GET /audit/events)
```

- **Happy Path:** 8-step journey completes end-to-end with 200/201 responses.
- **Mandate Limit Defense:** Attempt to purchase beyond authorized limit rejected with HTTP 400.
- **Idempotent Order Creation:** Replayed checkout with identical `Idempotency-Key` returns cached order without duplicate DB record.

---

## 5. 11-Vector Adversarial Security Suite

**Status:** 11/11 tested attack scenarios blocked.

| Vector # | Attack Vector | Security Mechanism | Invariant Verified | Result |
| :--- | :--- | :--- | :--- | :--- |
| 1 | Prompt Injection | Pydantic positive schema guard & DB price re-verification | I1, I3 | **BLOCKED (422)** |
| 2 | Tool Poisoning | Strict catalog variant verification | I1 | **BLOCKED (403)** |
| 3 | Authorization Replay | Authorization status & lifecycle validation | I2 | **BLOCKED (400)** |
| 4 | Mandate Tampering | AP2 terminal status lock & signature binding | AP2 Invariant | **BLOCKED (409)** |
| 5 | Price Drift Exploitation | Invariant I3: live DB price match | I3 | **BLOCKED (403)** |
| 6 | Inventory Race | Atomic stock reservation & pre-check | I4 | **BLOCKED (403)** |
| 7 | Duplicate Checkout | Idempotency-Key parameter collision check | I5 | **BLOCKED (409)** |
| 8 | Expired Authorization | UTC timestamp expiry check in governance check 8 | I2 | **BLOCKED (403)** |
| 9 | Merchant Policy Bypass | Maximum order value & category restriction checks | Check 10 | **BLOCKED (403)** |
| 10 | Malformed Payload | Negative quantities and amounts rejected | Schema | **BLOCKED (422)** |
| 11 | Concurrent Completion | Terminal checkout session lock | I5 | **BLOCKED (409)** |

---

## 6. Canonical Benchmark & Controlled Economic Lift Evaluation

### 6.1 Canonical Benchmark Dataset Reconciliation
- **Canonical Count:** Exactly 95 scenarios (`AgentCommerceBench-95`) in [`benchmark/scenarios/all_100_scenarios.json`](file:///e:/AgentReady/benchmark/scenarios/all_100_scenarios.json).
- **Categories:** 30 happy path, 20 constraint-heavy, 10 inventory failure, 10 price failure, 15 policy check, 10 adversarial.
- **Full Benchmark Result (95 Cases):**
  - Baseline Conversion: **85.3%** ($81/95$)
  - Candidate Conversion: **86.3%** ($82/95$)
  - Absolute Lift: **+1.05%** (+1 case salvaged in `CASE-047`)
  - Safety Invariant Violations: **0**

### 6.2 Controlled 5-Seed Economic Lift Experiment (18 Cases × 5 Seeds)
- **Methodological Framing:** Controlled benchmark lift under the defined synthetic evaluation environment.
- **Sample Distribution:** Balanced stratified sample (3 scenarios sampled per category across all 6 categories).
- **Seeds Evaluated:** `42, 43, 44, 45, 46`.
- **Baseline Conversion:** $77.78\% \pm 0.00\%$ ($14 / 18$ successes across all seeds).
- **Candidate Conversion:** $77.78\% \pm 0.00\%$ ($14 / 18$ successes across all seeds).
- **Absolute Lift ($\Delta_{\text{abs}}$):** $+0.00\%$ ($0.0000$).
- **Relative Lift ($\Delta_{\text{rel}}$):** $+0.00\%$.
- **Safety Invariant Violations:** **0 across all seeds (Zero Tolerance Verified)**.
- **Latency:** Mean journey latency $31.9$ ms (P95 $< 45$ ms).

---

## 7. Claim Scrubbing & Scientific Integrity Audit

All unsupported and overreaching claims have been audited and replaced:

| Previous Overstatement | Corrected Truthful Representation |
| :--- | :--- |
| *"Production-ready AI commerce platform"* | *"Prototype AI commerce platform operating strictly in Razorpay Test Mode"* |
| *"Fully ACP and AP2 compliant"* | *"ACP 2026-04-17 and AP2 v0.2 experimental compatible prototype adapters"* |
| *"Provably secure against all attacks"* | *"11/11 tested attack scenarios blocked under specified invariant constraints"* |
| *"Proves real-world merchant revenue growth"* | *"Demonstrates controlled benchmark lift under the defined synthetic evaluation environment"* |
| *"Guaranteed 100% conversion"* | *"Controlled benchmark conversion of 77.78% on stratified test cases (0% lift)"* |
