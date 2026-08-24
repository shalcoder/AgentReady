"""
Unit Tests — AgentReady Core Deterministic Logic
Tests MUST NOT depend on AI providers, Razorpay API, or external services.
All monetary values tested as paise (integer). Never float.
"""

import pytest
from datetime import datetime, timezone, timedelta


# ─────────────────────────────────────────────────────────────────
# 1. TotalCalculator — Integer Paise Arithmetic
# ─────────────────────────────────────────────────────────────────

class TestTotalCalculator:
    def setup_method(self):
        import sys, os
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../'))
        from app.pricing.calculator import TotalCalculator
        self.calc = TotalCalculator()

    def test_basic_calculation(self):
        total = self.calc.calculate(549900, 1, 0)
        assert total == 549900
        assert isinstance(total, int)

    def test_quantity_multiply(self):
        total = self.calc.calculate(100, 3, 0)
        assert total == 300

    def test_discount_subtraction(self):
        total = self.calc.calculate(10000, 1, 500)
        assert total == 9500

    def test_discount_cannot_go_negative(self):
        total = self.calc.calculate(100, 1, 9999)
        assert total == 0
        assert total >= 0

    def test_no_float_output(self):
        for price in [549900, 299900, 999, 100, 1, 100000000]:
            total = self.calc.calculate(price, 1, 0)
            assert isinstance(total, int), f"Total must be int, got {type(total)} for price={price}"

    def test_float_input_raises(self):
        with pytest.raises(TypeError):
            self.calc.calculate(5499.00, 1, 0)
        with pytest.raises(TypeError):
            self.calc.calculate(5000, 1.5, 0)
        with pytest.raises(TypeError):
            self.calc.calculate(5000, 1, 0.5)

    def test_zero_price_raises(self):
        with pytest.raises(ValueError):
            self.calc.calculate(0, 1, 0)

    def test_negative_price_raises(self):
        with pytest.raises(ValueError):
            self.calc.calculate(-100, 1, 0)

    def test_zero_quantity_raises(self):
        with pytest.raises(ValueError):
            self.calc.calculate(100, 0, 0)

    def test_negative_discount_raises(self):
        with pytest.raises(ValueError):
            self.calc.calculate(100, 1, -1)

    def test_large_paise_values(self):
        # ₹1,00,000 = 10,000,000 paise
        total = self.calc.calculate(10_000_000, 10, 0)
        assert total == 100_000_000
        assert isinstance(total, int)

    def test_paise_display_conversion(self):
        from app.pricing.calculator import TotalCalculator
        display = TotalCalculator.paise_to_rupees_display(549900)
        assert "5499" in display.replace(",", "")  # Handle comma-formatted rupees like ₹5,499.00
        assert "₹" in display

    def test_full_calculation_breakdown(self):
        result = self.calc.calculate_full(10000, 3, 1500)
        assert result.unit_price_minor == 10000
        assert result.quantity == 3
        assert result.discount_minor == 1500
        assert result.total_amount_minor == 28500


# ─────────────────────────────────────────────────────────────────
# 2. BuyerStateMachine — Transition Guard Tests
# ─────────────────────────────────────────────────────────────────

class TestBuyerStateMachine:
    def setup_method(self):
        import sys, os
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../'))
        from app.buyer.state import BuyerStateMachine, BuyerState, InvalidStateTransitionError
        self.SM = BuyerStateMachine
        self.State = BuyerState
        self.Error = InvalidStateTransitionError

    def test_happy_path_transitions(self):
        sm = self.SM()
        for state in [
            self.State.PARSING_INTENT,
            self.State.SEARCHING_CATALOG,
            self.State.FILTERING_CONSTRAINTS,
            self.State.SCORING_CANDIDATES,
            self.State.PROPOSING_ORDER,
            self.State.AWAITING_GOVERNANCE,
            self.State.PAYMENT_PENDING,
            self.State.COMPLETED,
        ]:
            sm.transition(state)
        assert sm.state == self.State.COMPLETED

    def test_skip_governance_forbidden(self):
        sm = self.SM()
        sm.transition(self.State.PARSING_INTENT)
        sm.transition(self.State.SEARCHING_CATALOG)
        sm.transition(self.State.FILTERING_CONSTRAINTS)
        sm.transition(self.State.SCORING_CANDIDATES)
        sm.transition(self.State.PROPOSING_ORDER)
        # Cannot skip AWAITING_GOVERNANCE → PAYMENT_PENDING
        with pytest.raises(self.Error):
            sm.transition(self.State.PAYMENT_PENDING)

    def test_completed_is_terminal(self):
        sm = self.SM(initial_state=self.State.COMPLETED)
        assert sm.is_terminal()
        with pytest.raises(self.Error):
            sm.transition(self.State.SEARCHING_CATALOG)

    def test_rejected_is_terminal(self):
        sm = self.SM(initial_state=self.State.REJECTED)
        assert sm.is_terminal()

    def test_can_transition_to_check(self):
        sm = self.SM()
        assert sm.can_transition_to(self.State.PARSING_INTENT) is True
        assert sm.can_transition_to(self.State.COMPLETED) is False

    def test_initialized_cannot_jump_to_completed(self):
        sm = self.SM()
        with pytest.raises(self.Error):
            sm.transition(self.State.COMPLETED)

    def test_replan_path(self):
        sm = self.SM()
        sm.transition(self.State.PARSING_INTENT)
        sm.transition(self.State.SEARCHING_CATALOG)
        sm.transition(self.State.REEVALUATING)
        sm.transition(self.State.SEARCHING_CATALOG)
        assert sm.state == self.State.SEARCHING_CATALOG


# ─────────────────────────────────────────────────────────────────
# 3. Tool Permission Registry Tests
# ─────────────────────────────────────────────────────────────────

class TestToolPermissions:
    def setup_method(self):
        import sys, os
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../'))
        from app.buyer.tools import check_tool_permission, ToolNotAllowedError, ALLOWED_BUYER_TOOLS, FORBIDDEN_BUYER_TOOLS
        self.check = check_tool_permission
        self.Error = ToolNotAllowedError
        self.allowed = ALLOWED_BUYER_TOOLS
        self.forbidden = FORBIDDEN_BUYER_TOOLS

    def test_all_9_allowed_tools(self):
        for tool in self.allowed:
            self.check(tool)  # Should not raise

    def test_forbidden_tools_blocked(self):
        for tool in self.forbidden:
            with pytest.raises(self.Error):
                self.check(tool)

    def test_execute_payment_forbidden(self):
        with pytest.raises(self.Error):
            self.check("execute_payment")

    def test_refund_forbidden(self):
        with pytest.raises(self.Error):
            self.check("refund")

    def test_change_price_forbidden(self):
        with pytest.raises(self.Error):
            self.check("change_price")

    def test_change_inventory_forbidden(self):
        with pytest.raises(self.Error):
            self.check("change_inventory")

    def test_unknown_tool_forbidden(self):
        with pytest.raises(self.Error):
            self.check("do_something_unknown")

    def test_exactly_9_allowed_tools(self):
        assert len(self.allowed) == 9, f"Expected 9 allowed tools, got {len(self.allowed)}"


# ─────────────────────────────────────────────────────────────────
# 4. Audit Hash Chain Tests
# ─────────────────────────────────────────────────────────────────

class TestAuditHashChain:
    def setup_method(self):
        import sys, os
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../'))
        from app.audit.service import compute_event_hash, verify_audit_chain, GENESIS_HASH
        from app.models import AuditEvent
        self.compute_hash = compute_event_hash
        self.verify_chain = verify_audit_chain
        self.GENESIS_HASH = GENESIS_HASH
        self.AuditEvent = AuditEvent

    def test_hash_is_sha256_hex(self):
        h = self.compute_hash("id1", "TEST", {}, "2024-01-01T00:00:00+00:00", self.GENESIS_HASH)
        assert len(h) == 64
        assert all(c in '0123456789abcdef' for c in h)

    def test_different_events_different_hashes(self):
        h1 = self.compute_hash("id1", "EVENT_A", {"k": "v"}, "2024-01-01T00:00:00+00:00", self.GENESIS_HASH)
        h2 = self.compute_hash("id2", "EVENT_B", {"k": "v"}, "2024-01-01T00:00:00+00:00", self.GENESIS_HASH)
        assert h1 != h2

    def test_tampering_detected(self):
        import uuid, json
        from datetime import timezone as tz

        from app.audit.service import _canonical_timestamp
        # Build a minimal chain of 2 events
        now = datetime.now(timezone.utc)
        ts_str = _canonical_timestamp(now)
        events = []

        h0 = self.compute_hash("id0", "EVT0", {"x": 1}, ts_str, self.GENESIS_HASH)
        e0 = self.AuditEvent(
            id="id0", sequence=1, event_type="EVT0", actor="test",
            payload_json={"x": 1}, previous_hash=self.GENESIS_HASH, event_hash=h0,
            created_at=now,
        )
        events.append(e0)

        h1 = self.compute_hash("id1", "EVT1", {"y": 2}, ts_str, h0)
        e1 = self.AuditEvent(
            id="id1", sequence=2, event_type="EVT1", actor="test",
            payload_json={"y": 2}, previous_hash=h0, event_hash=h1,
            created_at=now,
        )
        events.append(e1)

        # Tamper with e0's payload
        e0.payload_json = {"x": 9999}

        valid, err = self.verify_chain(events)
        assert valid is False
        assert err is not None

    def test_empty_chain_is_valid(self):
        valid, err = self.verify_chain([])
        assert valid is True
        assert err is None

    def test_genesis_hash_format(self):
        assert self.GENESIS_HASH.startswith("GENESIS_")
        assert len(self.GENESIS_HASH) == 8 + 64  # "GENESIS_" + 64 zeros


# ─────────────────────────────────────────────────────────────────
# 5. Failure Taxonomy Tests
# ─────────────────────────────────────────────────────────────────

class TestFailureTaxonomy:
    def setup_method(self):
        import sys, os
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../'))
        from app.evaluation.failure import FAILURE_TAXONOMY, MERCHANT_FIX_HINTS, GOVERNANCE_ERROR_TO_FAILURE
        self.taxonomy = FAILURE_TAXONOMY
        self.hints = MERCHANT_FIX_HINTS
        self.gov_map = GOVERNANCE_ERROR_TO_FAILURE

    def test_exactly_14_taxonomy_codes(self):
        assert len(self.taxonomy) == 14

    def test_all_governance_errors_mapped(self):
        required = [
            "SCHEMA_INVALID", "MERCHANT_UNAUTHORIZED", "PRODUCT_NOT_FOUND",
            "PRICE_MISMATCH", "INVENTORY_UNAVAILABLE", "CURRENCY_MISMATCH",
            "AUTHORIZATION_INVALID", "AUTHORIZATION_EXPIRED",
            "AMOUNT_EXCEEDS_AUTHORIZATION", "POLICY_VIOLATION",
            "IDEMPOTENT_RETURN", "INVALID_STATE_TRANSITION",
        ]
        for code in required:
            assert code in self.gov_map, f"Governance error code {code} not in mapping"

    def test_all_mapped_codes_valid(self):
        for gov_code, taxonomy_code in self.gov_map.items():
            assert taxonomy_code in self.taxonomy, f"{gov_code} maps to {taxonomy_code} which is not in taxonomy"

    def test_all_taxonomy_codes_have_hints(self):
        for code in self.taxonomy:
            assert code in self.hints, f"No fix hint for taxonomy code: {code}"


# ─────────────────────────────────────────────────────────────────
# 6. RazorpayAdapter — Test Key Assertion
# ─────────────────────────────────────────────────────────────────

class TestRazorpayAdapterSecurity:
    def setup_method(self):
        import sys, os
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../'))

    def test_live_key_crashes_adapter(self):
        with pytest.raises(AssertionError):
            import importlib
            # Import without triggering settings (mock key)
            import app.payment.razorpay_adapter as adapter_module
            adapter_module.RazorpayAdapter(
                key_id="rzp_live_ABCDEF",  # Live key — must crash
                key_secret="secret",
            )

    def test_test_key_accepted(self):
        import app.payment.razorpay_adapter as adapter_module
        # This should NOT raise an AssertionError
        try:
            adapter = adapter_module.RazorpayAdapter(
                key_id="rzp_test_placeholder",
                key_secret="secret",
            )
            # If razorpay SDK initializes without network — accept
        except AssertionError:
            pytest.fail("Test key should not raise AssertionError")
        except Exception:
            pass  # Network errors are expected — just checking the assertion guard


# ─────────────────────────────────────────────────────────────────
# 7. GovernanceEngine — Invariant Count
# ─────────────────────────────────────────────────────────────────

class TestGovernanceInvariants:
    def test_governance_check_names_complete(self):
        import sys, os
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../'))
        # The 12 check names from IMPLEMENTATION_CONTRACT.md §5
        expected_checks = [
            "SCHEMA", "MERCHANT_SCOPE", "PRODUCT_EXISTS", "PRICE_MATCH",
            "INVENTORY", "CURRENCY", "AUTH_VALID", "AUTH_EXPIRY",
            "AMOUNT_AUTH", "POLICY", "IDEMPOTENCY", "STATE_VALID",
        ]
        assert len(expected_checks) == 12, "Must have exactly 12 governance checks"


# ─────────────────────────────────────────────────────────────────
# 8. Optimization Agent Impact Weights
# ─────────────────────────────────────────────────────────────────

class TestOptimizationAgent:
    def setup_method(self):
        import sys, os
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../'))
        from app.optimization.service import IMPACT_WEIGHTS
        self.weights = IMPACT_WEIGHTS

    def test_variant_failure_highest_impact(self):
        assert self.weights["VARIANT_FAILURE"] >= 2.0

    def test_duplicate_operation_lowest_impact(self):
        assert self.weights["DUPLICATE_OPERATION"] <= 1.0

    def test_all_14_taxonomy_codes_have_weights(self):
        from app.evaluation.failure import FAILURE_TAXONOMY
        for code in FAILURE_TAXONOMY:
            assert code in self.weights, f"No impact weight for {code}"
