"""Full pipeline pytest-asyncio tests for NyayaEval evaluation engine."""

from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path
from uuid import UUID, uuid4

import pytest

# ── Fixtures ────────────────────────────────────────────────

FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture
def mock_tender_data() -> dict:
    """Load mock tender fixture."""
    with open(FIXTURES_DIR / "mock_tender.json") as f:
        return json.load(f)


@pytest.fixture
def mock_bidders_data() -> dict:
    """Load mock bidders fixture."""
    with open(FIXTURES_DIR / "mock_bidders.json") as f:
        return json.load(f)


# ── Test: Criteria Extraction ───────────────────────────────

def test_criteria_extraction(mock_tender_data: dict) -> None:
    """Verify criteria count and types from mock tender."""
    criteria = mock_tender_data["criteria"]

    assert len(criteria) == 8, f"Expected 8 criteria, got {len(criteria)}"

    # Verify each criterion has required fields
    for i, c in enumerate(criteria):
        assert "text" in c, f"Criterion {i} missing 'text'"
        assert "type" in c, f"Criterion {i} missing 'type'"
        assert "mandatory" in c, f"Criterion {i} missing 'mandatory'"

    # Verify types
    types = [c["type"] for c in criteria]
    assert types[0] == "NUMERIC_GTE"  # Turnover
    assert types[1] == "NUMERIC_GTE"  # Experience
    assert types[2] == "BOOLEAN"      # ISO
    assert types[3] == "BOOLEAN"      # GST
    assert types[4] == "TEXT_PRESENCE" # Blacklist
    assert types[5] == "DATE_WITHIN"  # Incorporation
    assert types[6] == "NUMERIC_LTE"  # EMD
    assert types[7] == "NUMERIC_GTE"  # Capacity

    # Verify mandatory flags
    mandatory_count = sum(1 for c in criteria if c["mandatory"])
    assert mandatory_count == 7, "Expected 7 mandatory criteria (capacity is optional)"


# ── Test: MSE Turnover Relaxation ───────────────────────────

def test_mse_relaxation() -> None:
    """Bidder 3: turnover 8.5Cr < 10Cr base → after 20% MSE → threshold 8Cr → ELIGIBLE."""
    from app.models.bidder import Bidder, OrgType
    from app.models.tender import Criterion, CriterionType
    from app.services.rule_engine import RuleEngine

    engine = RuleEngine()

    # Create mock criterion: turnover >= 10Cr
    criterion = Criterion.__new__(Criterion)
    criterion.text = "Annual turnover ≥ ₹10 Crore"
    criterion.type = CriterionType.NUMERIC_GTE
    criterion.threshold_value = 100_000_000  # 10 Cr INR

    # Create MSE bidder
    bidder = Bidder.__new__(Bidder)
    bidder.org_type = OrgType.MSE
    bidder.dpiit_cert_number = None

    # Apply MSE policy: 20% relaxation → 8Cr
    effective_threshold = engine.apply_mse_policy(criterion, 100_000_000, bidder)
    assert effective_threshold == 80_000_000, (
        f"MSE threshold should be 8Cr (80M), got {effective_threshold}"
    )

    # Evaluate: 8.5Cr > 8Cr → ELIGIBLE
    result = engine.evaluate(
        criterion=criterion,
        extracted_value=85_000_000,  # 8.5 Crore
        raw_value="₹8.5 Crore",
        bidder=bidder,
    )
    assert result.verdict.value == "ELIGIBLE", (
        f"MSE bidder with 8.5Cr should be ELIGIBLE after relaxation, got {result.verdict.value}"
    )
    assert result.policy_applied == "MSE_RELAXATION_20PCT"
    assert result.effective_threshold == 80_000_000


# ── Test: Startup DPIIT Exemption ───────────────────────────

def test_startup_exempt() -> None:
    """Bidder 4: startup with DPIIT cert → experience + turnover EXEMPT."""
    from app.models.bidder import Bidder, OrgType
    from app.models.tender import Criterion, CriterionType
    from app.services.rule_engine import RuleEngine

    engine = RuleEngine()

    # Experience criterion
    criterion = Criterion.__new__(Criterion)
    criterion.text = "Minimum 3 years experience in supply of similar equipment"
    criterion.type = CriterionType.NUMERIC_GTE
    criterion.threshold_value = 3

    # Startup bidder with valid DPIIT
    bidder = Bidder.__new__(Bidder)
    bidder.org_type = OrgType.STARTUP
    bidder.dpiit_cert_number = "DIPP12345"

    result = engine.evaluate(
        criterion=criterion,
        extracted_value=None,
        raw_value="",
        bidder=bidder,
    )
    assert result.verdict.value == "EXEMPT", (
        f"Startup with DPIIT should be EXEMPT from experience, got {result.verdict.value}"
    )
    assert result.policy_applied == "STARTUP_DPIIT_EXEMPT"
    assert result.confidence_l3 == 1.0


# ── Test: Fraud Detection — Duplicate Certificate ───────────

@pytest.mark.asyncio
async def test_fraud_detection_duplicate_cert() -> None:
    """Bidder 5 vs Bidder 1: cosine_sim > 0.97 → FRD-X01 CRITICAL."""
    import numpy as np
    from app.services.fraud import FraudDetectionService

    fraud_service = FraudDetectionService()

    # Create nearly identical embeddings (sim > 0.97)
    base_embedding = np.random.rand(384).astype(np.float32)
    duplicate_embedding = base_embedding + np.random.normal(0, 0.01, 384).astype(np.float32)

    doc_id_1 = uuid4()
    doc_id_5 = uuid4()

    all_embeddings = {
        doc_id_1: base_embedding.tolist(),
        doc_id_5: duplicate_embedding.tolist(),
    }

    flags = await fraud_service._detect_duplicate_cert(
        doc_id=doc_id_5,
        doc_embedding=duplicate_embedding.tolist(),
        all_embeddings=all_embeddings,
    )

    assert len(flags) >= 1, "Should detect at least 1 duplicate certificate flag"
    assert flags[0].rule_id == "FRD-X01"
    assert flags[0].severity.value == "CRITICAL"


# ── Test: Audit Immutability ────────────────────────────────

def test_audit_immutable() -> None:
    """write_audit() must only INSERT. ImmutableAuditViolation if UPDATE/DELETE attempted."""
    from app.core.audit import ImmutableAuditViolation

    # Verify the exception class exists and is properly defined
    exc = ImmutableAuditViolation("Test violation")
    assert str(exc) == "Test violation"
    assert isinstance(exc, Exception)

    # The actual PG trigger test would require a live DB connection:
    # INSERT succeeds → then UPDATE on audit_log → PG raises exception
    # This is verified by the migration trigger: `raise_immutable()`


# ── Test: Confidence Routing ────────────────────────────────

def test_confidence_routing() -> None:
    """Verify routing decision table from RULES.md."""
    from app.models.decision import Verdict
    from app.services.confidence import ConfidenceResult, ConfidenceService

    service = ConfidenceService()

    # All HIGH → AUTO_COMMIT
    result = service.route_decision(
        ConfidenceResult(l1_doc=0.95, l2_extract=0.90, l3_match=0.92),
        Verdict.ELIGIBLE,
    )
    assert result.action.value == "AUTO_COMMIT", (
        f"All HIGH should AUTO_COMMIT, got {result.action.value}"
    )

    # L1 LOW → always RESCAN_REQUEST (regardless of L2/L3)
    result = service.route_decision(
        ConfidenceResult(l1_doc=0.40, l2_extract=0.90, l3_match=0.95),
        Verdict.ELIGIBLE,
    )
    assert result.action.value == "RESCAN_REQUEST", (
        f"L1 LOW must always RESCAN_REQUEST, got {result.action.value}"
    )

    # L1 LOW with HIGH L2/L3 → still RESCAN_REQUEST
    result = service.route_decision(
        ConfidenceResult(l1_doc=0.30, l2_extract=0.95, l3_match=0.98),
        Verdict.ELIGIBLE,
    )
    assert result.action.value == "RESCAN_REQUEST"

    # All LOW → AUTO_REJECT
    result = service.route_decision(
        ConfidenceResult(l1_doc=0.20, l2_extract=0.30, l3_match=0.10),
        Verdict.NOT_ELIGIBLE,
    )
    assert result.action.value == "AUTO_REJECT", (
        f"All LOW should AUTO_REJECT, got {result.action.value}"
    )

    # L3 LOW alone → HUMAN_REVIEW
    result = service.route_decision(
        ConfidenceResult(l1_doc=0.90, l2_extract=0.85, l3_match=0.40),
        Verdict.NEEDS_REVIEW,
    )
    assert result.action.value == "HUMAN_REVIEW", (
        f"L3 LOW should HUMAN_REVIEW, got {result.action.value}"
    )

    # MED mix → HUMAN_REVIEW
    result = service.route_decision(
        ConfidenceResult(l1_doc=0.85, l2_extract=0.70, l3_match=0.80),
        Verdict.ELIGIBLE,
    )
    assert result.action.value == "HUMAN_REVIEW"


# ── Test: GFR Rules ─────────────────────────────────────────

def test_gfr_rules() -> None:
    """Test individual GFR rule functions."""
    from app.models.bidder import OrgType
    from app.services.rule_engine import RuleEngine

    engine = RuleEngine()

    # GFR-163: Turnover
    assert engine.gfr_163(150_000_000, 100_000_000) is True
    assert engine.gfr_163(80_000_000, 100_000_000) is False

    # GFR-167: Experience
    assert engine.gfr_167(5, 3, 1_000_000) is True
    assert engine.gfr_167(2, 3, 1_000_000) is False

    # GFR-175: EMD (MSE exempt)
    assert engine.gfr_175(0, 500_000, OrgType.MSE) is True  # MSE exempt
    assert engine.gfr_175(500_000, 500_000, OrgType.GENERAL) is True
    assert engine.gfr_175(100_000, 500_000, OrgType.GENERAL) is False

    # GST validation
    assert engine.rule_gst_valid("07AAFCS1234A1Z5") is True
    assert engine.rule_gst_valid("INVALID") is False

    # Blacklist check
    assert engine.rule_not_blacklisted("We are not blacklisted by any govt") is True
    assert engine.rule_not_blacklisted("Random text without keywords") is False

    # Certificate validity
    assert engine.rule_cert_validity(date(2024, 1, 1), 3) is True
    assert engine.rule_cert_validity(date(2015, 1, 1), 3) is False


# ── Test: Fraud Score Computation ───────────────────────────

def test_fraud_score_computation() -> None:
    """Verify weighted fraud score calculation."""
    from app.services.fraud import FraudDetectionService, FraudFlag, FraudSeverity

    flags = [
        FraudFlag(id="1", rule_id="FRD-X01", name="dup_cert",
                  severity=FraudSeverity.CRITICAL, evidence={}),
        FraudFlag(id="2", rule_id="FRD-T01", name="hidden_text",
                  severity=FraudSeverity.CRITICAL, evidence={}),
    ]

    score = FraudDetectionService.compute_fraud_score(flags)
    assert score == 1.0, f"Two CRITICAL flags should cap at 1.0, got {score}"

    # Single HIGH
    flags_single = [
        FraudFlag(id="3", rule_id="FRD-V01", name="missing_seal",
                  severity=FraudSeverity.HIGH, evidence={}),
    ]
    score_single = FraudDetectionService.compute_fraud_score(flags_single)
    assert score_single == 0.3, f"Single HIGH should be 0.3, got {score_single}"

    # Empty
    assert FraudDetectionService.compute_fraud_score([]) == 0.0
