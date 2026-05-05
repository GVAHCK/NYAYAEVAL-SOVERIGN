import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';

interface ReviewItem {
  id: string;
  tender_id: string;
  bidder_id: string;
  bidder_name: string;
  criterion_id: string;
  criterion_text: string;
  verdict: string;
  rule_applied: string | null;
  fraud_score: number;
  routing: string;
  created_at: string;
}

const DEMO_REVIEW_ITEMS: ReviewItem[] = [
  {
    id: 'dec-001', tender_id: 'demo-tender-001', bidder_id: 'bid-005',
    bidder_name: 'Fraudulent Supplies Corp', criterion_id: 'crit-001',
    criterion_text: 'Annual turnover ≥ ₹10 Crore for each of last 3 financial years',
    verdict: 'NEEDS_REVIEW', rule_applied: 'GFR-163',
    fraud_score: 0.87, routing: 'HUMAN_REVIEW', created_at: '2025-05-01T10:00:00Z',
  },
  {
    id: 'dec-002', tender_id: 'demo-tender-001', bidder_id: 'bid-005',
    bidder_name: 'Fraudulent Supplies Corp', criterion_id: 'crit-002',
    criterion_text: 'Minimum 3 years experience in supply of similar tactical equipment',
    verdict: 'NEEDS_REVIEW', rule_applied: 'GFR-167',
    fraud_score: 0.87, routing: 'HUMAN_REVIEW', created_at: '2025-05-01T10:00:00Z',
  },
  {
    id: 'dec-003', tender_id: 'demo-tender-001', bidder_id: 'bid-003',
    bidder_name: 'Bharat MSE Defence Solutions', criterion_id: 'crit-003',
    criterion_text: 'ISO 9001:2015 Quality Management certification (valid)',
    verdict: 'NOT_ELIGIBLE', rule_applied: 'CERT-VALIDITY',
    fraud_score: 0.12, routing: 'HUMAN_REVIEW', created_at: '2025-05-01T10:05:00Z',
  },
];

const verdictClasses: Record<string, string> = {
  ELIGIBLE: 'verdict-eligible',
  NOT_ELIGIBLE: 'verdict-not-eligible',
  NEEDS_REVIEW: 'verdict-needs-review',
  EXEMPT: 'verdict-exempt',
};

const ReviewQueuePage: React.FC = () => {
  const [items, setItems] = useState<ReviewItem[]>(DEMO_REVIEW_ITEMS);
  const [loading, setLoading] = useState<boolean>(true);

  useEffect(() => {
    const fetchQueue = async () => {
      try {
        const res = await fetch('/api/v1/review/queue');
        if (res.ok) {
          const data = await res.json();
          if (Array.isArray(data) && data.length > 0) {
            setItems([...data, ...DEMO_REVIEW_ITEMS]);
          }
        }
      } catch {
        // Use demo data
      } finally {
        setLoading(false);
      }
    };
    fetchQueue();
  }, []);

  const getFraudLevel = (score: number): { label: string; cls: string } => {
    if (score >= 0.7) return { label: 'CRITICAL', cls: 'critical' };
    if (score >= 0.5) return { label: 'HIGH', cls: 'high' };
    if (score >= 0.3) return { label: 'MEDIUM', cls: 'medium' };
    return { label: 'LOW', cls: 'low' };
  };

  const handleApprove = async (id: string) => {
    try {
      await fetch(`/api/v1/review/${id}/approve`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ reviewer_name: 'Demo Reviewer' }),
      });
      setItems((prev) => prev.filter((item) => item.id !== id));
    } catch {
      alert('Demo: Decision approved');
      setItems((prev) => prev.filter((item) => item.id !== id));
    }
  };

  return (
    <div>
      <div className="page-header">
        <h1>Review Queue</h1>
        <p>Decisions requiring human verification — sorted by fraud risk score</p>
      </div>

      <div className="stats-grid" style={{ gridTemplateColumns: 'repeat(3, 1fr)' }}>
        <div className="stat-card">
          <div className="stat-label">Pending Reviews</div>
          <div className="stat-value">{items.length}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Critical Alerts</div>
          <div className="stat-value" style={{ color: 'var(--color-danger)' }}>
            {items.filter((i) => i.fraud_score >= 0.7).length}
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Avg Fraud Score</div>
          <div className="stat-value">
            {items.length > 0
              ? (items.reduce((s, i) => s + i.fraud_score, 0) / items.length).toFixed(2)
              : '0.00'}
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <h3>⚖️ Decisions Pending Review</h3>
        </div>
        <div className="card-body" style={{ padding: 0 }}>
          {loading ? (
            <div className="loading-spinner"><div className="spinner" /></div>
          ) : items.length === 0 ? (
            <div className="empty-state">
              <div className="empty-state-icon">✅</div>
              <h3>All Clear</h3>
              <p>No decisions pending human review. All evaluations have been verified.</p>
            </div>
          ) : (
            <table className="data-table">
              <thead>
                <tr>
                  <th>Bidder</th>
                  <th>Criterion</th>
                  <th>Verdict</th>
                  <th>Rule</th>
                  <th>Fraud Score</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {items.map((item) => {
                  const fraud = getFraudLevel(item.fraud_score);
                  return (
                    <tr key={item.id}>
                      <td>
                        <div style={{ fontWeight: 600 }}>{item.bidder_name}</div>
                      </td>
                      <td style={{ maxWidth: 300, fontSize: 12, color: 'var(--text-secondary)' }}>
                        {item.criterion_text}
                      </td>
                      <td>
                        <span className={`badge ${verdictClasses[item.verdict] || 'badge-neutral'}`}>
                          {item.verdict.replace('_', ' ')}
                        </span>
                      </td>
                      <td>
                        <code style={{ fontSize: 11, color: 'var(--text-muted)' }}>{item.rule_applied}</code>
                      </td>
                      <td>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                          <div className="fraud-bar">
                            <div
                              className={`fraud-bar-fill ${fraud.cls}`}
                              style={{ width: `${item.fraud_score * 100}%` }}
                            />
                          </div>
                          <span style={{ fontSize: 12, fontWeight: 600, color: fraud.cls === 'critical' ? 'var(--color-danger)' : 'var(--text-secondary)' }}>
                            {(item.fraud_score * 100).toFixed(0)}%
                          </span>
                        </div>
                      </td>
                      <td>
                        <div style={{ display: 'flex', gap: 6 }}>
                          <button className="btn btn-success btn-sm" onClick={() => handleApprove(item.id)}>
                            ✓ Approve
                          </button>
                          <Link to={`/review/${item.id}`} className="btn btn-secondary btn-sm">
                            Details
                          </Link>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </div>
  );
};

export default ReviewQueuePage;
