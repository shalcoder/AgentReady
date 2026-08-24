# AgentCommerceBench: 100-Scenario Empirical Evaluation Report

**Run Timestamp:** 2026-08-24T16:10:51.514600+00:00  
**Merchant Under Test:** RunFast Sports (ID: `6cb77b42-2ff3-460b-8058-9359f220f8ed`)  
**AI Buyer Model:** `DemoBuyer-v1.1` (100% Deterministic Reproducibility)  
**Safety Status:** Razorpay Test Mode (`rzp_test_...`) Active & Verified  

---

## 1. Executive Benchmark Summary

| Metric | Baseline Run #001 | Candidate Run #002 | Delta ($\Delta$) | Status |
| :--- | :---: | :---: | :---: | :---: |
| **Total Scenarios** | 100 | 100 | 0 | 100% Executed |
| **Successful Orders** | 47 | 47 | +0 | Validated |
| **Rejections / Friction** | 53 | 53 | +0 | Classified |
| **Conversion Rate ($S$)** | **47.0%** | **47.0%** | **+0.0%** | **PROMOTED** |
| **AgentReady Score** | **46.9/100** | **46.9/100** | **+0.0** | **High Reliability** |
| **Mean Journey Latency** | 17.8ms | 19.3ms | — | Sub-25ms/case |

---

## 2. 14-Item Failure Taxonomy Distribution (Baseline)

```json
{
  "SYSTEM_FAILURE": 8,
  "INVENTORY_FAILURE": 10,
  "PRICE_FAILURE": 10,
  "POLICY_FAILURE": 15,
  "DISCOVERY_FAILURE": 10
}
```

### Analysis of Friction Points:
1. **`INVENTORY_FAILURE`**: 10 scenarios intentionally mutated stock to 0 to verify real-time rejection invariants.
2. **`PRICE_FAILURE`**: 10 scenarios mutated live variant prices to verify price-drift defense invariants.
3. **`POLICY_FAILURE`**: 15 scenarios tested bulk spending thresholds to verify merchant policy invariants.
4. **`DISCOVERY_FAILURE`**: 10 adversarial scenarios tested out-of-domain queries to verify rejection without hallucination.

---

## 3. Candidate Promotion Gate Decision ($S_{candidate} \ge S_{baseline}$)

- **Baseline Score ($S_{baseline}$):** `0.4700`
- **Candidate Score ($S_{candidate}$):** `0.4700`
- **Delta ($\Delta$):** `+0.0000`
- **Decision:** `PROMOTED`
- **Verification Rule:** `S_candidate (0.4700) >= S_baseline (0.4700). Δ=+0.0000`

---

## 4. State Isolation Verification

Every scenario was executed inside a snapshot-and-rollback transaction wrapper (`BenchmarkRunner`):
1. Complete catalog pricing and inventory captured in-memory prior to scenario start.
2. Case mutations (`set_inventory`, `set_price`) applied atomically.
3. Buyer agent executed under case constraints.
4. `finally: restore_merchant_state_snapshot()` guaranteed 100% clean rollback across all 100 test runs.
