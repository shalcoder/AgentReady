"""
Audit Module — Tamper-Evident SHA-256 Hash-Chained Audit Trail.

INVARIANT I7: Every financial state transition creates an audit event.
Events are append-only and hash-chained.
Tampering is detectable by chain verification.

Hash formula (IMPLEMENTATION_CONTRACT.md §7):
    event_hash = SHA256(event_id + event_type + payload_json + timestamp + previous_hash)

Genesis hash: GENESIS_0000000000000000000000000000000000000000000000000000000000000000
"""

import hashlib
import json
import logging
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditEvent, AuditSequence

logger = logging.getLogger(__name__)

# The first audit event uses this as previous_hash
GENESIS_HASH = "GENESIS_" + "0" * 64


def _canonical_timestamp(dt: datetime) -> str:
    """Normalize datetime to UTC second-level ISO format across all DB dialects."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def compute_event_hash(
    event_id: str,
    event_type: str,
    payload_json: dict,
    timestamp: str,
    previous_hash: str,
) -> str:
    """
    Compute SHA-256 hash of an audit event.
    Canonical JSON: sorted keys, no extra whitespace.
    """
    canonical_payload = json.dumps(payload_json, sort_keys=True, separators=(",", ":"), default=str)
    content = event_id + event_type + canonical_payload + timestamp + previous_hash
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def verify_audit_chain(events: list[AuditEvent]) -> tuple[bool, Optional[str]]:
    """
    Verify integrity of the entire audit chain.
    Returns (True, None) if valid, (False, error_message) if broken.

    Algorithm (IMPLEMENTATION_CONTRACT.md §7):
        For each event:
        - Check previous_hash matches previous event's event_hash (or GENESIS_HASH for first)
        - Recompute event_hash and verify it matches stored value
    """
    for i, current in enumerate(events):
        expected_prev_hash = GENESIS_HASH if i == 0 else events[i - 1].event_hash

        if current.previous_hash != expected_prev_hash:
            return False, f"Broken link at event {current.id} (step {i})"

        # Recompute hash to detect content tampering
        ts_str = _canonical_timestamp(current.created_at) if isinstance(current.created_at, datetime) else str(current.created_at)
        calculated_hash = compute_event_hash(
            event_id=current.id,
            event_type=current.event_type,
            payload_json=current.payload_json or {},
            timestamp=ts_str,
            previous_hash=current.previous_hash or "",
        )
        if current.event_hash != calculated_hash:
            return False, f"Tampered content at event {current.id} (step {i})"

    return True, None


class AuditService:
    """
    Manages the append-only tamper-evident audit trail.
    Every call to record() computes and stores a chained SHA-256 hash.
    """

    def __init__(self, db: AsyncSession):
        self.db = db

    async def _get_next_sequence(self) -> int:
        """Get and atomically increment the global audit sequence counter."""
        # Try to get existing sequence row
        result = await self.db.execute(select(AuditSequence).where(AuditSequence.id == 1))
        seq_row = result.scalar_one_or_none()
        if seq_row is None:
            # First time — create sequence row
            seq_row = AuditSequence(id=1, last_sequence=1)
            self.db.add(seq_row)
            await self.db.flush()
            return 1
        else:
            next_seq = seq_row.last_sequence + 1
            await self.db.execute(
                update(AuditSequence)
                .where(AuditSequence.id == 1)
                .values(last_sequence=next_seq)
            )
            return next_seq

    async def _get_last_event(self) -> Optional[AuditEvent]:
        """Get the most recent audit event by sequence number."""
        result = await self.db.execute(
            select(AuditEvent).order_by(AuditEvent.sequence.desc()).limit(1)
        )
        return result.scalar_one_or_none()

    async def record(
        self,
        event_type: str,
        actor: str,
        payload: dict,
        journey_id: Optional[str] = None,
        order_id: Optional[str] = None,
    ) -> AuditEvent:
        """
        Record a new audit event with SHA-256 hash chaining.

        Args:
            event_type: Event classification string (e.g., GOVERNANCE_APPROVED).
            actor: Who triggered this event (e.g., governance_engine, payment_gate).
            payload: Structured event data. Will be JSON-serialized with sorted keys.
            journey_id: Associated journey UUID.
            order_id: Associated order UUID.

        Returns:
            The persisted AuditEvent with computed hash.
        """
        import uuid as uuid_module
        event_id = str(uuid_module.uuid4())
        now = datetime.now(timezone.utc)
        timestamp_str = _canonical_timestamp(now)

        last_event = await self._get_last_event()
        previous_hash = last_event.event_hash if last_event else GENESIS_HASH
        sequence = await self._get_next_sequence()

        event_hash = compute_event_hash(
            event_id=event_id,
            event_type=event_type,
            payload_json=payload,
            timestamp=timestamp_str,
            previous_hash=previous_hash,
        )

        event = AuditEvent(
            id=event_id,
            journey_id=journey_id,
            order_id=order_id,
            sequence=sequence,
            event_type=event_type,
            actor=actor,
            payload_json=payload,
            previous_hash=previous_hash,
            event_hash=event_hash,
            created_at=now,
        )
        self.db.add(event)
        await self.db.flush()

        logger.info(
            "audit_record event_type=%s actor=%s journey_id=%s sequence=%d",
            event_type, actor, journey_id, sequence
        )
        return event

    async def verify_chain(self) -> tuple[bool, Optional[str]]:
        """
        Verify integrity of the complete audit chain.
        Returns (True, None) or (False, error_description).
        """
        result = await self.db.execute(
            select(AuditEvent).order_by(AuditEvent.sequence.asc())
        )
        events = list(result.scalars().all())
        return verify_audit_chain(events)

    async def get_events_for_journey(self, journey_id: str) -> list[AuditEvent]:
        """Return all audit events for a journey, ordered by sequence."""
        result = await self.db.execute(
            select(AuditEvent)
            .where(AuditEvent.journey_id == journey_id)
            .order_by(AuditEvent.sequence.asc())
        )
        return list(result.scalars().all())

    async def get_all_events(self, limit: int = 500, offset: int = 0) -> list[AuditEvent]:
        """Return all audit events ordered by sequence (for chain display)."""
        result = await self.db.execute(
            select(AuditEvent)
            .order_by(AuditEvent.sequence.asc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())
