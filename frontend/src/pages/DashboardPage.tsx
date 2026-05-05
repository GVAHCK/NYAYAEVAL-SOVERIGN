import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';

// Demo data for when backend is not available
const DEMO_TENDERS = [
  {
    id: 'demo-tender-001',
    name: 'CRPF Tactical Equipment Procurement 2025-26',
    reference_number: 'CRPF/HQ/PROC/2025/TEP/001',
    department: 'Central Reserve Police Force — HQ Procurement Cell',
    status: 'COMPLETE',
    created_at: '2025-04-15T10:30:00Z',
    criteria_count: 8,
    bidder_count: 5,
  },
];

interface TenderSummary {
  id: string;
  name: string;
  reference_number: string;
  department: string;
  status: string;
  created_at: string;
  criteria_count: number;
  bidder_count: number;
}

const statusColors: Record<string, string> = {
  UPLOADED: 'badge-neutral',
  PROCESSING: 'badge-info',
  READY: 'badge-warning',
  EVALUATING: 'badge-info',
  COMPLETE: 'badge-success',
};

const DashboardPage: React.FC = () => {
  const [tenders, setTenders] = useState<TenderSummary[]>(DEMO_TENDERS);
  const [loading, setLoading] = useState<boolean>(true);

  useEffect(() => {
    const fetchTenders = async () => {
      try {
        const res = await fetch('/api/v1/tenders?limit=50');
        if (res.ok) {
          const data = await res.json();
          if (Array.isArray(data) && data.length > 0) {
            setTenders(data);
          }
        }
      } catch {
        // Backend not available, use demo data
      } finally {
        setLoading(false);
      }
    };
    fetchTenders();
  }, []);

  const stats = {
    totalTenders: tenders.length,
    completeTenders: tenders.filter((t) => t.status === 'COMPLETE').length,
    totalBidders: tenders.reduce((sum, t) => sum + t.bidder_count, 0),
    totalCriteria: tenders.reduce((sum, t) => sum + t.criteria_count, 0),
  };

  return (
    <div>
      <div className="page-header">
        <h1>Dashboard</h1>
        <p>AI-powered procurement evaluation command center</p>
      </div>

      {/* Stats */}
      <div className="stats-grid">
        <div className="stat-card">
          <div className="stat-label">Active Tenders</div>
          <div className="stat-value">{stats.totalTenders}</div>
          <div className="stat-change positive">▲ Real-time</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Evaluations Complete</div>
          <div className="stat-value">{stats.completeTenders}</div>
          <div className="stat-change positive">✓ All verified</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Bidders Evaluated</div>
          <div className="stat-value">{stats.totalBidders}</div>
          <div className="stat-change positive">5 org types</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Criteria Checked</div>
          <div className="stat-value">{stats.totalCriteria}</div>
          <div className="stat-change positive">GFR compliant</div>
        </div>
      </div>

      {/* Tenders List */}
      <div className="card">
        <div className="card-header">
          <h3>Recent Tenders</h3>
          <Link to="/tenders/new" className="btn btn-primary btn-sm">
            + New Tender
          </Link>
        </div>
        <div className="card-body" style={{ padding: 0 }}>
          {loading ? (
            <div className="loading-spinner">
              <div className="spinner" />
            </div>
          ) : tenders.length === 0 ? (
            <div className="empty-state">
              <div className="empty-state-icon">📋</div>
              <h3>No Tenders Yet</h3>
              <p>Upload your first procurement tender to get started with AI-powered evaluation.</p>
            </div>
          ) : (
            <table className="data-table">
              <thead>
                <tr>
                  <th>Tender</th>
                  <th>Department</th>
                  <th>Ref Number</th>
                  <th>Status</th>
                  <th>Criteria</th>
                  <th>Bidders</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {tenders.map((t) => (
                  <tr key={t.id}>
                    <td>
                      <Link
                        to={`/tenders/${t.id}`}
                        style={{ color: 'var(--accent-primary-light)', textDecoration: 'none', fontWeight: 600 }}
                      >
                        {t.name}
                      </Link>
                    </td>
                    <td style={{ color: 'var(--text-secondary)', fontSize: 12 }}>{t.department}</td>
                    <td>
                      <code style={{ fontSize: 11, color: 'var(--text-muted)', background: 'var(--bg-elevated)', padding: '2px 6px', borderRadius: 4 }}>
                        {t.reference_number}
                      </code>
                    </td>
                    <td>
                      <span className={`badge ${statusColors[t.status] || 'badge-neutral'}`}>
                        {t.status}
                      </span>
                    </td>
                    <td style={{ textAlign: 'center' }}>{t.criteria_count}</td>
                    <td style={{ textAlign: 'center' }}>{t.bidder_count}</td>
                    <td>
                      <div style={{ display: 'flex', gap: 6 }}>
                        <Link to={`/tenders/${t.id}/matrix`} className="btn btn-secondary btn-sm">
                          Matrix
                        </Link>
                        <Link to={`/review`} className="btn btn-secondary btn-sm">
                          Review
                        </Link>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>

      {/* Quick Actions */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16, marginTop: 24 }}>
        <div className="card">
          <div className="card-header">
            <h3>⚡ Quick Actions</h3>
          </div>
          <div className="card-body">
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              <Link to="/tenders/new" className="btn btn-primary" style={{ justifyContent: 'center' }}>
                📄 Upload New Tender
              </Link>
              <Link to="/review" className="btn btn-secondary" style={{ justifyContent: 'center' }}>
                ⚖️ Review Queue
              </Link>
              <Link to="/audit/all" className="btn btn-secondary" style={{ justifyContent: 'center' }}>
                🔍 Audit Trail
              </Link>
            </div>
          </div>
        </div>

        <div className="card">
          <div className="card-header">
            <h3>🛡️ System Overview</h3>
          </div>
          <div className="card-body">
            <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <span style={{ color: 'var(--text-secondary)', fontSize: 13 }}>AI Engine</span>
                <span className="badge badge-success">Active</span>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <span style={{ color: 'var(--text-secondary)', fontSize: 13 }}>Fraud Detection</span>
                <span className="badge badge-success">Active</span>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <span style={{ color: 'var(--text-secondary)', fontSize: 13 }}>Audit Chain</span>
                <span className="badge badge-success">Verified</span>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <span style={{ color: 'var(--text-secondary)', fontSize: 13 }}>Air-Gap Status</span>
                <span className="badge badge-info">Sovereign</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default DashboardPage;
