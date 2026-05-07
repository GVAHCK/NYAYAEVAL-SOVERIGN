import React, { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { approveDecision, getDecision, overrideDecision, rejectDecision } from '../api/review';

const verdictClasses: Record<string, string> = {
  ELIGIBLE: 'verdict-eligible',
  NOT_ELIGIBLE: 'verdict-not-eligible',
  NEEDS_REVIEW: 'verdict-needs-review',
  EXEMPT: 'verdict-exempt',
};

const ReviewDashboardPage: React.FC = () => {
  const { decisionId } = useParams<{ decisionId: string }>();
  const queryClient = useQueryClient();
  const [overrideVerdict, setOverrideVerdict] = useState('ELIGIBLE');
  const [justification, setJustification] = useState('');

  const decisionQuery = useQuery({
    queryKey: ['decision', decisionId],
    queryFn: () => getDecision(decisionId || ''),
    enabled: Boolean(decisionId),
  });

  const approve = useMutation({
    mutationFn: () => approveDecision(decisionId || ''),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['decision', decisionId] }),
  });
  const reject = useMutation({
    mutationFn: () => rejectDecision(decisionId || '', justification),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['decision', decisionId] }),
  });
  const override = useMutation({
    mutationFn: () => overrideDecision(decisionId || '', overrideVerdict, justification),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['decision', decisionId] }),
  });

  const decision = decisionQuery.data;

  return (
    <div>
      <div className="page-header page-header-row">
        <div>
          <h1>Decision Review</h1>
          <p>{decision ? `${decision.bidder_name} | ${decision.criterion_text}` : 'Live decision detail'}</p>
        </div>
        <Link to="/review" className="btn btn-secondary">Back to Queue</Link>
      </div>

      {decisionQuery.isLoading ? (
        <div className="loading-spinner"><div className="spinner" /></div>
      ) : decisionQuery.isError || !decision ? (
        <div className="empty-state"><h3>Decision unavailable</h3><p>The backend did not return this decision.</p></div>
      ) : (
        <>
          <div className="stats-grid">
            <div className="stat-card"><div className="stat-label">Verdict</div><span className={`badge ${verdictClasses[decision.verdict] || 'badge-neutral'}`}>{decision.verdict.replace('_', ' ')}</span></div>
            <div className="stat-card"><div className="stat-label">Fraud Score</div><div className={`stat-value ${decision.fraud_score >= 0.7 ? 'danger' : ''}`}>{Math.round(decision.fraud_score * 100)}%</div></div>
            <div className="stat-card"><div className="stat-label">Routing</div><div className="stat-value small">{decision.routing}</div></div>
            <div className="stat-card"><div className="stat-label">Rule</div><div className="stat-value small">{decision.rule_applied || 'Not set'}</div></div>
          </div>

          <div className="workspace-grid">
            <section className="card">
              <div className="card-header"><h3>Decision Evidence</h3></div>
              <div className="card-body form-stack">
                <div><label>Bidder</label><p>{decision.bidder_name}</p></div>
                <div><label>Criterion</label><p>{decision.criterion_text}</p></div>
                <div><label>Policy Applied</label><p>{decision.policy_applied || 'No policy adjustment'}</p></div>
                <div><label>Effective Threshold</label><p>{decision.effective_threshold ?? 'Not available'}</p></div>
              </div>
            </section>

            <section className="card">
              <div className="card-header"><h3>Reviewer Action</h3></div>
              <div className="card-body form-stack">
                <textarea value={justification} onChange={(e) => setJustification(e.target.value)} rows={4} placeholder="Justification for rejection or override" />
                <div className="form-row">
                  <select value={overrideVerdict} onChange={(e) => setOverrideVerdict(e.target.value)}>
                    <option value="ELIGIBLE">Eligible</option>
                    <option value="NOT_ELIGIBLE">Not eligible</option>
                    <option value="NEEDS_REVIEW">Needs review</option>
                    <option value="EXEMPT">Exempt</option>
                  </select>
                  <button className="btn btn-secondary" disabled={justification.length < 5 || override.isPending} onClick={() => override.mutate()}>Override</button>
                </div>
                <div className="action-row">
                  <button className="btn btn-success" disabled={approve.isPending} onClick={() => approve.mutate()}>Approve</button>
                  <button className="btn btn-secondary" disabled={justification.length < 5 || reject.isPending} onClick={() => reject.mutate()}>Reject</button>
                </div>
              </div>
            </section>
          </div>
        </>
      )}
    </div>
  );
};

export default ReviewDashboardPage;
