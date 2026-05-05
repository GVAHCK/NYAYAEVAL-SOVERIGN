/**
 * EligibilityMatrix — Bidder × Criterion grid with verdict coloring.
 */

import React, { useMemo } from "react";
import { useQuery } from "@tanstack/react-query";
import { apiRequest } from "../api/client";
import type { Bidder, Criterion, Decision, VerdictType } from "../types";

interface EligibilityMatrixProps {
  tenderId: string;
}

const CELL_COLORS: Record<VerdictType, string> = {
  ELIGIBLE: "#dcfce7",
  NOT_ELIGIBLE: "#fee2e2",
  NEEDS_REVIEW: "#fef3c7",
  EXEMPT: "#f3f4f6",
};

const FRAUD_BADGES: Record<string, { color: string; bg: string }> = {
  LOW: { color: "#166534", bg: "#dcfce7" },
  MEDIUM: { color: "#92400e", bg: "#fef3c7" },
  HIGH: { color: "#991b1b", bg: "#fee2e2" },
  CRITICAL: { color: "#fff", bg: "#dc2626" },
};

function getFraudLevel(score: number): string {
  if (score >= 0.8) return "CRITICAL";
  if (score >= 0.5) return "HIGH";
  if (score >= 0.2) return "MEDIUM";
  return "LOW";
}

export const EligibilityMatrix: React.FC<EligibilityMatrixProps> = ({ tenderId }) => {
  const { data: tenderDetail } = useQuery({
    queryKey: ["tender-detail", tenderId],
    queryFn: () =>
      apiRequest<{ tender: Record<string, unknown>; criteria: Criterion[] }>({
        url: `/tenders/${tenderId}`,
      }),
  });

  const { data: decisions } = useQuery({
    queryKey: ["decisions", tenderId],
    queryFn: () =>
      apiRequest<{ decisions: Decision[] }>({ url: `/reports/${tenderId}/json` }).then(
        (res) => res.decisions
      ),
  });

  const { data: bidders } = useQuery({
    queryKey: ["bidders", tenderId],
    queryFn: () => apiRequest<Bidder[]>({ url: `/tenders/${tenderId}/bidders` }),
  });

  const criteria = tenderDetail?.criteria ?? [];
  const bidderList = bidders ?? [];
  const decisionList = decisions ?? [];

  const decisionMap = useMemo(() => {
    const map: Record<string, Decision> = {};
    for (const d of decisionList) {
      map[`${d.bidder_id}_${d.criterion_id}`] = d;
    }
    return map;
  }, [decisionList]);

  const bidderFraudScores = useMemo(() => {
    const scores: Record<string, number> = {};
    for (const d of decisionList) {
      scores[d.bidder_id] = Math.max(scores[d.bidder_id] ?? 0, d.fraud_score);
    }
    return scores;
  }, [decisionList]);

  const getVerdict = (bidderId: string, criterionId: string): VerdictType => {
    return decisionMap[`${bidderId}_${criterionId}`]?.verdict ?? "NEEDS_REVIEW";
  };

  const isOverallEligible = (bidderId: string): boolean => {
    return criteria
      .filter((c) => c.mandatory)
      .every((c) => {
        const v = getVerdict(bidderId, c.id);
        return v === "ELIGIBLE" || v === "EXEMPT";
      });
  };

  const handleExportPdf = () => {
    window.open(`/api/v1/reports/${tenderId}/pdf`, "_blank");
  };

  const handleExportExcel = () => {
    window.open(`/api/v1/reports/${tenderId}/excel`, "_blank");
  };

  return (
    <div className="eligibility-matrix">
      <div className="matrix-header">
        <h2>Eligibility Matrix</h2>
        <div className="export-buttons">
          <button onClick={handleExportPdf} className="btn-secondary" aria-label="Export PDF">
            📄 Export PDF
          </button>
          <button onClick={handleExportExcel} className="btn-secondary" aria-label="Export Excel">
            📊 Export Excel
          </button>
        </div>
      </div>

      <div className="matrix-scroll">
        <table className="matrix-table" aria-label="Eligibility matrix">
          <thead>
            <tr>
              <th className="sticky-col">Bidder</th>
              {criteria.map((c) => (
                <th key={c.id} title={c.text}>
                  {c.text.length > 30 ? c.text.slice(0, 30) + "…" : c.text}
                  {c.mandatory && <span className="mandatory-star">*</span>}
                </th>
              ))}
              <th>Overall</th>
              <th>Fraud Score</th>
            </tr>
          </thead>
          <tbody>
            {bidderList.map((bidder) => {
              const overall = isOverallEligible(bidder.id);
              const fraudScore = bidderFraudScores[bidder.id] ?? 0;
              const fraudLevel = getFraudLevel(fraudScore);
              const fraudStyle = FRAUD_BADGES[fraudLevel];

              return (
                <tr key={bidder.id}>
                  <td className="sticky-col bidder-name">
                    {bidder.name}
                    <span className="org-badge">{bidder.org_type}</span>
                  </td>
                  {criteria.map((c) => {
                    const verdict = getVerdict(bidder.id, c.id);
                    const decision = decisionMap[`${bidder.id}_${c.id}`];

                    return (
                      <td
                        key={c.id}
                        style={{ backgroundColor: CELL_COLORS[verdict] }}
                        title={`${verdict}${decision?.rule_applied ? ` | Rule: ${decision.rule_applied}` : ""}`}
                        className="verdict-cell"
                      >
                        {verdict}
                      </td>
                    );
                  })}
                  <td
                    style={{
                      backgroundColor: overall ? "#dcfce7" : "#fee2e2",
                      fontWeight: "bold",
                    }}
                  >
                    {overall ? "ELIGIBLE" : "NOT ELIGIBLE"}
                  </td>
                  <td>
                    <span
                      className="fraud-badge-cell"
                      style={{
                        color: fraudStyle.color,
                        backgroundColor: fraudStyle.bg,
                        padding: "2px 8px",
                        borderRadius: "4px",
                        fontWeight: "bold",
                        fontSize: "0.85em",
                      }}
                    >
                      {fraudLevel} ({(fraudScore * 100).toFixed(0)}%)
                    </span>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      <div className="legend">
        <span style={{ backgroundColor: CELL_COLORS.ELIGIBLE }} className="legend-item">ELIGIBLE</span>
        <span style={{ backgroundColor: CELL_COLORS.NOT_ELIGIBLE }} className="legend-item">NOT ELIGIBLE</span>
        <span style={{ backgroundColor: CELL_COLORS.NEEDS_REVIEW }} className="legend-item">NEEDS REVIEW</span>
        <span style={{ backgroundColor: CELL_COLORS.EXEMPT }} className="legend-item">EXEMPT</span>
        <span className="mandatory-note">* = Mandatory criterion</span>
      </div>
    </div>
  );
};

export default EligibilityMatrix;
