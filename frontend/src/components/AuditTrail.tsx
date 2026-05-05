/**
 * AuditTrail — Timeline component with hash integrity verification.
 */

import React, { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { apiRequest } from "../api/client";
import type { AuditRecord, AuditTrailResponse } from "../types";

interface AuditTrailProps {
  entityId: string;
}

const EVENT_COLORS: Record<string, string> = {
  DOCUMENT_UPLOADED: "#3b82f6",
  OCR_COMPLETED: "#8b5cf6",
  CRITERIA_EXTRACTED: "#6366f1",
  VALUE_EXTRACTED: "#a855f7",
  FRAUD_SCAN_COMPLETED: "#ef4444",
  DECISION_AUTO_COMMITTED: "#10b981",
  DECISION_QUEUED_REVIEW: "#f59e0b",
  HUMAN_APPROVED: "#22c55e",
  HUMAN_OVERRIDDEN: "#f97316",
  HUMAN_REJECTED: "#dc2626",
  REPORT_GENERATED: "#06b6d4",
};

export const AuditTrail: React.FC<AuditTrailProps> = ({ entityId }) => {
  const [eventFilter, setEventFilter] = useState<string>("");
  const [actorFilter, setActorFilter] = useState<string>("");

  const { data, isLoading } = useQuery({
    queryKey: ["audit-trail", entityId],
    queryFn: () =>
      apiRequest<AuditTrailResponse>({ url: `/audit/${entityId}` }),
  });

  const records = data?.records ?? [];
  const isValid = data?.integrity_valid ?? true;
  const violations = data?.integrity_violations ?? [];

  const filteredRecords = useMemo(() => {
    return records.filter((r) => {
      if (eventFilter && r.event !== eventFilter) return false;
      if (actorFilter && !r.actor_id.includes(actorFilter)) return false;
      return true;
    });
  }, [records, eventFilter, actorFilter]);

  const uniqueEvents = useMemo(
    () => [...new Set(records.map((r) => r.event))],
    [records]
  );

  const renderStateDiff = (
    prev: Record<string, unknown> | null,
    next: Record<string, unknown> | null
  ) => {
    if (!prev && !next) return null;

    return (
      <div className="state-diff">
        {prev && (
          <div className="diff-prev">
            <strong>Previous:</strong>
            <pre>{JSON.stringify(prev, null, 2)}</pre>
          </div>
        )}
        {next && (
          <div className="diff-next">
            <strong>New:</strong>
            <pre>{JSON.stringify(next, null, 2)}</pre>
          </div>
        )}
      </div>
    );
  };

  if (isLoading) return <div className="loading">Loading audit trail...</div>;

  return (
    <div className="audit-trail">
      <div className="audit-header">
        <h2>Audit Trail</h2>
        <div className="integrity-indicator">
          {isValid ? (
            <span className="integrity-valid" title="SHA-256 chain verified">
              ✅ Hash Chain Valid
            </span>
          ) : (
            <span className="integrity-invalid" title={violations.join("; ")}>
              ⚠️ INTEGRITY VIOLATION ({violations.length} records)
            </span>
          )}
        </div>
      </div>

      <div className="audit-filters">
        <select
          value={eventFilter}
          onChange={(e) => setEventFilter(e.target.value)}
          aria-label="Filter by event type"
        >
          <option value="">All Events</option>
          {uniqueEvents.map((ev) => (
            <option key={ev} value={ev}>{ev}</option>
          ))}
        </select>

        <input
          type="text"
          value={actorFilter}
          onChange={(e) => setActorFilter(e.target.value)}
          placeholder="Filter by actor ID..."
          aria-label="Filter by actor"
        />

        <span className="record-count">{filteredRecords.length} records</span>
      </div>

      <div className="timeline" role="list" aria-label="Audit timeline">
        {filteredRecords.map((record) => (
          <div
            key={record.id}
            className={`timeline-card ${record.event === "HUMAN_OVERRIDDEN" ? "card-override" : ""}`}
            role="listitem"
          >
            <div className="timeline-dot" style={{ backgroundColor: EVENT_COLORS[record.event] || "#6b7280" }} />

            <div className="card-header">
              <span
                className="event-badge"
                style={{ backgroundColor: EVENT_COLORS[record.event] || "#6b7280" }}
              >
                {record.event}
              </span>
              <span className="card-timestamp">
                {new Date(record.created_at).toLocaleString()}
              </span>
            </div>

            <div className="card-body">
              <div className="card-meta">
                <span>Actor: {record.actor_id.slice(0, 8)}...</span>
                <span className="sha-hash" title={record.sha256}>
                  SHA: {record.sha256.slice(0, 12)}...
                </span>
              </div>

              {record.event === "HUMAN_OVERRIDDEN" && record.justification && (
                <div className="justification-box">
                  <strong>Justification:</strong>
                  <p>{record.justification}</p>
                </div>
              )}

              {renderStateDiff(record.prev_state, record.new_state)}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};

export default AuditTrail;
