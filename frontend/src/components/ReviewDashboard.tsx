/**
 * ReviewDashboard — Split-screen: verdict detail + PDF viewer.
 */

import React, { useCallback, useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiRequest } from "../api/client";
import type { ReviewQueueItem, VerdictType } from "../types";

interface ReviewDashboardProps {
  tenderId: string;
}

const VERDICT_COLORS: Record<VerdictType, string> = {
  ELIGIBLE: "#10b981",
  NOT_ELIGIBLE: "#ef4444",
  NEEDS_REVIEW: "#f59e0b",
  EXEMPT: "#6b7280",
};

export const ReviewDashboard: React.FC<ReviewDashboardProps> = ({ tenderId }) => {
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [justification, setJustification] = useState("");
  const [overrideVerdict, setOverrideVerdict] = useState<VerdictType>("ELIGIBLE");
  const queryClient = useQueryClient();

  const queueQuery = useQuery({
    queryKey: ["review-queue", tenderId],
    queryFn: () =>
      apiRequest<ReviewQueueItem[]>({
        url: `/review/queue?tender_id=${tenderId}`,
      }),
    refetchInterval: 10000,
  });

  const items = queueQuery.data ?? [];
  const selected = items.find((i) => i.id === selectedId) ?? items[0] ?? null;

  useEffect(() => {
    if (items.length > 0 && !selectedId) setSelectedId(items[0].id);
  }, [items, selectedId]);

  const invalidateQueue = useCallback(() => {
    queryClient.invalidateQueries({ queryKey: ["review-queue", tenderId] });
  }, [queryClient, tenderId]);

  const approveMutation = useMutation({
    mutationFn: (id: string) =>
      apiRequest<{ message: string }>({ method: "POST", url: `/review/${id}/approve` }),
    onSuccess: () => {
      invalidateQueue();
      moveToNext();
    },
  });

  const overrideMutation = useMutation({
    mutationFn: (id: string) =>
      apiRequest<{ message: string }>({
        method: "POST",
        url: `/review/${id}/override`,
        data: { new_verdict: overrideVerdict, justification },
      }),
    onSuccess: () => {
      invalidateQueue();
      setJustification("");
      moveToNext();
    },
  });

  const rejectMutation = useMutation({
    mutationFn: (id: string) =>
      apiRequest<{ message: string }>({
        method: "POST",
        url: `/review/${id}/reject`,
        data: { justification },
      }),
    onSuccess: () => {
      invalidateQueue();
      setJustification("");
      moveToNext();
    },
  });

  const moveToNext = useCallback(() => {
    const idx = items.findIndex((i) => i.id === selectedId);
    if (idx < items.length - 1) setSelectedId(items[idx + 1].id);
  }, [items, selectedId]);

  // Keyboard shortcuts
  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if (!selected) return;
      if (e.target instanceof HTMLTextAreaElement) return;

      switch (e.key.toLowerCase()) {
        case "a":
          approveMutation.mutate(selected.id);
          break;
        case "o":
          if (justification.length >= 10) overrideMutation.mutate(selected.id);
          break;
        case "r":
          if (justification.length >= 10) rejectMutation.mutate(selected.id);
          break;
        case "arrowright":
          moveToNext();
          break;
      }
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [selected, justification, approveMutation, overrideMutation, rejectMutation, moveToNext]);

  if (queueQuery.isLoading) return <div className="loading">Loading review queue...</div>;
  if (items.length === 0) return <div className="empty-state">No items pending review</div>;

  return (
    <div className="review-dashboard">
      <div className="review-split" style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "1rem" }}>
        {/* Left: Decision Detail */}
        <div className="decision-panel">
          <h3>Review Queue ({items.length} pending)</h3>

          <div className="queue-list" role="listbox" aria-label="Review queue">
            {items.map((item) => (
              <div
                key={item.id}
                className={`queue-item ${item.id === selected?.id ? "selected" : ""}`}
                onClick={() => setSelectedId(item.id)}
                role="option"
                aria-selected={item.id === selected?.id}
              >
                <span
                  className="verdict-badge"
                  style={{ backgroundColor: VERDICT_COLORS[item.verdict] }}
                >
                  {item.verdict}
                </span>
                <span className="rule-tag">{item.rule_applied}</span>
                <span className="fraud-indicator" title={`Fraud score: ${item.fraud_score}`}>
                  🔍 {(item.fraud_score * 100).toFixed(0)}%
                </span>
              </div>
            ))}
          </div>

          {selected && (
            <div className="decision-detail">
              <h4>Decision Detail</h4>
              <dl>
                <dt>Criterion ID</dt><dd>{selected.criterion_id}</dd>
                <dt>Rule Applied</dt><dd>{selected.rule_applied ?? "N/A"}</dd>
                <dt>Policy Applied</dt><dd>{selected.policy_applied ?? "None"}</dd>
                <dt>Effective Threshold</dt><dd>{selected.effective_threshold ?? "—"}</dd>
                <dt>Fraud Score</dt>
                <dd>
                  <span className={`fraud-badge fraud-${selected.fraud_score >= 0.5 ? "high" : selected.fraud_score >= 0.2 ? "med" : "low"}`}>
                    {(selected.fraud_score * 100).toFixed(0)}%
                  </span>
                </dd>
                <dt>Current Verdict</dt>
                <dd>
                  <span style={{ color: VERDICT_COLORS[selected.verdict], fontWeight: "bold" }}>
                    {selected.verdict}
                  </span>
                </dd>
              </dl>

              {/* Action Bar */}
              <div className="action-bar">
                <textarea
                  value={justification}
                  onChange={(e) => setJustification(e.target.value)}
                  placeholder="Justification (required for Override/Reject, min 10 chars)"
                  rows={3}
                  aria-label="Review justification"
                />

                <div className="action-buttons">
                  <button
                    onClick={() => approveMutation.mutate(selected.id)}
                    className="btn-approve"
                    disabled={approveMutation.isPending}
                    aria-label="Approve decision (A)"
                    title="Keyboard: A"
                  >
                    ✓ Approve
                  </button>

                  <div className="override-group">
                    <select
                      value={overrideVerdict}
                      onChange={(e) => setOverrideVerdict(e.target.value as VerdictType)}
                      aria-label="Override verdict"
                    >
                      <option value="ELIGIBLE">ELIGIBLE</option>
                      <option value="NOT_ELIGIBLE">NOT_ELIGIBLE</option>
                      <option value="EXEMPT">EXEMPT</option>
                    </select>
                    <button
                      onClick={() => overrideMutation.mutate(selected.id)}
                      className="btn-override"
                      disabled={justification.length < 10 || overrideMutation.isPending}
                      aria-label="Override verdict (O)"
                      title="Keyboard: O"
                    >
                      ✎ Override
                    </button>
                  </div>

                  <button
                    onClick={() => rejectMutation.mutate(selected.id)}
                    className="btn-reject"
                    disabled={justification.length < 10 || rejectMutation.isPending}
                    aria-label="Reject decision (R)"
                    title="Keyboard: R"
                  >
                    ✕ Reject
                  </button>
                </div>

                <p className="shortcut-hint">
                  Shortcuts: <kbd>A</kbd>=Approve <kbd>O</kbd>=Override <kbd>R</kbd>=Reject <kbd>→</kbd>=Next
                </p>
              </div>
            </div>
          )}
        </div>

        {/* Right: PDF Viewer */}
        <div className="pdf-panel">
          <h3>Source Document</h3>
          <div className="pdf-viewer" aria-label="Source document viewer">
            {selected ? (
              <iframe
                src={`/api/v1/bidders/${selected.bidder_id}/documents/preview`}
                title="Source document"
                style={{ width: "100%", height: "70vh", border: "none" }}
              />
            ) : (
              <p>Select a decision to view its source document</p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

export default ReviewDashboard;
