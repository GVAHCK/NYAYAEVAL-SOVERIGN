"""GFR 2017 rule engine with MSE/Startup/Women-SHG policy relaxations."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime
from enum import Enum
from typing import Optional

import structlog

from app.models.bidder import Bidder, OrgType
from app.models.decision import Verdict
from app.models.tender import Criterion, CriterionType

logger = structlog.get_logger(__name__)


@dataclass
class VerdictResult:
    """Complete evaluation result for a criterion-bidder pair."""
    verdict: Verdict
    rule_applied: str
    policy_applied: Optional[str]
    effective_threshold: Optional[float]
    confidence_l3: float
    explanation: str


class RuleEngine:
    """GFR 2017 rules + policy engine for procurement eligibility."""

    def evaluate(
        self,
        criterion: Criterion,
        extracted_value: Optional[float],
        raw_value: str,
        bidder: Bidder,
    ) -> VerdictResult:
        """Evaluate a criterion against extracted value with policy relaxations."""
        logger.info(
            "rule_evaluation_started",
            criterion_type=criterion.type.value,
            bidder_org_type=bidder.org_type.value,
        )

        # Step 1: Apply policies BEFORE rule evaluation
        threshold = criterion.threshold_value
        policy_applied: Optional[str] = None

        if threshold is not None:
            threshold, policy_applied = self._apply_policies(
                criterion, threshold, bidder
            )

        # Step 2: Check for startup exemption
        startup_result = self._check_startup_exemption(criterion, bidder)
        if startup_result is not None:
            return startup_result

        # Step 3: Evaluate GFR rules
        rule_applied = self._get_rule_name(criterion)

        if criterion.type == CriterionType.NUMERIC_GTE:
            return self._evaluate_numeric_gte(
                extracted_value, threshold, rule_applied, policy_applied
            )
        elif criterion.type == CriterionType.NUMERIC_LTE:
            return self._evaluate_numeric_lte(
                extracted_value, threshold, rule_applied, policy_applied,
                bidder,
            )
        elif criterion.type == CriterionType.BOOLEAN:
            return self._evaluate_boolean(
                extracted_value, raw_value, rule_applied, policy_applied
            )
        elif criterion.type == CriterionType.TEXT_PRESENCE:
            return self._evaluate_text_presence(
                raw_value, rule_applied, policy_applied
            )
        elif criterion.type in {CriterionType.DATE_AFTER, CriterionType.DATE_WITHIN}:
            return self._evaluate_date(
                extracted_value, criterion, rule_applied, policy_applied
            )
        else:
            return VerdictResult(
                verdict=Verdict.NEEDS_REVIEW,
                rule_applied=rule_applied,
                policy_applied=policy_applied,
                effective_threshold=threshold,
                confidence_l3=0.4,
                explanation="Unsupported criterion type; requires manual review",
            )

    def _apply_policies(
        self,
        criterion: Criterion,
        threshold: float,
        bidder: Bidder,
    ) -> tuple[float, Optional[str]]:
        """Apply MSE/Startup/Women-SHG policy relaxations to threshold."""
        policy: Optional[str] = None

        if bidder.org_type == OrgType.MSE:
            new_threshold = self.apply_mse_policy(criterion, threshold, bidder)
            if new_threshold != threshold:
                policy = "MSE_RELAXATION_20PCT"
                threshold = new_threshold

        elif bidder.org_type == OrgType.WOMEN_SHG:
            new_threshold = self.apply_women_shg_policy(criterion, threshold, bidder)
            if new_threshold != threshold:
                policy = "WOMEN_SHG_RELAXATION"
                threshold = new_threshold

        return threshold, policy

    def _check_startup_exemption(
        self, criterion: Criterion, bidder: Bidder
    ) -> Optional[VerdictResult]:
        """Check if startup policy exempts this criterion."""
        if bidder.org_type != OrgType.STARTUP:
            return None
        if not bidder.dpiit_cert_number:
            return None

        result = self.apply_startup_policy(criterion, bidder)
        if result == "EXEMPT":
            rule = self._get_rule_name(criterion)
            return VerdictResult(
                verdict=Verdict.EXEMPT,
                rule_applied=rule,
                policy_applied="STARTUP_DPIIT_EXEMPT",
                effective_threshold=None,
                confidence_l3=1.0,
                explanation=(
                    f"Startup with valid DPIIT cert ({bidder.dpiit_cert_number}) "
                    f"is exempt from this criterion"
                ),
            )
        return None

    # ── GFR 2017 Rule Functions ─────────────────────────────

    @staticmethod
    def gfr_163(extracted_turnover: float, threshold: float) -> bool:
        """GFR Rule 163: Annual turnover must meet minimum."""
        return extracted_turnover >= threshold

    @staticmethod
    def gfr_167(
        years_exp: float, min_years: float, similar_work_value: float = 0.0
    ) -> bool:
        """GFR Rule 167: Prior experience in similar works."""
        return years_exp >= min_years and similar_work_value >= 0

    @staticmethod
    def gfr_175(
        emd_submitted: float, emd_required: float, org_type: OrgType
    ) -> bool:
        """GFR Rule 175: EMD (MSE exempt per Public Procurement Policy 2012)."""
        if org_type == OrgType.MSE:
            return True
        return emd_submitted >= emd_required

    @staticmethod
    def gfr_176(perf_sec_pct: float, bid_value: float) -> bool:
        """GFR Rule 176: Performance security = 3% for bids > ₹25L."""
        if bid_value > 2_500_000:
            return perf_sec_pct >= 3.0
        return True

    @staticmethod
    def rule_cert_validity(cert_date: date, window_years: int = 3) -> bool:
        """Certificate must be within validity window."""
        age_years = (date.today() - cert_date).days / 365.25
        return age_years <= window_years

    @staticmethod
    def rule_not_blacklisted(affidavit_text: str) -> bool:
        """Affidavit must contain non-blacklisting declaration."""
        keywords = ["not blacklisted", "not debarred", "not ineligible"]
        lower_text = affidavit_text.lower()
        return any(k in lower_text for k in keywords)

    @staticmethod
    def rule_gst_valid(gst_number: str) -> bool:
        """Validate GST number format (15-char alphanumeric pattern)."""
        pattern = r"^\d{2}[A-Z]{5}\d{4}[A-Z]{1}[A-Z\d]{1}[Z]{1}[A-Z\d]{1}$"
        return bool(re.match(pattern, gst_number.strip().upper()))

    # ── Policy Engine ────────────────────────────────────────

    @staticmethod
    def apply_mse_policy(
        criterion: Criterion, threshold: float, bidder: Bidder
    ) -> float:
        """MSE: 20% turnover relaxation, EMD exempt."""
        if bidder.org_type != OrgType.MSE:
            return threshold

        # Turnover relaxation: reduce threshold by 20%
        if criterion.type == CriterionType.NUMERIC_GTE:
            criterion_text_lower = criterion.text.lower()
            if "turnover" in criterion_text_lower or "revenue" in criterion_text_lower:
                return threshold * 0.80

        # EMD exemption handled by gfr_175
        return threshold

    @staticmethod
    def apply_startup_policy(
        criterion: Criterion, bidder: Bidder
    ) -> str:
        """Startup: experience + turnover exempt if valid DPIIT cert."""
        if bidder.org_type != OrgType.STARTUP:
            return "APPLY"
        if not bidder.dpiit_cert_number:
            return "APPLY"

        # Experience and turnover exempt
        if criterion.type in {CriterionType.NUMERIC_GTE, CriterionType.DATE_AFTER}:
            criterion_text_lower = criterion.text.lower()
            exempt_keywords = {"experience", "turnover", "revenue", "prior work"}
            if any(kw in criterion_text_lower for kw in exempt_keywords):
                return "EXEMPT"
        return "APPLY"

    @staticmethod
    def apply_women_shg_policy(
        criterion: Criterion, threshold: float, bidder: Bidder
    ) -> float:
        """Women-led SHG: EMD exempt + additional price preference."""
        if bidder.org_type != OrgType.WOMEN_SHG:
            return threshold
        # Similar relaxations as MSE for turnover
        if criterion.type == CriterionType.NUMERIC_GTE:
            criterion_text_lower = criterion.text.lower()
            if "turnover" in criterion_text_lower:
                return threshold * 0.85
        return threshold

    # ── Evaluation Helpers ───────────────────────────────────

    def _evaluate_numeric_gte(
        self,
        value: Optional[float],
        threshold: Optional[float],
        rule: str,
        policy: Optional[str],
    ) -> VerdictResult:
        """Evaluate numeric >= comparison."""
        if value is None or threshold is None:
            return VerdictResult(
                verdict=Verdict.NEEDS_REVIEW,
                rule_applied=rule,
                policy_applied=policy,
                effective_threshold=threshold,
                confidence_l3=0.2,
                explanation="Value or threshold not available",
            )

        passes = value >= threshold
        conf = self._compute_l3_confidence(value, threshold)

        return VerdictResult(
            verdict=Verdict.ELIGIBLE if passes else Verdict.NOT_ELIGIBLE,
            rule_applied=rule,
            policy_applied=policy,
            effective_threshold=threshold,
            confidence_l3=conf,
            explanation=f"Value {value} {'≥' if passes else '<'} threshold {threshold}",
        )

    def _evaluate_numeric_lte(
        self,
        value: Optional[float],
        threshold: Optional[float],
        rule: str,
        policy: Optional[str],
        bidder: Bidder,
    ) -> VerdictResult:
        """Evaluate numeric <= comparison (EMD, performance security)."""
        # EMD exemption for MSE
        if "emd" in rule.lower() or "bid security" in rule.lower():
            if self.gfr_175(value or 0, threshold or 0, bidder.org_type):
                if bidder.org_type == OrgType.MSE:
                    return VerdictResult(
                        verdict=Verdict.EXEMPT,
                        rule_applied=rule,
                        policy_applied="MSE_EMD_EXEMPT",
                        effective_threshold=threshold,
                        confidence_l3=1.0,
                        explanation="MSE bidder exempt from EMD",
                    )

        if value is None or threshold is None:
            return VerdictResult(
                verdict=Verdict.NEEDS_REVIEW,
                rule_applied=rule,
                policy_applied=policy,
                effective_threshold=threshold,
                confidence_l3=0.2,
                explanation="Value or threshold not available",
            )

        passes = value <= threshold
        conf = self._compute_l3_confidence(threshold, value) if passes else 0.4

        return VerdictResult(
            verdict=Verdict.ELIGIBLE if passes else Verdict.NOT_ELIGIBLE,
            rule_applied=rule,
            policy_applied=policy,
            effective_threshold=threshold,
            confidence_l3=conf,
            explanation=f"Value {value} {'≤' if passes else '>'} threshold {threshold}",
        )

    def _evaluate_boolean(
        self,
        value: Optional[float],
        raw_value: str,
        rule: str,
        policy: Optional[str],
    ) -> VerdictResult:
        """Evaluate boolean criterion."""
        # GST validation
        if "gst" in rule.lower():
            is_valid = self.rule_gst_valid(raw_value) if raw_value else False
            return VerdictResult(
                verdict=Verdict.ELIGIBLE if is_valid else Verdict.NOT_ELIGIBLE,
                rule_applied=rule,
                policy_applied=policy,
                effective_threshold=None,
                confidence_l3=1.0 if is_valid else 0.4,
                explanation=f"GST number {'valid' if is_valid else 'invalid'}: {raw_value}",
            )

        if value is None:
            return VerdictResult(
                verdict=Verdict.NEEDS_REVIEW,
                rule_applied=rule,
                policy_applied=policy,
                effective_threshold=None,
                confidence_l3=0.2,
                explanation="Boolean value not determined",
            )

        passes = value >= 0.5
        return VerdictResult(
            verdict=Verdict.ELIGIBLE if passes else Verdict.NOT_ELIGIBLE,
            rule_applied=rule,
            policy_applied=policy,
            effective_threshold=None,
            confidence_l3=1.0 if passes else 0.7,
            explanation=f"Criterion {'met' if passes else 'not met'}",
        )

    def _evaluate_text_presence(
        self,
        raw_value: str,
        rule: str,
        policy: Optional[str],
    ) -> VerdictResult:
        """Evaluate text presence criterion (e.g., not blacklisted)."""
        is_present = self.rule_not_blacklisted(raw_value) if raw_value else False

        return VerdictResult(
            verdict=Verdict.ELIGIBLE if is_present else Verdict.NOT_ELIGIBLE,
            rule_applied=rule,
            policy_applied=policy,
            effective_threshold=None,
            confidence_l3=0.9 if is_present else 0.5,
            explanation=f"Required declaration {'found' if is_present else 'not found'}",
        )

    def _evaluate_date(
        self,
        value: Optional[float],
        criterion: Criterion,
        rule: str,
        policy: Optional[str],
    ) -> VerdictResult:
        """Evaluate date-based criterion."""
        if value is None:
            return VerdictResult(
                verdict=Verdict.NEEDS_REVIEW,
                rule_applied=rule,
                policy_applied=policy,
                effective_threshold=criterion.threshold_value,
                confidence_l3=0.2,
                explanation="Date value not extracted",
            )

        cert_date = date.fromtimestamp(value)
        window = int(criterion.threshold_value or 3)
        is_valid = self.rule_cert_validity(cert_date, window)

        return VerdictResult(
            verdict=Verdict.ELIGIBLE if is_valid else Verdict.NOT_ELIGIBLE,
            rule_applied=rule,
            policy_applied=policy,
            effective_threshold=criterion.threshold_value,
            confidence_l3=1.0 if is_valid else 0.7,
            explanation=f"Date {cert_date} {'within' if is_valid else 'outside'} {window} year window",
        )

    @staticmethod
    def _compute_l3_confidence(value: float, threshold: float) -> float:
        """Confidence based on distance from threshold."""
        if threshold == 0:
            return 1.0
        ratio = value / threshold
        if ratio >= 1.05:
            return 1.0  # Clear pass
        if ratio >= 1.0:
            return 0.7  # Within 5% of threshold
        if ratio >= 0.95:
            return 0.4  # Borderline
        return 0.2  # Clearly below

    @staticmethod
    def _get_rule_name(criterion: Criterion) -> str:
        """Map criterion to GFR rule name."""
        text_lower = criterion.text.lower()
        if "turnover" in text_lower or "revenue" in text_lower:
            return "GFR-163"
        if "experience" in text_lower:
            return "GFR-167"
        if "emd" in text_lower or "bid security" in text_lower:
            return "GFR-175"
        if "performance security" in text_lower:
            return "GFR-176"
        if "gst" in text_lower:
            return "GST-REG"
        if "blacklist" in text_lower:
            return "BLACKLIST-CHECK"
        if "iso" in text_lower or "certif" in text_lower:
            return "CERT-VALIDITY"
        return "CUSTOM-RULE"
