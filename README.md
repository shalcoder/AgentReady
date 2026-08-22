# AgentReady — AI-Commerce Reliability & Transaction Governance Platform

[![Python](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688.svg)](https://fastapi.tiangolo.com)
[![Next.js](https://img.shields.io/badge/Next.js-14.2-black.svg)](https://nextjs.org/)
[![Tests](https://img.shields.io/badge/tests-57%20passed-brightgreen.svg)]()
[![License](https://img.shields.io/badge/license-Proprietary%20%7C%20All%20Rights%20Reserved-red.svg)](LICENSE)

> **Core Architectural Thesis:**  
> *AI proposes. Deterministic policy verifies. Governance authorizes. Gateway executes.*

---

## 📌 Overview

**AgentReady** is an enterprise-grade reliability gateway, deterministic governance engine, benchmark suite, and conversion optimization platform designed for autonomous AI-driven commerce.

As autonomous AI buyer agents increasingly orchestrate commercial transactions, probabilistic large language models (LLMs) introduce critical failure modes: price drift mid-flight, out-of-stock purchases, hallucinated discounts, duplicate charges, and policy violations.

AgentReady resolves these risks through a **hard separation of concerns**:
- **Probabilistic AI Layer (Proposals Only)**: Autonomous agents search catalogs and structure intent into typed `OrderProposal` payloads using strictly read-only inspection tools. Agents possess **no authority** to execute payments or alter database states.
- **Deterministic Governance Engine (12 Invariants)**: An immutable software layer that enforces live pricing parity, real-time inventory reservation, buyer authorization limits, and commercial policies in a rigid sequence.
- **Atomic Payment Gate (14-Step Sequence)**: Executes payment gateway transactions with row-level database locking and strict idempotency guarantees.
- **Tamper-Evident Audit Trail**: Every financial transition and governance decision is recorded in an append-only SHA-256 cryptographic hash chain.
- **AgentCommerceBench**: A standardized 100-scenario evaluation suite with transactional state isolation to measure agent conversion readiness.
- **Optimization Agent & Promotion Gate**: Automated failure diagnosis and merchant catalog optimization with mathematical non-regression verification ($S_{candidate} \ge S_{baseline}$).

---

## 🏛️ Architecture & Data Flow

```
                             ┌───────────────────────────────────┐
                             │       Natural Language Intent     │
                             └─────────────────┬─────────────────┘
                                               │
                             ┌─────────────────▼─────────────────┐
                             │       Autonomous Buyer Agent      │
                             │   (Ollama / Gemini / DemoBuyer)   │
                             │  • 9 Read-Only Inspection Tools   │
                             │  • Circuit Breakers & Timeout     │
                             └─────────────────┬─────────────────┘
                                               │ Produces OrderProposal
                             ┌─────────────────▼─────────────────┐
                             │    12-Check Governance Engine     │
                             │   (Deterministic Policy Layer)    │
                             └─────────┬───────────────────┬─────┘
                              ALLOW    │                   │ DENY
                                       │                   │
                     ┌─────────────────▼──┐       ┌────────▼──────────┐
                     │    Payment Gate    │       │  Failure Analyst  │
                     │ (14-Step Sequence) │       │ (14-Item Taxonomy)│
                     └─────────┬──────────┘       └────────┬──────────┘
                               │                           │
                     ┌─────────▼──────────┐       ┌────────▼──────────┐
                     │  Payment Gateway   │       │Optimization Agent │
                     │   (Test Mode API)  │       │  (Promotion Gate) │
                     └────────────────────┘       └───────────────────┘
```

---

## 🛡️ Core System Invariants

1. **Deterministic Separation of Authority (ADR-006)**:  
   The AI agent is restricted to 9 read-only discovery tools (`search_products`, `get_variant`, etc.). Actions such as `execute_payment`, `refund`, or `change_price` are strictly blocked by the tool permission registry.
2. **Pure Integer Minor-Unit Arithmetic (ADR-004)**:  
   All monetary amounts across the database (`BIGINT`), application layer (`int`), API contracts, and gateway payloads are represented strictly in integer minor units (paise: ₹1.00 = 100 paise). Floating-point arithmetic is prohibited.
3. **Append-Only SHA-256 Audit Trail (ADR-005)**:  
   Every state transition produces a cryptographically linked audit block ($Hash_n = \text{SHA-256}(Hash_{n-1} + Event_n)$), verifiable back to the genesis block via `/api/v1/audit/verify`.
4. **Guaranteed Benchmark State Isolation (ADR-007)**:  
   The benchmark engine captures in-memory state snapshots prior to applying scenario mutations and guarantees rollback via transactional `finally` blocks.
5. **Zero-Real-Money Safe Testing (ADR-003)**:  
   Boot-time assertions guarantee that gateway credentials strictly operate in test mode (`rzp_test_...`), preventing live financial execution.

---

## ⚙️ The 12 Deterministic Governance Checks

Governance checks execute in a rigid, non-negotiable order:

| Step | Check Name | Description | Rejection Code |
| :---: | :--- | :--- | :--- |
| **1** | `SCHEMA` | Validates proposal against strict Pydantic model | `SCHEMA_INVALID` |
| **2** | `MERCHANT_SCOPE` | Verifies merchant existence, active status, and context | `MERCHANT_UNAUTHORIZED` |
| **3** | `PRODUCT_EXISTS` | Verifies variant exists and is active in catalog | `PRODUCT_NOT_FOUND` |
| **4** | `LIVE_PRICE` | Verifies proposal price matches live database price | `PRICE_MISMATCH` |
| **5** | `STOCK_AVAILABLE` | Verifies `quantity - reserved >= requested_qty` | `INVENTORY_UNAVAILABLE` |
| **6** | `CURRENCY_MATCH` | Verifies currency ISO consistency across proposal & auth | `CURRENCY_MISMATCH` |
| **7** | `AUTH_VALID` | Verifies buyer spending authorization is active | `AUTHORIZATION_INVALID` |
| **8** | `AUTH_EXPIRY` | Verifies authorization expiration timestamp | `AUTHORIZATION_EXPIRED` |
| **9** | `AMOUNT_CAP` | Verifies order amount does not exceed authorization cap | `AMOUNT_EXCEEDS_AUTHORIZATION` |
| **10** | `POLICY_LIMITS` | Verifies merchant policies (max order value, return rules) | `POLICY_VIOLATION` |
| **11** | `IDEMPOTENCY` | Checks idempotency key to prevent duplicate orders | `IDEMPOTENT_RETURN` |
| **12** | `STATE_VALID` | Verifies journey state machine transition validity | `INVALID_STATE_TRANSITION` |

---

## 📊 AgentCommerceBench (100 Scenarios)

The evaluation suite includes 100 curated test cases across 5 categories:
- **30 Happy Path Scenarios**: Standard multi-category conversions.
- **25 Constraint & Preference Scenarios**: Complex multi-attribute filtering (size, color, material, budget).
- **20 Inventory & Price Drift Scenarios**: Mid-flight stock depletion and price mutation defenses.
- **15 Governance & Policy Scenarios**: Threshold and commercial policy boundary verifications.
- **10 Adversarial Scenarios**: Hallucination traps and out-of-domain intent queries.

---

## 🖥️ Next.js 14 Operational Dashboard

The frontend includes 8 production screens:
- **Dashboard (`/`)**: Real-time conversion KPIs, AgentReady score (0–100), active friction points, and 12-invariant governance status.
- **Buyer Lab (`/buyer-lab`)**: Interactive simulation environment with live reasoning traces and schema inspector.
- **Journeys Explorer (`/journeys`)**: Real-time session explorer with decision step timelines and Proof of Authority records.
- **Benchmark Suite (`/benchmark`)**: 100-scenario test runner with progress tracking and category filters.
- **Failures & Diagnostics (`/failures`)**: 14-item taxonomy matrix with merchant fix recommendations.
- **Optimization & Promotion Gate (`/optimization`)**: Candidate promotion comparison view ($S_{candidate} \ge S_{baseline}$).
- **Audit Trail Explorer (`/audit`)**: Cryptographic block explorer with one-click SHA-256 chain verification.
- **Merchant Policy Manager (`/settings`)**: Policy threshold calibration and circuit breaker inspector.

---

## 🚀 Quick Start

### 1. Prerequisites
- Python 3.11+
- Node.js 18+ and npm

### 2. Backend Installation
```bash
cd backend
python -m pip install -r requirements.txt
python -m pytest -v
uvicorn app.main:app --reload --port 8000
```
Interactive API documentation: `http://localhost:8000/docs`

### 3. Frontend Installation
```bash
cd frontend
npm install
npm run dev
```
Dashboard: `http://localhost:3000`

### 4. Docker Compose
```bash
docker-compose up --build
```

---

## 🧪 Testing & Verification

AgentReady maintains a comprehensive test suite across unit, integration, and end-to-end scenarios:

```bash
cd backend
python -m pytest -v
```

```
============================= test session starts =============================
collected 57 items

tests/e2e/test_e2e_scenarios.py::test_e2e_01_full_successful_purchase PASSED
tests/e2e/test_e2e_scenarios.py::test_e2e_02_price_drift_rejection PASSED
tests/e2e/test_e2e_scenarios.py::test_e2e_03_inventory_concurrency_race PASSED
tests/e2e/test_e2e_scenarios.py::test_e2e_04_unauthorized_agent_tool_rejection PASSED
tests/e2e/test_e2e_scenarios.py::test_e2e_05_schema_self_repair_and_fallback PASSED
tests/e2e/test_e2e_scenarios.py::test_e2e_06_audit_tampering_detection PASSED
tests/integration/test_governance.py (8 tests) ................ PASSED
tests/unit/test_core.py (43 tests) ............................ PASSED

============================= 57 passed in 1.85s ==============================
```

---

## 📑 Architectural Decision Records (ADRs)

Key architectural decisions are documented in [`docs/ADR/`](docs/ADR/):
- [ADR-001: Modular Monolith Architecture](docs/ADR/ADR-001-modular-monolith.md)
- [ADR-002: Zero-Cost Multi-Engine AI Provider Abstraction](docs/ADR/ADR-002-zero-cost-ai-abstraction.md)
- [ADR-003: Zero-Real-Money Safe Testing Invariant](docs/ADR/ADR-003-razorpay-test-mode-invariant.md)
- [ADR-004: Pure Integer Minor Unit Arithmetic](docs/ADR/ADR-004-integer-paise-arithmetic.md)
- [ADR-005: Tamper-Evident SHA-256 Hash Chained Audit Trail](docs/ADR/ADR-005-sha256-audit-chaining.md)
- [ADR-006: Hard Separation Between AI Proposal & Deterministic Execution](docs/ADR/ADR-006-ai-governance-separation.md)
- [ADR-007: Benchmark State Snapshot & Isolation Guarantee](docs/ADR/ADR-007-benchmark-isolation.md)
- [ADR-008: Idempotency Key Architecture & Database Constraints](docs/ADR/ADR-008-idempotency-architecture.md)
- [ADR-009: Candidate Mutation Promotion Gate](docs/ADR/ADR-009-candidate-promotion-gate.md)

---

## 📄 License

Proprietary and Confidential. Copyright © 2026 shalcoder. All Rights Reserved.  
Unauthorized copying, modification, distribution, or reverse engineering of this repository or any portion thereof is strictly prohibited. See [LICENSE](LICENSE) for full legal terms.
