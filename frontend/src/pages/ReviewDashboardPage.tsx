import React from 'react';
import { useParams, Link } from 'react-router-dom';

const ReviewDashboardPage: React.FC = () => {
  const { decisionId } = useParams<{ decisionId: string }>();

  // Demo decision detail
  const decision = {
    id: decisionId || 'dec-001',
    bidder_name: 'Fraudulent Supplies Corp',
    criterion_text: 'Annual turnover ≥ ₹10 Crore for each of last 3 financial years',
    verdict: 'NEEDS_REVIEW',
    rule_applied: 'GFR-163',
    policy_applied: 'THRESHOLD_CHECK',
    fraud_score: 0.87,
    routing: 'HUMAN_REVIEW',
    extraction: {
      raw_value: '₹8.5 Crore (FY23), ₹11.2 Crore (FY22), ₹9.1 Crore (FY21)',
      normalized_value: 85000000,
      confidence_l1: 0.72,
      confidence_l2: 0.65,
      confidence_l3: 0.58,
    },
    fraud_flags: [
      { rule: 'FONT_MISMATCH', severity: 'CRITICAL', evidence: 'Multiple font families detected in financial statement (Calibri + Arial)' },
      { rule: 'METADATA_ANOMALY', severity: 'HIGH', evidence: 'PDF creation date (2025-04-28) after submission deadline (2025-04-25)' },
      { rule: 'VALUE_INCONSISTENCY', severity: 'MEDIUM', evidence: 'Turnover on page 3 (₹8.5Cr) differs from summary (₹10.2Cr)' },
    ],
  };

  const severityColor: Record<string, string> = {
    CRITICAL: 'badge-danger',
    HIGH: 'badge-warning',
    MEDIUM: 'badge-info',
    LOW: 'badge-neutral',
  };

  return (
    <div>
      <div className="page-header">
        <h1>Decision Review</h1>
        <p>Detailed analysis for human reviewer — {decision.bidder_name}</p>
      </div>

      <div className="stats-grid" style={{ gridTemplateColumns: 'repeat(4, 1fr)' }}>
        <div className="stat-card">
          <div className="stat-label">Verdict</div>
          <div><span className="badge verdict-needs-review" style={{ fontSize: 14, padding: '6px 14px' }}>NEEDS REVIEW</span></div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Fraud Score</div>
          <div className="stat-value" style={{ color: 'var(--color-danger)' }}>87%</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Rule Applied</div>
          <div className="stat-value" style={{ fontSize: 16 }}>{decision.rule_applied}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">AI Confidence</div>
          <div className="stat-value" style={{ fontSize: 16, color: 'var(--color-warning)' }}>
            L1: {(decision.extraction.confidence_l1 * 100).toFixed(0)}% | L2: {(decision.extraction.confidence_l2 * 100).toFixed(0)}% | L3: {(decision.extraction.confidence_l3 * 100).toFixed(0)}%
          </div>
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16 }}>
        {/* Extraction Detail */}
        <div className="card">
          <div className="card-header">
            <h3>📄 AI Extraction</h3>
          </div>
          <div className="card-body">
            <div className="form-group">
              <label className="form-label">Criterion</label>
              <p style={{ fontSize: 13 }}>{decision.criterion_text}</p>
            </div>
            <div className="form-group">
              <label className="form-label">Extracted Value (Raw)</label>
              <p style={{ fontSize: 13, color: 'var(--color-warning)', fontWeight: 600 }}>
                {decision.extraction.raw_value}
              </p>
            </div>
            <div className="form-group">
              <label className="form-label">Normalized Value</label>
              <p style={{ fontSize: 13 }}>₹{(decision.extraction.normalized_value / 10000000).toFixed(1)} Crore</p>
            </div>
            <div className="form-group">
              <label className="form-label">Policy</label>
              <code style={{ fontSize: 12, background: 'var(--bg-elevated)', padding: '4px 8px', borderRadius: 4 }}>
                {decision.policy_applied}
              </code>
            </div>
          </div>
        </div>

        {/* Fraud Flags */}
        <div className="card">
          <div className="card-header">
            <h3>🚨 Fraud Detection Flags</h3>
            <span className="badge badge-danger">{decision.fraud_flags.length} Alerts</span>
          </div>
          <div className="card-body" style={{ padding: 0 }}>
            {decision.fraud_flags.map((flag, idx) => (
              <div key={idx} style={{
                padding: '14px 20px',
                borderBottom: '1px solid var(--border-color)',
                display: 'flex', flexDirection: 'column', gap: 6,
              }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <span style={{ fontWeight: 600, fontSize: 13 }}>{flag.rule.replace('_', ' ')}</span>
                  <span className={`badge ${severityColor[flag.severity]}`}>{flag.severity}</span>
                </div>
                <p style={{ fontSize: 12, color: 'var(--text-secondary)', lineHeight: 1.5 }}>{flag.evidence}</p>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Action Buttons */}
      <div className="card" style={{ marginTop: 16 }}>
        <div className="card-body" style={{ display: 'flex', gap: 12, justifyContent: 'center', padding: '20px 24px' }}>
          <button className="btn btn-success" style={{ padding: '10px 32px', fontSize: 14 }}>
            ✓ Approve Decision
          </button>
          <button className="btn btn-danger" style={{ padding: '10px 32px', fontSize: 14 }}>
            ✗ Reject — Mark Not Eligible
          </button>
          <button className="btn btn-secondary" style={{ padding: '10px 32px', fontSize: 14 }}>
            ↻ Override Verdict
          </button>
          <Link to="/review" className="btn btn-secondary" style={{ padding: '10px 32px', fontSize: 14 }}>
            ← Back to Queue
          </Link>
        </div>
      </div>
    </div>
  );
};

export default ReviewDashboardPage;
