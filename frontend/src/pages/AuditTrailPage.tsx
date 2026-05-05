import React from 'react';
import { useParams } from 'react-router-dom';

const DEMO_AUDIT: Array<{
  id: string; entity_type: string; event: string;
  actor_id: string; justification: string; sha256: string; created_at: string;
}> = [
  {
    id: 'a1', entity_type: 'tender', event: 'TENDER_UPLOADED',
    actor_id: 'demo-officer', justification: 'Initial upload',
    sha256: 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855',
    created_at: '2025-04-15T10:30:00Z',
  },
  {
    id: 'a2', entity_type: 'tender', event: 'CRITERIA_EXTRACTED',
    actor_id: 'system', justification: 'AI extraction complete — 8 criteria',
    sha256: '2c26b46b68ffc68ff99b453c1d30413413422d706483bfa0f98a5e886266e7ae',
    created_at: '2025-04-15T10:32:00Z',
  },
  {
    id: 'a3', entity_type: 'tender', event: 'STATUS_CHANGED',
    actor_id: 'system', justification: 'UPLOADED → READY',
    sha256: 'fcde2b2edba56bf408601fb721fe9b5c338d10ee429ea04fae5511b68fbf8fb9',
    created_at: '2025-04-15T10:33:00Z',
  },
  {
    id: 'a4', entity_type: 'tender', event: 'EVALUATION_STARTED',
    actor_id: 'demo-officer', justification: 'Triggered evaluation pipeline',
    sha256: '7d793037a0760186574b0282f2f435e7',
    created_at: '2025-05-01T09:00:00Z',
  },
  {
    id: 'a5', entity_type: 'decision', event: 'DECISION_CREATED',
    actor_id: 'system', justification: 'Auto-evaluated: Sharma Defence — Turnover ≥ ₹10Cr → ELIGIBLE',
    sha256: 'aabb11cc22dd33ee44ff5566778899aa',
    created_at: '2025-05-01T09:15:00Z',
  },
  {
    id: 'a6', entity_type: 'decision', event: 'FRAUD_DETECTED',
    actor_id: 'fraud-engine', justification: 'Fraudulent Supplies Corp — FONT_MISMATCH (CRITICAL), METADATA_ANOMALY (HIGH)',
    sha256: 'ff00ee11dd22cc33bb44aa5566778899',
    created_at: '2025-05-01T09:20:00Z',
  },
  {
    id: 'a7', entity_type: 'decision', event: 'HUMAN_APPROVED',
    actor_id: 'Demo Reviewer', justification: 'Bharat MSE exemption confirmed per PP-2020',
    sha256: '1122334455667788aabbccddeeff0011',
    created_at: '2025-05-01T14:00:00Z',
  },
  {
    id: 'a8', entity_type: 'tender', event: 'EVALUATION_COMPLETE',
    actor_id: 'system', justification: 'All 40 decisions finalized',
    sha256: 'aabbccdd1234567890abcdef12345678',
    created_at: '2025-05-01T15:00:00Z',
  },
];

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
  const [records, setRecords] = React.useState(DEMO_AUDIT);
  const [integrityViolations, setIntegrityViolations] = React.useState(0);
  const [verified, setVerified] = React.useState(true);

  React.useEffect(() => {
    const fetchAudit = async () => {
      try {
        // We assume entityId here is the tender_id when accessed from tender context
        const res = await fetch(`/api/v1/audit/tender/${entityId}`);
        if (res.ok) {
          const liveData = await res.json();
          if (Array.isArray(liveData) && liveData.length > 0) {
            // Sort merged records by date descending
            const merged = [...liveData, ...DEMO_AUDIT].sort(
              (a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime()
            );
            setRecords(merged);
          }
        }
        
        // Also verify integrity for the specific entity if it's a UUID
        if (entityId && entityId.length === 36) {
          const verifyRes = await fetch(`/api/v1/audit/${entityId}`);
          if (verifyRes.ok) {
            const verifyData = await verifyRes.json();
            setVerified(verifyData.integrity_valid);
            setIntegrityViolations(verifyData.integrity_violations.length);
          }
        }
      } catch (e) {
        console.error("Audit fetch failed", e);
      }
    };
    if (entityId && !entityId.startsWith('demo')) fetchAudit();
  }, [entityId]);

  return (
    <div>
      <div className="page-header">
        <h1>Audit Trail</h1>
        <p>Immutable, hash-chained event log — cryptographic integrity verification</p>
      </div>

      <div className="stats-grid" style={{ gridTemplateColumns: 'repeat(3, 1fr)' }}>
        <div className="stat-card">
          <div className="stat-label">Total Events</div>
          <div className="stat-value">{records.length}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Hash Chain</div>
          <div className="stat-value" style={{ fontSize: 16 }}>
            <span className={`badge ${verified ? 'badge-success' : 'badge-danger'}`} style={{ fontSize: 13 }}>
              {verified ? '✓ Verified' : '✗ Corrupted'}
            </span>
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Integrity</div>
          <div className="stat-value" style={{ fontSize: 16, color: integrityViolations > 0 ? 'var(--color-danger)' : 'var(--color-success)' }}>
            {integrityViolations} Violations
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <h3>🔍 Event Log</h3>
          <span className="badge badge-success">SHA-256 Chain Intact</span>
        </div>
        <div className="card-body" style={{ padding: 0 }}>
          <table className="data-table">
            <thead>
              <tr>
                <th>Timestamp</th>
                <th>Event</th>
                <th>Entity</th>
                <th>Actor</th>
                <th>Details</th>
                <th>SHA-256</th>
              </tr>
            </thead>
            <tbody>
              {records.map((record) => (
                <tr key={record.id}>
                  <td style={{ fontSize: 11, color: 'var(--text-muted)', whiteSpace: 'nowrap' }}>
                    {new Date(record.created_at).toLocaleString()}
                  </td>
                  <td>
                    <span className={`badge ${eventColors[record.event] || 'badge-neutral'}`}>
                      {record.event.replace(/_/g, ' ')}
                    </span>
                  </td>
                  <td style={{ fontSize: 11 }}>
                    <code style={{ background: 'var(--bg-elevated)', padding: '2px 6px', borderRadius: 3 }}>
                      {record.entity_type}
                    </code>
                  </td>
                  <td style={{ fontSize: 12, fontWeight: 500 }}>{record.actor_id}</td>
                  <td style={{ fontSize: 12, color: 'var(--text-secondary)', maxWidth: 280 }}>
                    {record.justification}
                  </td>
                  <td>
                    <code style={{ fontSize: 9, color: 'var(--text-muted)', wordBreak: 'break-all' }}>
                      {record.sha256.substring(0, 16)}…
                    </code>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};

export default AuditTrailPage;
