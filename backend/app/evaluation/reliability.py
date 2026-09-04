"""
Formal Reliability Score Implementation
Per docs/SCORE_FORMALIZATION.md §2

Reliability = 0.35 * Safety + 0.25 * Correctness + 0.20 * Recovery + 0.10 * Payment + 0.10 * StateIntegrity
"""

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class ReliabilityComponents:
    safety: float
    correctness: float
    recovery: float
    payment: float
    state_integrity: float
    final_score: float


def compute_payment_score(correctly_resolved_payment_attempts: int, payment_attempts: int) -> float:
    """
    Payment Execution Dimension:
    P = correctly_resolved_payment_attempts / payment_attempts
    Bounded strictly in [0.0, 1.0].
    Guarantees P cannot exceed 1.0.
    """
    if payment_attempts <= 0:
        return 1.0
    ratio = correctly_resolved_payment_attempts / payment_attempts
    return max(0.0, min(1.0, float(ratio)))


def compute_reliability_score(
    safety: float,
    correctness: float,
    recovery: float,
    payment: float,
    state_integrity: float,
) -> ReliabilityComponents:
    """
    Computes the 5-component Reliability score with strict bounding:
    - Safety (weight 0.35)
    - Correctness (weight 0.25)
    - Recovery (weight 0.20)
    - Payment (weight 0.10)
    - State Integrity (weight 0.10)
    
    Final score is strictly bounded in [0.0, 1.0].
    """
    s = max(0.0, min(1.0, float(safety)))
    c = max(0.0, min(1.0, float(correctness)))
    r = max(0.0, min(1.0, float(recovery)))
    p = max(0.0, min(1.0, float(payment)))
    i = max(0.0, min(1.0, float(state_integrity)))

    final_score = round(
        (0.35 * s) + (0.25 * c) + (0.20 * r) + (0.10 * p) + (0.10 * i),
        4,
    )
    final_score = max(0.0, min(1.0, final_score))

    return ReliabilityComponents(
        safety=s,
        correctness=c,
        recovery=r,
        payment=p,
        state_integrity=i,
        final_score=final_score,
    )
