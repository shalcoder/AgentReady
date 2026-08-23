"""
Buyer Agent State Machine & Buyer Schemas.
Per IMPLEMENTATION_CONTRACT.md §4 and Spec 4.1.

State Transitions:
  INITIALIZED → PARSING_INTENT → SEARCHING_CATALOG → FILTERING_CONSTRAINTS
  → SCORING_CANDIDATES → PROPOSING_ORDER → AWAITING_GOVERNANCE
  → PAYMENT_PENDING → COMPLETED
  OR → REEVALUATING (max 3 replans) → REJECTED / ABORTED

Circuit Breaker Limits (cannot be overridden by LLM):
  MAX_AGENT_STEPS = 12
  MAX_TOOL_CALLS = 20
  MAX_REPLANS = 3
  MAX_STEP_TIMEOUT = 15.0s
"""

from enum import Enum
from typing import Optional
from pydantic import BaseModel


# ─────────────────────────────────────────────────────────────────
# Buyer Schemas
# ─────────────────────────────────────────────────────────────────

class BuyerConstraints(BaseModel):
    """Hard and soft constraints for a buyer journey."""
    budget_max: Optional[int] = None     # Minor units (paise)
    budget_min: Optional[int] = None     # Minor units (paise)
    category: Optional[str] = None
    brand: Optional[str] = None
    color: Optional[str] = None
    size: Optional[str] = None
    max_delivery_days: Optional[int] = None
    returnable: Optional[bool] = None
    quantity: int = 1
    extra: dict = {}


class BuyerIntent(BaseModel):
    """Buyer's purchasing intent — input to the buyer agent."""
    goal: str                             # e.g. 'buy_running_shoes'
    constraints: BuyerConstraints


class BuyerArchetype(str, Enum):
    BUDGET_MAXIMIZER = "budget_maximizer"
    CONSTRAINT_HEAVY = "constraint_heavy"
    ENTERPRISE = "enterprise"
    PREFERENCE = "preference"
    REORDER = "reorder"


# ─────────────────────────────────────────────────────────────────
# State Machine
# ─────────────────────────────────────────────────────────────────

class BuyerState(str, Enum):
    INITIALIZED = "INITIALIZED"
    PARSING_INTENT = "PARSING_INTENT"
    SEARCHING_CATALOG = "SEARCHING_CATALOG"
    FILTERING_CONSTRAINTS = "FILTERING_CONSTRAINTS"
    SCORING_CANDIDATES = "SCORING_CANDIDATES"
    PROPOSING_ORDER = "PROPOSING_ORDER"
    AWAITING_GOVERNANCE = "AWAITING_GOVERNANCE"
    PAYMENT_PENDING = "PAYMENT_PENDING"
    COMPLETED = "COMPLETED"
    REEVALUATING = "REEVALUATING"
    REJECTED = "REJECTED"
    ABORTED = "ABORTED"


# Allowed state transitions — any other transition raises InvalidStateTransitionError
ALLOWED_TRANSITIONS: dict[BuyerState, set[BuyerState]] = {
    BuyerState.INITIALIZED: {BuyerState.PARSING_INTENT},
    BuyerState.PARSING_INTENT: {BuyerState.SEARCHING_CATALOG, BuyerState.ABORTED},
    BuyerState.SEARCHING_CATALOG: {BuyerState.FILTERING_CONSTRAINTS, BuyerState.REEVALUATING, BuyerState.ABORTED},
    BuyerState.FILTERING_CONSTRAINTS: {BuyerState.SCORING_CANDIDATES, BuyerState.REEVALUATING, BuyerState.ABORTED},
    BuyerState.SCORING_CANDIDATES: {BuyerState.PROPOSING_ORDER, BuyerState.REEVALUATING, BuyerState.ABORTED},
    BuyerState.PROPOSING_ORDER: {BuyerState.AWAITING_GOVERNANCE, BuyerState.REEVALUATING, BuyerState.ABORTED},
    BuyerState.AWAITING_GOVERNANCE: {BuyerState.PAYMENT_PENDING, BuyerState.REEVALUATING, BuyerState.REJECTED},
    BuyerState.PAYMENT_PENDING: {BuyerState.COMPLETED, BuyerState.REJECTED, BuyerState.ABORTED},
    BuyerState.REEVALUATING: {BuyerState.SEARCHING_CATALOG, BuyerState.REJECTED, BuyerState.ABORTED},
    BuyerState.COMPLETED: set(),   # Terminal state — no transitions
    BuyerState.REJECTED: set(),    # Terminal state
    BuyerState.ABORTED: set(),     # Terminal state
}


class InvalidStateTransitionError(Exception):
    def __init__(self, from_state: BuyerState, to_state: BuyerState):
        super().__init__(f"Invalid state transition: {from_state} → {to_state}")
        self.from_state = from_state
        self.to_state = to_state


class BuyerStateMachine:
    """
    Manages buyer journey state with explicit forbidden transitions.
    Journey cannot skip governance. Invalid states raise exceptions.
    This enforces ADR-006.
    """

    def __init__(self, initial_state: BuyerState = BuyerState.INITIALIZED):
        self.state = initial_state

    def transition(self, new_state: BuyerState) -> None:
        """
        Attempt a state transition.
        Raises InvalidStateTransitionError if transition is not allowed.
        """
        allowed = ALLOWED_TRANSITIONS.get(self.state, set())
        if new_state not in allowed:
            raise InvalidStateTransitionError(self.state, new_state)
        self.state = new_state

    def can_transition_to(self, new_state: BuyerState) -> bool:
        """Check if a transition is valid without performing it."""
        return new_state in ALLOWED_TRANSITIONS.get(self.state, set())

    def is_terminal(self) -> bool:
        """True if in a terminal state (COMPLETED, REJECTED, ABORTED)."""
        return self.state in {BuyerState.COMPLETED, BuyerState.REJECTED, BuyerState.ABORTED}
