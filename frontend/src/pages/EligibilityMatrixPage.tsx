import React from 'react';
import { Link, useParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { apiRequest } from '../api/client';
import { getTender } from '../api/tenders';

interface MatrixResponse {
  status: string;
  pipeline: {
    documents_total: number;
    documents_processed: number;
    document_status_counts: Record<string, number>;
    extractions_done: number;
    extractions_total: number;
    decisions_done: number;
    decisions_total: number;
  };
  bidders: Array<{ id: string; name: string; org_type: string }>;
  criteria: Array<{ id: string; text: string; mandatory: boolean; threshold_value?: number | null }>;
  decisions: Array<{ bidder_id: string; criterion_id: string; verdict: string; fraud_score: number; routing: string }>;
}

const verdictClasses: Record<string, string> = {
  ELIGIBLE: 'verdict-eligible',
  NOT_ELIGIBLE: 'verdict-not-eligible',
  NEEDS_REVIEW: 'verdict-needs-review',
  EXEMPT: 'verdict-exempt',
  PENDING: 'badge-neutral',
};

const EligibilityMatrixPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const tenderQuery = useQuery({
    queryKey: ['tender', id],
    queryFn: () => getTender(id || ''),
    enabled: Boolean(id),
  });
  const matrixQuery = useQuery({
    queryKey: ['matrix', id],
    queryFn: () => apiRequest<MatrixResponse>({ url: `/tenders/${id}/matrix` }),
    enabled: Boolean(id),
    refetchInterval: 5_000,
  });

  const matrix = matrixQuery.data;
  const expectedDecisions = (matrix?.bidders.length || 0) * (matrix?.criteria.length || 0);
  const hasDecisionGap = expectedDecisions > 0 && (matrix?.decisions.length || 0) === 0;
  const tenderStatus = tenderQuery.data?.tender.status || 'UPLOADED';
  const pipeline = matrix?.pipeline;
  const decisionsByKey = new Map(
    matrix?.decisions.map((d) => [`${d.bidder_id}:${d.criterion_id}`, d]) || []
  );

  const overallVerdict = (bidderId: string) => {
    if (!matrix) return 'PENDING';
    let hasPending = false;
    for (const criterion of matrix.criteria) {
      const decision = decisionsByKey.get(`${bidderId}:${criterion.id}`);
      if (!decision) hasPending = true;
      if (criterion.mandatory && decision?.verdict === 'NOT_ELIGIBLE') return 'NOT_ELIGIBLE';
      if (criterion.mandatory && decision?.verdict === 'NEEDS_REVIEW') return 'NEEDS_REVIEW';
    }
    return hasPending ? 'PENDING' : 'ELIGIBLE';
  };

  const counts = matrix?.bidders.reduce(
    (acc, bidder) => {
      acc[overallVerdict(bidder.id)] += 1;
      return acc;
    },
    { ELIGIBLE: 0, NEEDS_REVIEW: 0, NOT_ELIGIBLE: 0, PENDING: 0 } as Record<string, number>
  ) || { ELIGIBLE: 0, NEEDS_REVIEW: 0, NOT_ELIGIBLE: 0, PENDING: 0 };

  return (
    <div>
      <div className="page-header page-header-row">
        <div>
          <h1>Eligibility Matrix</h1>
          <p>{tenderQuery.data?.tender.name || 'Live bidder-by-criterion decision grid'}</p>
        </div>
        <Link to={`/tenders/${id}/evaluate`} className="btn btn-secondary">Status</Link>
      </div>

      <div className="stats-grid">
        <div className="stat-card"><div className="stat-label">Bidders</div><div className="stat-value">{matrix?.bidders.length || 0}</div></div>
        <div className="stat-card"><div className="stat-label">Criteria</div><div className="stat-value">{matrix?.criteria.length || 0}</div></div>
        <div className="stat-card"><div className="stat-label">Eligible</div><div className="stat-value success">{counts.ELIGIBLE}</div></div>
        <div className="stat-card"><div className="stat-label">Needs Review</div><div className="stat-value warning">{counts.NEEDS_REVIEW}</div></div>
      </div>

      <section className="card">
        <div className="card-header">
          <h3>Decision Grid</h3>
          <span className={`badge ${hasDecisionGap ? 'badge-warning' : 'badge-neutral'}`}>
            {matrix?.decisions.length || 0} / {expectedDecisions} decisions
          </span>
        </div>
        <div className="card-body flush">
          {matrixQuery.isLoading ? (
            <div className="loading-spinner"><div className="spinner" /></div>
          ) : matrixQuery.isError ? (
            <div className="empty-state"><h3>Matrix unavailable</h3><p>The backend did not return matrix data.</p></div>
          ) : !matrix || matrix.bidders.length === 0 || matrix.criteria.length === 0 ? (
            <div className="empty-state">
              <h3>Matrix is empty</h3>
              <p>Add bidders, upload submission PDFs, and run evaluation to populate decisions.</p>
              <Link to={`/tenders/${id}`} className="btn btn-primary">Manage Tender</Link>
            </div>
          ) : (
            <div>
              {hasDecisionGap && (
                <div className="agent-activity">
                  <div>
                    <span className="eyebrow">Dynamic workflow</span>
                    <h3>Evaluation agents are waiting for decision records</h3>
                    <p>
                      This is not the review queue. The matrix turns from PENDING to verdicts after extraction and
                      rule-engine decisions are created from real bidder documents.
                    </p>
                  </div>
                  <div className="agent-log">
                    <span>OCR agent: {pipeline?.documents_processed || 0}/{pipeline?.documents_total || 0} bidder documents processed</span>
                    <span>LLM extraction agent: {pipeline?.extractions_done || 0}/{pipeline?.extractions_total || 0} facts extracted</span>
                    <span>Rule agent: {pipeline?.decisions_done || 0}/{pipeline?.decisions_total || expectedDecisions} decisions created</span>
                    <span>Document states: {Object.entries(pipeline?.document_status_counts || {}).map(([key, value]) => `${key} ${value}`).join(', ') || 'none'}</span>
                    <strong>Status: {tenderStatus}</strong>
                  </div>
                </div>
              )}
              <div className="matrix-container">
                <table className="matrix-table">
                  <thead>
                    <tr>
                      <th className="bidder-header">Bidder</th>
                      {matrix.criteria.map((criterion) => (
                        <th key={criterion.id} title={criterion.text}>{criterion.text}</th>
                      ))}
                      <th>Fraud</th>
                      <th>Overall</th>
                    </tr>
                  </thead>
                  <tbody>
                    {matrix.bidders.map((bidder) => {
                      const bidderDecisions = matrix.decisions.filter((d) => d.bidder_id === bidder.id);
                      const fraud = bidderDecisions.length
                        ? bidderDecisions.reduce((sum, d) => sum + (d.fraud_score || 0), 0) / bidderDecisions.length
                        : 0;
                      const overall = overallVerdict(bidder.id);
                      return (
                        <tr key={bidder.id}>
                          <td className="bidder-header">
                            <strong>{bidder.name}</strong>
                            <span className="org-tag">{bidder.org_type}</span>
                          </td>
                          {matrix.criteria.map((criterion) => {
                            const decision = decisionsByKey.get(`${bidder.id}:${criterion.id}`);
                            const verdict = decision?.verdict || 'PENDING';
                            return (
                              <td key={criterion.id}>
                                <span className={`badge ${verdictClasses[verdict] || 'badge-neutral'}`}>
                                  {verdict.replace('_', ' ')}
                                </span>
                              </td>
                            );
                          })}
                          <td>
                            <div className="fraud-bar"><div className={`fraud-bar-fill ${fraud >= 0.7 ? 'critical' : fraud >= 0.3 ? 'medium' : 'low'}`} style={{ width: `${fraud * 100}%` }} /></div>
                          </td>
                          <td><span className={`badge ${verdictClasses[overall] || 'badge-neutral'}`}>{overall.replace('_', ' ')}</span></td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      </section>
    </div>
  );
};

export default EligibilityMatrixPage;
