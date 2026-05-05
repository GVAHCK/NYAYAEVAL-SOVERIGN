import React from 'react';
import { useParams } from 'react-router-dom';

// Full demo matrix data
const DEMO_MATRIX = {
  bidders: [
    { id: 'b1', name: 'Sharma Defence & Security Pvt Ltd', org_type: 'GENERAL' },
    { id: 'b2', name: 'Kapoor Tactical Equipments LLP', org_type: 'GENERAL' },
    { id: 'b3', name: 'Bharat MSE Defence Solutions', org_type: 'MSE' },
    { id: 'b4', name: 'SecureTech Innovations (DPIIT)', org_type: 'STARTUP' },
    { id: 'b5', name: 'Fraudulent Supplies Corp', org_type: 'GENERAL' },
  ],
  criteria: [
    { id: 'c1', text: 'Annual Turnover ≥ ₹10Cr', mandatory: true },
    { id: 'c2', text: '3yr Experience', mandatory: true },
    { id: 'c3', text: 'ISO 9001:2015', mandatory: true },
    { id: 'c4', text: 'GST Registration', mandatory: true },
    { id: 'c5', text: 'Not Blacklisted', mandatory: true },
    { id: 'c6', text: 'Incorporated pre-2020', mandatory: true },
    { id: 'c7', text: 'EMD ≤ ₹5L', mandatory: true },
    { id: 'c8', text: 'Capacity ≥ 500/mo', mandatory: false },
  ],
  // Matrix[bidder_index][criterion_index] = verdict
  verdicts: [
    ['ELIGIBLE', 'ELIGIBLE', 'ELIGIBLE', 'ELIGIBLE', 'ELIGIBLE', 'ELIGIBLE', 'ELIGIBLE', 'ELIGIBLE'],
    ['NOT_ELIGIBLE', 'ELIGIBLE', 'ELIGIBLE', 'ELIGIBLE', 'ELIGIBLE', 'ELIGIBLE', 'ELIGIBLE', 'NOT_ELIGIBLE'],
    ['ELIGIBLE', 'ELIGIBLE', 'NOT_ELIGIBLE', 'ELIGIBLE', 'ELIGIBLE', 'ELIGIBLE', 'ELIGIBLE', 'ELIGIBLE'],
    ['EXEMPT', 'EXEMPT', 'ELIGIBLE', 'ELIGIBLE', 'ELIGIBLE', 'ELIGIBLE', 'EXEMPT', 'ELIGIBLE'],
    ['NEEDS_REVIEW', 'NEEDS_REVIEW', 'NOT_ELIGIBLE', 'ELIGIBLE', 'NOT_ELIGIBLE', 'ELIGIBLE', 'NOT_ELIGIBLE', 'NOT_ELIGIBLE'],
  ],
  fraud_scores: [0.05, 0.08, 0.12, 0.07, 0.87],
};

const verdictSymbol: Record<string, { icon: string; cls: string; label: string }> = {
  ELIGIBLE: { icon: '✓', cls: 'eligible', label: 'Eligible' },
  NOT_ELIGIBLE: { icon: '✗', cls: 'not-eligible', label: 'Not Eligible' },
  NEEDS_REVIEW: { icon: '⚠', cls: 'needs-review', label: 'Review' },
  EXEMPT: { icon: '◈', cls: 'exempt', label: 'Exempt' },
};

const orgBadge: Record<string, string> = {
  GENERAL: 'org-general',
  MSE: 'org-mse',
  STARTUP: 'org-startup',
};

const EligibilityMatrixPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const [matrix, setMatrix] = React.useState(DEMO_MATRIX);

  React.useEffect(() => {
    const fetchData = async () => {
      try {
        const res = await fetch(`/api/v1/tenders/${id}/matrix`);
        if (res.ok) {
          const data = await res.json();
          if (data.bidders && data.bidders.length > 0) {
            const apiCriteria = data.criteria && data.criteria.length > 0 ? data.criteria : DEMO_MATRIX.criteria;
            
            const newVerdicts: string[][] = [];
            const newFraudScores: number[] = [];
            
            data.bidders.forEach((b: any) => {
              const bVerdicts = apiCriteria.map((c: any) => {
                const dec = data.decisions.find((d: any) => d.bidder_id === b.id && d.criterion_id === c.id);
                return dec ? dec.verdict : 'EXEMPT';
              });
              
              const bDecisions = data.decisions.filter((d: any) => d.bidder_id === b.id);
              const fraudScore = bDecisions.length > 0 
                ? bDecisions.reduce((acc: number, d: any) => acc + (d.fraud_score || 0), 0) / bDecisions.length
                : 0;
                
              newVerdicts.push(bVerdicts);
              newFraudScores.push(fraudScore);
            });
            
            DEMO_MATRIX.bidders.forEach((b, i) => {
              // Ensure we only take as many verdicts as there are criteria
              newVerdicts.push(DEMO_MATRIX.verdicts[i].slice(0, apiCriteria.length));
              newFraudScores.push(DEMO_MATRIX.fraud_scores[i]);
            });
            
            setMatrix({
              bidders: [...data.bidders, ...DEMO_MATRIX.bidders],
              criteria: apiCriteria,
              verdicts: newVerdicts,
              fraud_scores: newFraudScores
            });
          }
        }
      } catch (e) {
        console.error(e);
      }
    };
    if (id && !id.startsWith('demo')) fetchData();
  }, [id]);

  const getOverallVerdict = (bidderIdx: number): string => {
    const verdicts = matrix.verdicts[bidderIdx];
    for (let i = 0; i < verdicts.length; i++) {
      if (matrix.criteria[i].mandatory) {
        if (verdicts[i] === 'NOT_ELIGIBLE') return 'NOT ELIGIBLE';
        if (verdicts[i] === 'NEEDS_REVIEW') return 'PENDING REVIEW';
      }
    }
    return 'ELIGIBLE';
  };

  return (
    <div>
      <div className="page-header">
        <h1>Eligibility Matrix</h1>
        <p>CRPF Tactical Equipment Procurement 2025-26 — Cross-reference evaluation grid</p>
      </div>

      {/* Legend */}
      <div className="card" style={{ marginBottom: 16 }}>
        <div className="card-body" style={{ padding: '12px 20px', display: 'flex', gap: 20, alignItems: 'center', flexWrap: 'wrap' }}>
          <span style={{ fontSize: 12, fontWeight: 600, color: 'var(--text-muted)' }}>Legend:</span>
          {Object.entries(verdictSymbol).map(([key, val]) => (
            <span key={key} style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 12 }}>
              <span className={`badge verdict-${key.toLowerCase().replace('_', '-')}`}>
                {val.icon} {val.label}
              </span>
            </span>
          ))}
          <span style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 12, marginLeft: 'auto' }}>
            <span className="badge badge-danger">★ Mandatory</span>
            <span className="badge badge-neutral">Optional</span>
          </span>
        </div>
      </div>

      {/* Matrix */}
      <div className="card">
        <div className="card-body" style={{ padding: 0 }}>
          <div className="matrix-container">
            <table className="matrix-table">
              <thead>
                <tr>
                  <th className="bidder-header" style={{ position: 'sticky', left: 0, zIndex: 2, background: 'var(--bg-elevated)' }}>
                    Bidder / Criterion →
                  </th>
                  {matrix.criteria.map((c) => (
                    <th key={c.id} style={{ minWidth: 100 }}>
                      <div style={{ fontSize: 10, lineHeight: 1.4 }}>
                        {c.text}
                        {c.mandatory && <span style={{ color: 'var(--color-danger)', marginLeft: 3 }}>★</span>}
                      </div>
                    </th>
                  ))}
                  <th style={{ minWidth: 70 }}>Fraud</th>
                  <th style={{ minWidth: 100 }}>Overall</th>
                </tr>
              </thead>
              <tbody>
                {matrix.bidders.map((bidder, bIdx) => {
                  const overall = getOverallVerdict(bIdx);
                  return (
                    <tr key={bidder.id}>
                      <td
                        className="bidder-header"
                        style={{
                          position: 'sticky', left: 0, zIndex: 1,
                          background: 'var(--bg-card)', textAlign: 'left', fontWeight: 600,
                        }}
                      >
                        <div>{bidder.name}</div>
                        <span className={`org-tag ${orgBadge[bidder.org_type] || ''}`}>{bidder.org_type}</span>
                      </td>
                      {matrix.verdicts[bIdx].map((verdict, cIdx) => {
                        const sym = verdictSymbol[verdict] || verdictSymbol['EXEMPT'];
                        return (
                          <td key={cIdx} className={`matrix-cell ${sym.cls}`}>
                            <span
                              className={`badge verdict-${(verdict || 'EXEMPT').toLowerCase().replace('_', '-')}`}
                              style={{ fontSize: 11 }}
                            >
                              {sym.icon}
                            </span>
                          </td>
                        );
                      })}
                      <td>
                        <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 4 }}>
                          <div className="fraud-bar" style={{ width: 50 }}>
                            <div
                              className={`fraud-bar-fill ${matrix.fraud_scores[bIdx] >= 0.7 ? 'critical' : matrix.fraud_scores[bIdx] >= 0.3 ? 'medium' : 'low'}`}
                              style={{ width: `${matrix.fraud_scores[bIdx] * 100}%` }}
                            />
                          </div>
                          <span style={{ fontSize: 10, color: matrix.fraud_scores[bIdx] >= 0.7 ? 'var(--color-danger)' : 'var(--text-muted)' }}>
                            {(matrix.fraud_scores[bIdx] * 100).toFixed(0)}%
                          </span>
                        </div>
                      </td>
                      <td>
                        <span
                          className={`badge ${
                            overall === 'ELIGIBLE' ? 'badge-success' :
                            overall === 'PENDING REVIEW' ? 'badge-warning' : 'badge-danger'
                          }`}
                          style={{ fontSize: 10 }}
                        >
                          {overall}
                        </span>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      {/* Summary Cards */}
      <div className="stats-grid" style={{ marginTop: 16 }}>
        <div className="stat-card">
          <div className="stat-label">Total Decisions</div>
          <div className="stat-value">{matrix.bidders.length * matrix.criteria.length}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Eligible Bidders</div>
          <div className="stat-value" style={{ color: 'var(--color-success)' }}>
            {matrix.bidders.filter((_, i) => getOverallVerdict(i) === 'ELIGIBLE').length}
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Pending Review</div>
          <div className="stat-value" style={{ color: 'var(--color-warning)' }}>
            {matrix.bidders.filter((_, i) => getOverallVerdict(i) === 'PENDING REVIEW').length}
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Not Eligible</div>
          <div className="stat-value" style={{ color: 'var(--color-danger)' }}>
            {matrix.bidders.filter((_, i) => getOverallVerdict(i) === 'NOT ELIGIBLE').length}
          </div>
        </div>
      </div>
    </div>
  );
};

export default EligibilityMatrixPage;
