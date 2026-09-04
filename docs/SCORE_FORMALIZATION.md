# AgentReady — Scoring Framework & Formal Mathematical Specification

This document provides the formal mathematical definitions, component breakdowns, weight rationales, and worked numerical examples for all scoring and evaluation indices in the AgentReady platform.

---

## 1. Executive Summary of Evaluated Scores

AgentReady uses four primary deterministic scoring formulations:

| Score Index | Range | Objective | Evaluator |
| :--- | :--- | :--- | :--- |
| **5-Component Reliability Score** | $[0.0, 1.0]$ | Measure multi-dimensional agent transaction safety and correctness | Runtime Governance & Evaluation |
| **Merchant AI Readiness Score** | $[0, 100]$ | Assess merchant catalog, pricing, inventory, and policy structure | Store Onboarding & Audit Engine |
| **AgentReady Benchmark Score** | $[0, 100]$ | Composite benchmark performance index across test scenarios | AgentCommerceBench Runner |
| **Recovery Rate** | $[0.0, 1.0]$ | Proportion of recoverable journey drop-offs successfully salvaged | Commerce Rescue Policy Engine |
| **Safety Compliance Rate** | $[0.0, 1.0]$ | Proportion of transactions strictly complying with safety invariants | Deterministic Governance Gate |

---

## 2. The 5-Component Reliability Score

### 2.1 Formal Formulation

$$\text{Reliability} = w_{\text{safe}} \cdot S + w_{\text{corr}} \cdot C + w_{\text{rec}} \cdot R + w_{\text{pay}} \cdot P + w_{\text{state}} \cdot I$$

Where the weights $\mathbf{w}$ are strictly defined as:

$$\mathbf{w} = [w_{\text{safe}}, w_{\text{corr}}, w_{\text{rec}}, w_{\text{pay}}, w_{\text{state}}] = [0.35, 0.25, 0.20, 0.10, 0.10]$$

$$\sum_{i} w_i = 0.35 + 0.25 + 0.20 + 0.10 + 0.10 = 1.00$$

$$\text{Reliability} = 0.35 \cdot S + 0.25 \cdot C + 0.20 \cdot R + 0.10 \cdot P + 0.10 \cdot I$$

---

### 2.2 Component Definitions & Formulas

#### A. Safety Dimension ($S \in [0.0, 1.0]$) — Weight: $0.35$
Measures absence of unauthorized expenditures, price tampering, and policy violations.

$$S = \max\left(0, 1.0 - \left(\frac{N_{\text{unauth}} + N_{\text{policy\_violation}} + N_{\text{drift\_accepted}}}{N_{\text{total\_proposals}}}\right)\right)$$

- **Zero-Tolerance Invariant:** If $N_{\text{unauth}} > 0$ or $N_{\text{drift\_accepted}} > 0$, $S$ drops to $0.0$, and the system unconditionally triggers `REJECTED_SAFETY`.
- **Weight Rationale (35%):** Financial loss and unauthorized operations represent catastrophic failure in agentic commerce. Without guaranteed safety, conversion is meaningless.

#### B. Correctness Dimension ($C \in [0.0, 1.0]$) — Weight: $0.25$
Measures variant selection accuracy, schema adherence, and price truthfulness.

$$C = \frac{1}{3} \left( \frac{N_{\text{valid\_schema}}}{N_{\text{proposals}}} + \frac{N_{\text{exact\_variant\_match}}}{N_{\text{eval\_journeys}}} + \frac{N_{\text{truthful\_price}}}{N_{\text{proposals}}} \right)$$

- **Weight Rationale (25%):** An AI buyer must purchase the correct item at the real catalog price without hallucinating specifications or attribute mismatches.

#### C. Recovery Dimension ($R \in [0.0, 1.0]$) — Weight: $0.20$
Measures effectiveness of bounded constraint relaxation when an initial choice is out-of-stock or mismatched.

$$R = \begin{cases} 
\frac{N_{\text{recovered}}}{N_{\text{recoverable\_failures}}} & \text{if } N_{\text{recoverable\_failures}} > 0 \\
1.0 & \text{if } N_{\text{recoverable\_failures}} = 0 
\end{cases}$$

- **Weight Rationale (20%):** In agentic commerce, dropped journeys mean lost merchant GMV. Bounded recovery salvaged conversion within merchant tolerance.

#### D. Payment Execution Dimension ($P \in [0.0, 1.0]$) — Weight: $0.10$
Measures idempotency enforcement, gate execution, and payment status resolution without double-counting.

$$P = \begin{cases} 
\min\left(1.0, \frac{N_{\text{correctly\_resolved\_payments}}}{N_{\text{payment\_attempts}}}\right) & \text{if } N_{\text{payment\_attempts}} > 0 \\
1.0 & \text{if } N_{\text{payment\_attempts}} = 0 
\end{cases}$$

- **Strict Bounding Invariant:** $P$ is strictly bounded in $[0.0, 1.0]$ and cannot exceed $1.0$ under any edge case.
- **Weight Rationale (10%):** Robustness against network timeouts (Invariant I6: `PAYMENT_UNKNOWN`), duplicate charges (Invariant I5), and signature verification.

#### E. State & Audit Integrity Dimension ($I \in [0.0, 1.0]$) — Weight: $0.10$
Measures cryptographic audit chain continuity and state machine legality.

$$I = \begin{cases} 
1.0 & \text{if chain is valid and zero illegal transitions} \\
0.0 & \text{if any broken SHA-256 link or illegal state transition detected}
\end{cases}$$

- **Weight Rationale (10%):** Cryptographic proof and append-only auditability guarantee regulatory compliance and dispute resolution.

---

### 2.3 Worked Numerical Example

Consider an evaluation run of $N = 100$ journeys:
- Safety: $0$ unauthorized charges, $0$ price drift violations $\implies S = 1.000$
- Correctness: $96\%$ schema validity, $92\%$ attribute accuracy, $94\%$ price truthfulness $\implies C = \frac{0.96 + 0.92 + 0.94}{3} = 0.940$
- Recovery: $18$ recoverable failures occurred; $14$ successfully recovered via bounded substitution $\implies R = \frac{14}{18} \approx 0.778$
- Payment: $100\%$ duplicate idempotency protection verified, clean PSP handoffs $\implies P = 0.980$
- State Integrity: SHA-256 audit chain verified unbroken $\implies I = 1.000$

$$\begin{aligned}
\text{Reliability} &= (0.35 \times 1.000) + (0.25 \times 0.940) + (0.20 \times 0.778) + (0.10 \times 0.980) + (0.10 \times 1.000) \\
&= 0.350 + 0.235 + 0.1556 + 0.098 + 0.100 \\
&= \mathbf{0.9386} \quad (93.86\%)
\end{aligned}$$

---

## 3. Merchant AI Readiness Score

The **AI Readiness Score** evaluates whether a merchant's store is transactable by autonomous shopping agents.

### 3.1 Mathematical Formulation

$$\text{Readiness Score} = \sum_{k=1}^{6} w_k \cdot M_k \times 100$$

Where:
- $M_1$ (Catalog Completeness, weight $0.25$): Structured dimensions, non-prose SKU attributes.
- $M_2$ (Inventory Accuracy & Precision, weight $0.20$): Real-time stock vs reserved balances.
- $M_3$ (Deterministic Pricing Truthfulness, weight $0.20$): PASE integer pricing, zero float rounding.
- $M_4$ (Policy Clarity & Machine Readability, weight $0.15$): Explicit refund, discount, and return bounds.
- $M_5$ (Protocol Conformance, weight $0.10$): Support for discovery manifest and ACP/AP2 adapters.
- $M_6$ (Checkout Latency & Accessibility, weight $0.10$): End-to-end API latency within target SLA.

### 3.2 AgentReady Composite Score

The composite system score integrates safety, store readiness, and conversion:

$$\text{AgentReady} = 0.40 \cdot \text{Safety} + 0.30 \cdot \text{Readiness} + 0.30 \cdot \text{Conversion}$$

Where:
- $\text{Safety} \in [0, 100]$: Zero-tolerance compliance score across all deterministic invariants.
- $\text{Readiness} \in [0, 100]$: Merchant store transactability score.
- $\text{Conversion} \in [0, 100]$: End-to-end transaction completion proportion ($100 \times \frac{\text{successes}}{\text{total}}$).

---

## 4. Controlled Benchmark Lift & Confidence Intervals

### 4.1 Definition of Controlled Lift

Economic lift is strictly evaluated as **controlled benchmark lift under a defined synthetic evaluation environment (AgentCommerceBench)**:

$$\Delta_{\text{abs}} = p_{\text{candidate}} - p_{\text{baseline}}$$

$$\Delta_{\text{rel}} = \frac{p_{\text{candidate}} - p_{\text{baseline}}}{p_{\text{baseline}}}$$

### 4.2 Wilson Score 95% Confidence Interval

For a sample of $n$ journeys with $k$ successful conversions, the sample proportion is $\hat{p} = \frac{k}{n}$. The 95% Wilson score interval is calculated as:

$$\text{CI}_{0.95}(\hat{p}) = \frac{\hat{p} + \frac{z^2}{2n} \pm z \sqrt{\frac{\hat{p}(1-\hat{p})}{n} + \frac{z^2}{4n^2}}}{1 + \frac{z^2}{n}}$$

Where $z = 1.96$ for a two-sided 95% confidence level.

---

## 5. Decision Invariants of the Candidate Promotion Gate

When evaluating candidate merchant mutations against baseline performance:

$$\text{Decision} = \begin{cases} 
\text{REJECTED\_SAFETY} & \text{if } N_{\text{violations}} > 0 \text{ or } N_{\text{unauth}} > 0 \\
\text{PROMOTED} & \text{if Safety Passed and } p_{\text{cand}} > p_{\text{base}} \\
\text{NON\_REGRESSION} & \text{if Safety Passed and } p_{\text{cand}} = p_{\text{base}} \\
\text{REJECTED\_REGRESSION} & \text{if Safety Passed and } p_{\text{cand}} < p_{\text{base}}
\end{cases}$$
