import React from 'react';
import { Link, useParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { getTenderStatus } from '../api/tenders';

const EvaluationStatusPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const { data, isLoading, isError } = useQuery({
    queryKey: ['tender-status', id],
    queryFn: () => getTenderStatus(id || ''),
    enabled: Boolean(id),
    refetchInterval: 3_000,
  });

  const progress = Number(data?.progress_pct || 0);
  const status = String(data?.status || 'UPLOADED');
  const isComplete = status === 'COMPLETE';
  const total = Number(data?.decisions_total || 0);
  const done = Number(data?.decisions_done || 0);
  const docsTotal = Number(data?.documents_total || 0);
  const docsProcessed = Number(data?.documents_processed || 0);
  const extractionsDone = Number(data?.extractions_done || 0);
  const extractionsTotal = Number(data?.extractions_total || 0);
  const currentStage = String(data?.current_stage || 'Tender intake');
  const statusMessage = String(data?.status_message || 'Waiting for pipeline status.');
  const documentStatusCounts = (data?.document_status_counts || {}) as Record<string, number>;
  const stageProgress = [
    { label: 'Tender Ready', active: ['READY', 'EVALUATING', 'COMPLETE'].includes(status) },
    { label: 'Bidder OCR', active: docsTotal > 0, detail: `${docsProcessed}/${docsTotal} processed` },
    { label: 'LLM Extraction', active: extractionsDone > 0, detail: `${extractionsDone}/${extractionsTotal}` },
    { label: 'Rules Engine', active: done > 0, detail: `${done}/${total}` },
    { label: 'Review/Report', active: isComplete },
  ];

  return (
    <div>
      <div className="page-header page-header-row">
        <div>
          <h1>Evaluation Status</h1>
          <p>{data?.name ? String(data.name) : 'Live backend evaluation status'}</p>
        </div>
        <Link to={`/tenders/${id}`} className="btn btn-secondary">Tender Detail</Link>
      </div>

      <section className="card status-panel">
        <div className="card-body">
          {isLoading ? (
            <div className="loading-spinner"><div className="spinner" /></div>
          ) : isError ? (
            <div className="empty-state">
              <h3>Status unavailable</h3>
              <p>The API did not return evaluation status for this tender.</p>
            </div>
          ) : (
            <>
              <div className="progress-summary">
                <div>
                  <span className={`badge ${isComplete ? 'badge-success' : 'badge-info'}`}>{status}</span>
                  <h2>{done} of {total} decisions complete</h2>
                  <p>{statusMessage}</p>
                  <strong className="stage-label">{currentStage}</strong>
                </div>
                <div className="progress-ring" style={{ ['--progress' as string]: `${progress}` }}>
                  <span>{Math.round(progress)}%</span>
                </div>
              </div>

              <div className="progress-track">
                <div className="progress-fill" style={{ width: `${Math.min(progress, 100)}%` }} />
              </div>

              <div className="pipeline-grid">
                {stageProgress.map((stage, index) => (
                  <div key={stage.label} className={`pipeline-step ${stage.active ? 'active' : ''}`}>
                    <span>{index + 1}</span>
                    <strong>{stage.label}</strong>
                    {stage.detail && <small>{stage.detail}</small>}
                  </div>
                ))}
              </div>

              <div className="agent-activity status-activity">
                <div>
                  <span className="eyebrow">Real pipeline</span>
                  <h3>Agents are processing uploaded evidence</h3>
                  <p>No synthetic decisions are created. Verdicts appear only after OCR, extraction, and rule routing write database records.</p>
                </div>
                <div className="agent-log">
                  <span>OCR agent: {docsProcessed}/{docsTotal} bidder documents processed</span>
                  <span>LLM extraction agent: {extractionsDone}/{extractionsTotal} criterion facts extracted</span>
                  <span>Rule agent: {done}/{total} decisions created</span>
                  <span>Document states: {Object.entries(documentStatusCounts).map(([key, value]) => `${key} ${value}`).join(', ') || 'none'}</span>
                  <strong>{currentStage}</strong>
                </div>
              </div>

              <div className="action-row">
                <Link to={`/tenders/${id}/matrix`} className="btn btn-primary">Open Matrix</Link>
                <Link to="/review" className="btn btn-secondary">Review Queue</Link>
              </div>
            </>
          )}
        </div>
      </section>
    </div>
  );
};

export default EvaluationStatusPage;
