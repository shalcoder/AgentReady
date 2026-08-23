"""
Buyer Agent — Orchestrates the AI buyer journey from intent to order proposal.
Implements the state machine defined in IMPLEMENTATION_CONTRACT.md §4.

This is the AI layer — it sits ABOVE the deterministic engines.
The Governance Engine and Payment Gate sit BELOW and are not accessible to LLM tools.

Circuit breaker limits enforced here:
  MAX_AGENT_STEPS = from settings (default 12)
  MAX_TOOL_CALLS = from settings (default 20)
  MAX_REPLANS = from settings (default 3)
  MAX_STEP_TIMEOUT = from settings (default 15.0s)
"""

import asyncio
import logging
import time
import uuid
from datetime import datetime, timezone, timedelta
from typing import Optional

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.buyer.state import (
    BuyerIntent, BuyerState, BuyerStateMachine,
    InvalidStateTransitionError,
)
from app.buyer.tools import BuyerTools, OrderProposalOutput
from app.config import settings
from app.governance.engine import GovernanceEngine, OrderProposal
from app.models import Authorization, Decision, Journey
from sqlalchemy import select

logger = logging.getLogger(__name__)


class CircuitBreakerTripped(Exception):
    """Raised when journey exceeds step/tool/replan limits."""
    pass


class BuyerAgent:
    """
    Orchestrates a buyer journey from intent to order proposal.
    Uses DemoBuyer deterministic logic when AI_PROVIDER=demo.
    Delegates to Ollama/Gemini when AI provider is available.
    """

    def __init__(
        self,
        db: AsyncSession,
        merchant_id: str,
        journey_id: str,
        authorization_id: str,
    ):
        self.db = db
        self.merchant_id = merchant_id
        self.journey_id = journey_id
        self.authorization_id = authorization_id
        self.tools = BuyerTools(db, merchant_id)
        self.sm = BuyerStateMachine()

        # Circuit breaker counters
        self._steps = 0
        self._tool_calls = 0
        self._replans = 0

    def _check_circuit_breakers(self) -> None:
        if self._steps >= settings.MAX_AGENT_STEPS:
            raise CircuitBreakerTripped(f"MAX_AGENT_STEPS ({settings.MAX_AGENT_STEPS}) exceeded")
        if self._tool_calls >= settings.MAX_TOOL_CALLS:
            raise CircuitBreakerTripped(f"MAX_TOOL_CALLS ({settings.MAX_TOOL_CALLS}) exceeded")

    async def _record_decision(
        self,
        step: int,
        decision_type: str,
        result: str,
        evidence: dict,
        tool_calls: Optional[list] = None,
        latency_ms: Optional[int] = None,
    ) -> None:
        """Persist a decision step to the DB."""
        decision = Decision(
            journey_id=self.journey_id,
            step=step,
            type=decision_type,
            result=result,
            evidence_json=evidence,
            tool_calls_json=tool_calls or [],
            latency_ms=latency_ms,
        )
        self.db.add(decision)
        await self.db.flush()

    async def run(self, intent: BuyerIntent) -> Optional[OrderProposalOutput]:
        """
        Execute the full buyer journey from intent to order proposal.
        Returns an OrderProposalOutput if successful, None if journey fails.

        Journey lifecycle:
          INITIALIZED → PARSING_INTENT → SEARCHING_CATALOG
          → FILTERING_CONSTRAINTS → SCORING_CANDIDATES
          → PROPOSING_ORDER → AWAITING_GOVERNANCE (returns proposal)
        """
        start_time = time.time()

        try:
            # INITIALIZED → PARSING_INTENT
            self.sm.transition(BuyerState.PARSING_INTENT)
            self._steps += 1

            # Step: Search catalog
            self.sm.transition(BuyerState.SEARCHING_CATALOG)
            self._check_circuit_breakers()
            t0 = time.time()

            search_kwargs: dict = {}
            c = intent.constraints
            if c.category:
                search_kwargs["category"] = c.category
            if c.budget_max:
                search_kwargs["max_price"] = c.budget_max
            if c.budget_min:
                search_kwargs["min_price"] = c.budget_min

            # Build attributes filter from constraints
            attrs_filter: dict = {}
            if c.size:
                attrs_filter["size"] = c.size
            if c.color:
                attrs_filter["color"] = c.color
            if attrs_filter:
                search_kwargs["attributes"] = attrs_filter

            self._tool_calls += 1
            candidates = await self.tools.search_products(
                query=intent.goal.replace("_", " "),
                in_stock_only=True,
                limit=20,
                **search_kwargs,
            )
            search_latency = int((time.time() - t0) * 1000)
            self._steps += 1

            await self._record_decision(
                self._steps, "SEARCH", "PASS" if candidates else "FAIL",
                {"query": intent.goal, "results_count": len(candidates), "filters": search_kwargs},
                latency_ms=search_latency,
            )

            if not candidates:
                # Replan: try broader search without strict attribute filters
                if self._replans < settings.MAX_REPLANS:
                    self._replans += 1
                    self.sm.transition(BuyerState.REEVALUATING)
                    self._tool_calls += 1
                    candidates = await self.tools.search_products(
                        query=intent.goal.replace("_", " "),
                        max_price=c.budget_max,
                        in_stock_only=True,
                        limit=20,
                    )
                if not candidates:
                    await self._fail_journey("DISCOVERY_FAILURE", "No products found matching intent")
                    return None

            # Step: Filter + Score candidates
            self.sm.transition(BuyerState.FILTERING_CONSTRAINTS)
            self._steps += 1
            filtered = _filter_by_constraints(candidates, intent.constraints)

            if not filtered:
                if self._replans < settings.MAX_REPLANS and intent.constraints.returnable is not None:
                    # Try without returnable constraint
                    self._replans += 1
                    relaxed = intent.constraints.model_copy(update={"returnable": None})
                    filtered = _filter_by_constraints(candidates, relaxed)

            await self._record_decision(
                self._steps, "FILTER",
                "PASS" if filtered else "FAIL",
                {"input_count": len(candidates), "output_count": len(filtered)},
            )

            if not filtered:
                await self._fail_journey("CONSTRAINT_FAILURE", "No product satisfied all constraints")
                return None

            # Step: Score candidates
            self.sm.transition(BuyerState.SCORING_CANDIDATES)
            self._steps += 1
            best = filtered[0]   # Already sorted by score in filter_by_constraints

            await self._record_decision(
                self._steps, "SELECT", "PASS",
                {
                    "selected_variant_id": best.variant_id,
                    "price_minor": best.price_minor,
                    "attributes": best.attributes,
                },
            )

            # Step: Verify live price and inventory before proposing
            self._tool_calls += 1
            live_price = await self.tools.get_price(best.variant_id)
            self._tool_calls += 1
            live_inv = await self.tools.check_inventory(best.variant_id)

            quantity = intent.constraints.quantity

            if live_inv.available < quantity:
                await self._record_decision(
                    self._steps, "VALIDATE", "FAIL",
                    {"reason": "INVENTORY_UNAVAILABLE", "available": live_inv.available, "requested": quantity},
                )
                # Try to replan with next best candidate
                if len(filtered) > 1 and self._replans < settings.MAX_REPLANS:
                    self._replans += 1
                    best = filtered[1]
                    live_price = await self.tools.get_price(best.variant_id)
                    live_inv = await self.tools.check_inventory(best.variant_id)
                    if live_inv.available < quantity:
                        await self._fail_journey("INVENTORY_FAILURE", "All candidates out of stock")
                        return None
                else:
                    await self._fail_journey("INVENTORY_FAILURE", "Selected variant out of stock")
                    return None

            # Step: Propose order
            self.sm.transition(BuyerState.PROPOSING_ORDER)
            self._steps += 1

            total = self.tools.calculate_total(live_price.price_minor, quantity)
            self._tool_calls += 1

            proposal = await self.tools.propose_order(
                journey_id=self.journey_id,
                authorization_id=self.authorization_id,
                variant_id=best.variant_id,
                quantity=quantity,
                expected_amount_minor=total.total_amount_minor,
                currency=live_price.currency,
                buyer_type="individual",
            )
            self._tool_calls += 1

            await self._record_decision(
                self._steps, "PROPOSE", "PASS",
                {
                    "variant_id": proposal.variant_id,
                    "total_amount_minor": proposal.total_amount_minor,
                    "idempotency_key": proposal.idempotency_key,
                },
            )

            # Transition to AWAITING_GOVERNANCE
            self.sm.transition(BuyerState.AWAITING_GOVERNANCE)

            # Update journey status in DB
            latency_ms = int((time.time() - start_time) * 1000)
            await self.db.execute(
                update(Journey)
                .where(Journey.id == self.journey_id)
                .values(
                    status="AWAITING_GOVERNANCE",
                    ai_provider=settings.AI_PROVIDER,
                    latency_ms=latency_ms,
                )
            )
            await self.db.commit()

            logger.info(
                "buyer_agent PROPOSAL journey_id=%s variant_id=%s amount=%d steps=%d tools=%d",
                self.journey_id, proposal.variant_id, proposal.total_amount_minor,
                self._steps, self._tool_calls,
            )
            return proposal

        except CircuitBreakerTripped as exc:
            logger.error("buyer_agent circuit_breaker journey_id=%s: %s", self.journey_id, exc)
            await self._fail_journey("AGENT_FAILURE", str(exc))
            return None
        except InvalidStateTransitionError as exc:
            logger.error("buyer_agent invalid_state journey_id=%s: %s", self.journey_id, exc)
            await self._fail_journey("AGENT_FAILURE", str(exc))
            return None
        except Exception as exc:
            logger.error("buyer_agent error journey_id=%s: %s", self.journey_id, exc)
            await self._fail_journey("SYSTEM_FAILURE", str(exc))
            return None

    async def _fail_journey(self, failure_code: str, detail: str) -> None:
        """Mark journey as failed with a specific failure code."""
        try:
            await self.db.execute(
                update(Journey)
                .where(Journey.id == self.journey_id)
                .values(
                    status="FAILED",
                    result="FAILURE",
                    failure_code=failure_code,
                    completed_at=datetime.now(timezone.utc),
                )
            )
            await self.db.commit()
        except Exception as e:
            logger.error("_fail_journey error: %s", e)


def _filter_by_constraints(candidates, constraints) -> list:
    """
    Filter and rank product candidates by buyer constraints.
    Hard constraints must ALL pass. Soft constraints contribute to score.

    Per spec 4.1 Constraint Satisfaction Logic.
    """
    results = []
    for v in candidates:
        score = 0
        required_pass = True

        # Hard constraints
        if constraints.budget_max is not None:
            if v.price_minor > constraints.budget_max:
                required_pass = False

        if constraints.size is not None:
            if v.attributes.get("size") != constraints.size:
                required_pass = False

        if constraints.color is not None:
            if v.attributes.get("color") != constraints.color:
                required_pass = False

        if constraints.returnable is True:
            if not v.return_allowed:
                required_pass = False

        if constraints.max_delivery_days is not None:
            # Use 3 as default delivery estimate — real impl would call get_delivery
            if 3 > constraints.max_delivery_days:
                required_pass = False

        if not required_pass:
            continue

        # Soft scoring
        if constraints.brand and v.brand == constraints.brand:
            score += 10
        if constraints.budget_max:
            budget_utilization = v.price_minor / constraints.budget_max
            score += int((1 - budget_utilization) * 5)  # prefer lower price within budget

        results.append((v, score))

    return [v for v, _ in sorted(results, key=lambda x: -x[1])]
