import React from 'react';
import { useParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { getAllAuditRecords, getAuditTrail, getTenderAudit } from '../api/audit';

const eventColors: Record<string, string> = {
  TENDER_UPLOADED: 'badge-info',
  CRITERIA_EXTRACTED: 'badge-info',
  STATUS_CHANGED: 'badge-neutral',
  EVALUATION_STARTED: 'badge-info',
  DECISION_CREATED: 'badge-success',
  FRAUD_DETECTED: 'badge-danger',
  HUMAN_APPROVED: 'badge-success',
  HUMAN_OVERRIDDEN: 'badge-warning',
  HUMAN_REJECTED: 'badge-danger',
  EVALUATION_COMPLETE: 'badge-success',
};

const AuditTrailPage: React.FC = () => {
  const { entityId } = useParams<{ entityId: string }>();
  const isAll = entityId === 'all';
  const auditQuery = useQuery({
    queryKey: ['audit', entityId],
    queryFn: async () => {
      if (!entityId || isAll) return getAllAuditRecords();
      return entityId.length === 36 ? getTenderAudit(entityId) : getAuditTrail(entityId);
    },
    enabled: Boolean(entityId),
  });

  const records = auditQuery.data?.records || [];
  const verified = auditQuery.data?.integrity_valid ?? true;
  const violations = auditQuery.data?.integrity_violations.length || 0;

  return (
    <div>
      <div className="page-header">
        <h1>Audit Trail</h1>
        <p>Hash-chained events from the live backend audit log.</p>
      </div>

      <div className="stats-grid">
        <div className="stat-card"><div className="stat-label">Total Events</div><div className="stat-value">{records.length}</div></div>
        <div className="stat-card"><div className="stat-label">Hash Chain</div><div className="stat-value small"><span className={`badge ${verified ? 'badge-success' : 'badge-danger'}`}>{verified ? 'Verified' : 'Corrupted'}</span></div></div>
        <div className="stat-card"><div className="stat-label">Integrity Violations</div><div className={`stat-value ${violations ? 'danger' : 'success'}`}>{violations}</div></div>
      </div>

      <section className="card">
        <div className="card-header">
          <h3>Event Log</h3>
          <span className={`badge ${verified ? 'badge-success' : 'badge-danger'}`}>{verified ? 'Chain Intact' : 'Review Required'}</span>
        </div>
        <div className="card-body flush">
          {auditQuery.isLoading ? (
            <div className="loading-spinner"><div className="spinner" /></div>
          ) : auditQuery.isError ? (
            <div className="empty-state"><h3>Audit unavailable</h3><p>The backend did not return audit records.</p></div>
          ) : records.length === 0 ? (
            <div className="empty-state"><h3>No audit records</h3><p>Events will appear after uploads, OCR, evaluation, and review actions.</p></div>
          ) : (
            <table className="data-table">
              <thead><tr><th>Timestamp</th><th>Event</th><th>Entity</th><th>Actor</th><th>Details</th><th>SHA-256</th></tr></thead>
              <tbody>
                {records.map((record) => (
                  <tr key={record.id}>
                    <td>{new Date(record.created_at).toLocaleString()}</td>
                    <td><span className={`badge ${eventColors[record.event] || 'badge-neutral'}`}>{record.event.replace(/_/g, ' ')}</span></td>
                    <td><code>{record.entity_type}</code></td>
                    <td>{record.actor_id}</td>
                    <td>{record.justification || JSON.stringify(record.new_state || {})}</td>
                    <td><code>{record.sha256.substring(0, 16)}...</code></td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </section>
    </div>
  );
};

export default AuditTrailPage;
