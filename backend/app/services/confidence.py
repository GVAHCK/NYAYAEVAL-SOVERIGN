"""3-layer confidence cascade and routing engine."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

import structlog

from app.models.decision import RoutingAction, Verdict

logger = structlog.get_logger(__name__)


class ConfidenceLevel(str, Enum):
    """Confidence band classification."""
    HIGH = "HIGH"   # >= 0.85
    MED = "MED"     # 0.60 – 0.84
    LOW = "LOW"     # < 0.60


@dataclass(frozen=True)
class ConfidenceResult:
    """3-layer confidence scores (all 0.0–1.0)."""
    l1_doc: float
    l2_extract: float
    l3_match: float


@dataclass(frozen=True)
class RoutingDecision:
    """Routing decision with reason and priority."""
    action: RoutingAction
    reason: str
    priority: int  # 1=urgent, 2=standard, 3=routine


class ConfidenceService:
    """3-layer confidence cascade with routing logic."""

    @staticmethod
    def band(score: float) -> ConfidenceLevel:
        """Classify a score into confidence band."""
        if score >= 0.85:
            return ConfidenceLevel.HIGH
        if score >= 0.60:
            return ConfidenceLevel.MED
        return ConfidenceLevel.LOW

    def route_decision(
        self,
        conf: ConfidenceResult,
        verdict: Verdict,
    ) -> RoutingDecision:
        """Route decision based on 3-layer confidence cascade."""
        l1 = self.band(conf.l1_doc)
        l2 = self.band(conf.l2_extract)
        l3 = self.band(conf.l3_match)

        logger.info(
            "confidence_routing",
            l1=l1.value,
            l2=l2.value,
            l3=l3.value,
            verdict=verdict.value,
        )

        # Rule 1: L1 LOW → always RESCAN_REQUEST (doc unreadable)
        if l1 == ConfidenceLevel.LOW:
            return RoutingDecision(
                action=RoutingAction.RESCAN_REQUEST,
                reason="Document quality too low (L1=LOW); rescan required",
                priority=1,
            )

        # Rule 2: All HIGH → AUTO_COMMIT
        if (
            l1 == ConfidenceLevel.HIGH
            and l2 == ConfidenceLevel.HIGH
            and l3 == ConfidenceLevel.HIGH
        ):
            return RoutingDecision(
                action=RoutingAction.AUTO_COMMIT,
                reason="All confidence layers HIGH; auto-committing decision",
                priority=3,
            )

        # Rule 3: All LOW → AUTO_REJECT with evidence
        if (
            l1 == ConfidenceLevel.LOW
            and l2 == ConfidenceLevel.LOW
            and l3 == ConfidenceLevel.LOW
        ):
            return RoutingDecision(
                action=RoutingAction.AUTO_REJECT,
                reason="All confidence layers LOW; auto-rejecting with evidence",
                priority=1,
            )

        # Rule 4: L3 LOW alone → HUMAN_REVIEW (legal ambiguity)
        if l3 == ConfidenceLevel.LOW:
            return RoutingDecision(
                action=RoutingAction.HUMAN_REVIEW,
                reason="Decision confidence LOW (L3=LOW); legal ambiguity requires review",
                priority=1,
            )

        # Rule 5: Any MED + (L2 LOW or L3 MED) → HUMAN_REVIEW
        if l2 == ConfidenceLevel.LOW:
            return RoutingDecision(
                action=RoutingAction.HUMAN_REVIEW,
                reason="Extraction confidence LOW (L2=LOW); value ambiguous",
                priority=2,
            )

        # Rule 6: L2 or L3 MED → HUMAN_REVIEW
        if l2 == ConfidenceLevel.MED or l3 == ConfidenceLevel.MED:
            return RoutingDecision(
                action=RoutingAction.HUMAN_REVIEW,
                reason="Borderline confidence detected; human review required",
                priority=2,
            )

        # Default: HUMAN_REVIEW for safety
        return RoutingDecision(
            action=RoutingAction.HUMAN_REVIEW,
            reason="Confidence pattern does not match auto-commit criteria",
            priority=2,
        )
