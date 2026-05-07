import React from 'react';
import { Link } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { approveDecision, getReviewQueue } from '../api/review';

const verdictClasses: Record<string, string> = {
  ELIGIBLE: 'verdict-eligible',
  NOT_ELIGIBLE: 'verdict-not-eligible',
  NEEDS_REVIEW: 'verdict-needs-review',
  EXEMPT: 'verdict-exempt',
};

const ReviewQueuePage: React.FC = () => {
  const queryClient = useQueryClient();
  const { data: items = [], isLoading, isError } = useQuery({
    queryKey: ['review-queue'],
    queryFn: () => getReviewQueue('', { limit: 100 }),
    refetchInterval: 10_000,
  });

  const approve = useMutation({
    mutationFn: approveDecision,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['review-queue'] }),
  });

  const averageFraud = items.length
    ? items.reduce((sum, item) => sum + item.fraud_score, 0) / items.length
    : 0;

  return (
    <div>
      <div className="page-header">
        <h1>Review Queue</h1>
        <p>Live decisions routed to a human reviewer by the confidence engine.</p>
      </div>

      <div className="stats-grid">
        <div className="stat-card"><div className="stat-label">Pending Reviews</div><div className="stat-value">{items.length}</div></div>
        <div className="stat-card"><div className="stat-label">High Fraud</div><div className="stat-value danger">{items.filter((item) => item.fraud_score >= 0.7).length}</div></div>
        <div className="stat-card"><div className="stat-label">Average Fraud</div><div className="stat-value">{averageFraud.toFixed(2)}</div></div>
      </div>

      <section className="card">
        <div className="card-header"><h3>Pending Decisions</h3></div>
        <div className="card-body flush">
          {isLoading ? (
            <div className="loading-spinner"><div className="spinner" /></div>
          ) : isError ? (
            <div className="empty-state"><h3>Queue unavailable</h3><p>The review API did not respond.</p></div>
          ) : items.length === 0 ? (
            <div className="empty-state"><h3>No pending review</h3><p>Decisions will appear here when evaluation routes them to a reviewer.</p></div>
          ) : (
            <table className="data-table">
              <thead>
                <tr><th>Bidder</th><th>Criterion</th><th>Verdict</th><th>Routing</th><th>Fraud</th><th>Actions</th></tr>
              </thead>
              <tbody>
                {items.map((item) => (
                  <tr key={item.id}>
                    <td><strong>{item.bidder_name}</strong></td>
                    <td>{item.criterion_text}</td>
                    <td><span className={`badge ${verdictClasses[item.verdict] || 'badge-neutral'}`}>{item.verdict.replace('_', ' ')}</span></td>
                    <td><span className="badge badge-info">{item.routing}</span></td>
                    <td>
                      <div className="fraud-bar"><div className={`fraud-bar-fill ${item.fraud_score >= 0.7 ? 'critical' : item.fraud_score >= 0.3 ? 'medium' : 'low'}`} style={{ width: `${item.fraud_score * 100}%` }} /></div>
                    </td>
                    <td className="table-actions">
                      <button className="btn btn-success btn-sm" disabled={approve.isPending} onClick={() => approve.mutate(item.id)}>Approve</button>
                      <Link to={`/review/${item.id}`} className="btn btn-secondary btn-sm">Details</Link>
                    </td>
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

export default ReviewQueuePage;
