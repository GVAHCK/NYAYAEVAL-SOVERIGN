import React from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { listTenders, TenderResponse } from '../api/tenders';

const statusClasses: Record<string, string> = {
  UPLOADED: 'badge-neutral',
  PROCESSING: 'badge-info',
  READY: 'badge-warning',
  EVALUATING: 'badge-info',
  COMPLETE: 'badge-success',
};

const pipelineStages = [
  'Tender intake',
  'Criteria extraction',
  'Bidder onboarding',
  'AI evaluation',
  'Human review',
];

const DashboardMetric: React.FC<{ label: string; value: string | number; tone?: string; detail: string }> = ({ label, value, tone = '', detail }) => (
  <article className={`metric-card ${tone}`}>
    <span className="metric-label">{label}</span>
    <strong className="metric-value">{value}</strong>
    <span className="metric-detail">{detail}</span>
  </article>
);

const StatusChip: React.FC<{ status: string }> = ({ status }) => (
  <span className={`badge ${statusClasses[status] || 'badge-neutral'}`}>{status}</span>
);

const TenderTable: React.FC<{
  tenders: TenderResponse[];
  isLoading: boolean;
  isError: boolean;
  onRefresh: () => void;
}> = ({ tenders, isLoading, isError, onRefresh }) => (
  <section className="dashboard-panel tender-panel">
    <div className="panel-header">
      <div>
        <span className="eyebrow">Live registry</span>
        <h2>Tender Evaluation Queue</h2>
      </div>
      <button className="btn btn-secondary btn-sm" onClick={onRefresh}>Refresh</button>
    </div>
    <div className="card-body flush">
      {isLoading ? (
        <div className="loading-spinner"><div className="spinner" /></div>
      ) : isError ? (
        <div className="empty-state">
          <h3>Backend is not reachable</h3>
          <p>Start the API service and refresh to load live CRPF tender data.</p>
        </div>
      ) : tenders.length === 0 ? (
        <div className="empty-state">
          <h3>No tenders in evaluation</h3>
          <p>Upload the CRPF tender PDF to extract criteria and begin the live workflow.</p>
          <Link to="/tenders/new" className="btn btn-primary">Upload Tender</Link>
        </div>
      ) : (
        <table className="data-table advanced-table">
          <thead>
            <tr>
              <th>Tender</th>
              <th>Department</th>
              <th>Reference</th>
              <th>Status</th>
              <th>Criteria</th>
              <th>Bidders</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {tenders.map((tender) => (
              <tr key={tender.id}>
                <td>
                  <Link className="table-link tender-name" to={`/tenders/${tender.id}`}>{tender.name}</Link>
                  <span className="table-subtext">Created {new Date(tender.created_at).toLocaleDateString()}</span>
                </td>
                <td>{tender.department}</td>
                <td><code>{tender.reference_number}</code></td>
                <td><StatusChip status={tender.status} /></td>
                <td>{tender.criteria_count}</td>
                <td>{tender.bidder_count}</td>
                <td className="table-actions">
                  <Link to={`/tenders/${tender.id}`} className="btn btn-secondary btn-sm">Open</Link>
                  <Link to={`/tenders/${tender.id}/matrix`} className="btn btn-secondary btn-sm">Matrix</Link>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  </section>
);

const DashboardPage: React.FC = () => {
  const { data: tenders = [], isLoading, isError, refetch } = useQuery({
    queryKey: ['tenders'],
    queryFn: () => listTenders({ limit: 50 }),
    refetchInterval: 10_000,
  });

  const readyTenders = tenders.filter((tender) => tender.status === 'READY').length;
  const evaluatingTenders = tenders.filter((tender) => tender.status === 'EVALUATING').length;
  const completeTenders = tenders.filter((tender) => tender.status === 'COMPLETE').length;
  const totalBidders = tenders.reduce((sum, tender) => sum + tender.bidder_count, 0);
  const totalCriteria = tenders.reduce((sum, tender) => sum + tender.criteria_count, 0);
  const completionRate = tenders.length ? Math.round((completeTenders / tenders.length) * 100) : 0;
  const latestTender = tenders[0];

  return (
    <div className="dashboard-page">
      <section className="dashboard-hero">
        <div className="hero-copy">
          <span className="eyebrow">CRPF tender evaluation</span>
          <h1>Operational command dashboard for sovereign procurement decisions.</h1>
          <p>
            Track live tender intake, extracted eligibility criteria, bidder submissions, automated verdicts,
            fraud routing, and human review from one structured workspace.
          </p>
          <div className="hero-actions">
            <Link to="/tenders/new" className="btn btn-primary">New Tender</Link>
            <Link to="/review" className="btn btn-secondary">Review Queue</Link>
          </div>
        </div>
        <div className="hero-signal-panel">
          <span>Readiness</span>
          <strong>{completionRate}%</strong>
          <div className="hero-meter"><span style={{ width: `${completionRate}%` }} /></div>
          <p>{latestTender ? latestTender.name : 'No active tender loaded yet'}</p>
        </div>
      </section>

      <section className="metric-grid">
        <DashboardMetric label="Tenders" value={tenders.length} detail={`${readyTenders} ready for evaluation`} />
        <DashboardMetric label="Evaluating" value={evaluatingTenders} tone="metric-accent" detail="Active AI pipeline runs" />
        <DashboardMetric label="Bidders" value={totalBidders} detail="Registered across live tenders" />
        <DashboardMetric label="Criteria" value={totalCriteria} tone="metric-warning" detail="Extracted from tender PDFs" />
      </section>

      <section className="dashboard-grid">
        <div className="dashboard-panel">
          <div className="panel-header">
            <div>
              <span className="eyebrow">Workflow</span>
              <h2>Evaluation Pipeline</h2>
            </div>
            <span className="badge badge-info">Live</span>
          </div>
          <div className="pipeline-list">
            {pipelineStages.map((stage, index) => (
              <div key={stage} className="pipeline-item">
                <span>{index + 1}</span>
                <div>
                  <strong>{stage}</strong>
                  <p>{index < 2 ? 'Document intelligence layer' : index < 4 ? 'Decision automation layer' : 'Governance layer'}</p>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="dashboard-panel risk-panel">
          <div className="panel-header">
            <div>
              <span className="eyebrow">Risk focus</span>
              <h2>Review Attention</h2>
            </div>
          </div>
          <div className="risk-stack">
            <div><span>Evaluation completion</span><strong>{completionRate}%</strong></div>
            <div><span>Pending tender readiness</span><strong>{readyTenders}</strong></div>
            <div><span>AI runs active</span><strong>{evaluatingTenders}</strong></div>
          </div>
        </div>
      </section>

      <TenderTable tenders={tenders} isLoading={isLoading} isError={isError} onRefresh={() => refetch()} />
    </div>
  );
};

export default DashboardPage;
