import React, { useState, useEffect } from 'react';
import { useParams, Link } from 'react-router-dom';

const DEMO_TENDER = {
  tender: {
    id: 'demo-tender-001',
    name: 'CRPF Tactical Equipment Procurement 2025-26',
    reference_number: 'CRPF/HQ/PROC/2025/TEP/001',
    department: 'Central Reserve Police Force — HQ Procurement Cell',
    status: 'COMPLETE',
    created_at: '2025-04-15T10:30:00Z',
  },
  criteria: [
    { id: 'c1', text: 'Annual turnover ≥ ₹10 Crore for each of last 3 financial years', type: 'NUMERIC_GTE', comparator: '>=', threshold_value: 100000000, mandatory: true },
    { id: 'c2', text: 'Minimum 3 years experience in supply of similar tactical equipment', type: 'NUMERIC_GTE', comparator: '>=', threshold_value: 3, mandatory: true },
    { id: 'c3', text: 'ISO 9001:2015 Quality Management certification (valid)', type: 'BOOLEAN', comparator: '==', threshold_value: 1, mandatory: true },
    { id: 'c4', text: 'Valid GST Registration Certificate', type: 'BOOLEAN', comparator: '==', threshold_value: 1, mandatory: true },
    { id: 'c5', text: 'Self-declaration: Not blacklisted by any Central/State Govt body', type: 'TEXT_PRESENCE', comparator: 'contains', threshold_value: null, mandatory: true },
    { id: 'c6', text: 'Company incorporated before January 1, 2020', type: 'DATE_AFTER', comparator: 'before', threshold_value: null, mandatory: true },
    { id: 'c7', text: 'Earnest Money Deposit (EMD) = 2% of bid value (max ₹5 Lakh)', type: 'NUMERIC_LTE', comparator: '<=', threshold_value: 500000, mandatory: true },
    { id: 'c8', text: 'Monthly production/supply capacity ≥ 500 units', type: 'NUMERIC_GTE', comparator: '>=', threshold_value: 500, mandatory: false },
  ],
};

const DEMO_BIDDERS = [
  { id: 'b1', name: 'Sharma Defence & Security Pvt Ltd', org_type: 'GENERAL' },
  { id: 'b2', name: 'Kapoor Tactical Equipments LLP', org_type: 'GENERAL' },
  { id: 'b3', name: 'Bharat MSE Defence Solutions', org_type: 'MSE' },
  { id: 'b4', name: 'SecureTech Innovations (DPIIT Startup)', org_type: 'STARTUP' },
  { id: 'b5', name: 'Fraudulent Supplies Corp', org_type: 'GENERAL' },
];

const TenderDetailPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const [tender, setTender] = useState(DEMO_TENDER);
  const [bidders, setBidders] = useState(DEMO_BIDDERS);

  useEffect(() => {
    const fetchData = async () => {
      try {
        const res = await fetch(`/api/v1/tenders/${id}`);
        if (res.ok) setTender(await res.json());
        const bRes = await fetch(`/api/v1/bidders/tenders/${id}/bidders`);
        if (bRes.ok) setBidders(await bRes.json());
      } catch { /* Use demo data */ }
    };
    if (id && !id.startsWith('demo')) fetchData();
  }, [id]);

  const orgTagClass: Record<string, string> = {
    GENERAL: 'org-general',
    MSE: 'org-mse',
    STARTUP: 'org-startup',
    WOMEN_SHG: 'org-women-shg',
  };

  return (
    <div>
      <div className="page-header">
        <h1>{tender.tender.name}</h1>
        <p>{tender.tender.department} • {tender.tender.reference_number}</p>
      </div>

      <div className="stats-grid" style={{ gridTemplateColumns: 'repeat(4, 1fr)' }}>
        <div className="stat-card">
          <div className="stat-label">Status</div>
          <div className="stat-value" style={{ fontSize: 18 }}>
            <span className={`badge ${tender.tender.status === 'COMPLETE' ? 'badge-success' : 'badge-info'}`}>
              {tender.tender.status}
            </span>
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Criteria</div>
          <div className="stat-value">{tender.criteria.length}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Bidders</div>
          <div className="stat-value">{bidders.length}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Decisions</div>
          <div className="stat-value">{tender.criteria.length * bidders.length}</div>
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16 }}>
        {/* Criteria */}
        <div className="card">
          <div className="card-header">
            <h3>📋 Eligibility Criteria</h3>
          </div>
          <div className="card-body" style={{ padding: 0 }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>#</th>
                  <th>Criterion</th>
                  <th>Type</th>
                  <th>Mandatory</th>
                </tr>
              </thead>
              <tbody>
                {tender.criteria.map((c, i) => (
                  <tr key={c.id}>
                    <td style={{ fontWeight: 600, width: 30 }}>{i + 1}</td>
                    <td style={{ fontSize: 12, lineHeight: 1.5 }}>{c.text}</td>
                    <td><span className="badge badge-info" style={{ fontSize: 10 }}>{c.type}</span></td>
                    <td>{c.mandatory ? <span className="badge badge-danger">Required</span> : <span className="badge badge-neutral">Optional</span>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* Bidders */}
        <div className="card">
          <div className="card-header">
            <h3>🏢 Bidders</h3>
          </div>
          <div className="card-body" style={{ padding: 0 }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Organization Type</th>
                </tr>
              </thead>
              <tbody>
                {bidders.map((b) => (
                  <tr key={b.id}>
                    <td style={{ fontWeight: 600 }}>{b.name}</td>
                    <td><span className={`org-tag ${orgTagClass[b.org_type] || ''}`}>{b.org_type}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div style={{ padding: 16, borderTop: '1px solid var(--border-color)' }}>
            <Link to={`/tenders/${id}/matrix`} className="btn btn-primary" style={{ width: '100%', justifyContent: 'center' }}>
              📊 View Eligibility Matrix
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
};

export default TenderDetailPage;
