import React, { useState, useEffect } from 'react';
import { useParams, Link } from 'react-router-dom';

const EvaluationStatusPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const [progress, setProgress] = useState(0);
  const [phase, setPhase] = useState<string>('Initializing');
  const [isComplete, setIsComplete] = useState(false);

  useEffect(() => {
    // Simulate evaluation progress for demo
    const phases = [
      'Initializing AI pipeline...',
      'Processing bidder documents (OCR)...',
      'Layer 1: Regex extraction...',
      'Layer 2: LLM cross-verification...',
      'Layer 3: Ensemble validation...',
      'Running fraud detection...',
      'Computing eligibility verdicts...',
      'Generating audit trail...',
      'Finalizing evaluation...',
      'Evaluation Complete ✓',
    ];

    let step = 0;
    const interval = setInterval(() => {
      if (step >= phases.length) {
        setIsComplete(true);
        clearInterval(interval);
        return;
      }
      setPhase(phases[step]);
      setProgress(Math.min(100, Math.round(((step + 1) / phases.length) * 100)));
      step++;
    }, 800);

    return () => clearInterval(interval);
  }, []);

  return (
    <div>
      <div className="page-header">
        <h1>Evaluation Progress</h1>
        <p>Real-time AI evaluation pipeline status</p>
      </div>

      <div className="card" style={{ maxWidth: 700, margin: '0 auto' }}>
        <div className="card-body" style={{ padding: 32, textAlign: 'center' }}>
          {/* Progress Ring */}
          <div style={{ position: 'relative', width: 160, height: 160, margin: '0 auto 24px' }}>
            <svg width="160" height="160" viewBox="0 0 160 160">
              <circle cx="80" cy="80" r="70" fill="none" stroke="var(--border-color)" strokeWidth="8" />
              <circle
                cx="80" cy="80" r="70" fill="none"
                stroke={isComplete ? 'var(--color-success)' : 'var(--accent-primary)'}
                strokeWidth="8"
                strokeLinecap="round"
                strokeDasharray={`${2 * Math.PI * 70}`}
                strokeDashoffset={`${2 * Math.PI * 70 * (1 - progress / 100)}`}
                transform="rotate(-90 80 80)"
                style={{ transition: 'stroke-dashoffset 0.5s ease' }}
              />
            </svg>
            <div style={{
              position: 'absolute', inset: 0,
              display: 'flex', flexDirection: 'column',
              alignItems: 'center', justifyContent: 'center',
            }}>
              <span style={{ fontSize: 32, fontWeight: 700, color: isComplete ? 'var(--color-success)' : 'var(--text-primary)' }}>
                {progress}%
              </span>
              <span style={{ fontSize: 11, color: 'var(--text-muted)' }}>
                {isComplete ? 'Done' : 'Processing'}
              </span>
            </div>
          </div>

          {/* Phase Label */}
          <div style={{ fontSize: 14, fontWeight: 600, color: isComplete ? 'var(--color-success)' : 'var(--text-primary)', marginBottom: 8 }}>
            {phase}
          </div>

          {/* Progress Bar */}
          <div style={{
            width: '100%', height: 6, background: 'var(--bg-elevated)',
            borderRadius: 'var(--radius-full)', overflow: 'hidden', marginBottom: 24,
          }}>
            <div style={{
              width: `${progress}%`, height: '100%',
              background: isComplete
                ? 'var(--color-success)'
                : 'linear-gradient(90deg, var(--accent-primary), var(--accent-secondary))',
              borderRadius: 'var(--radius-full)',
              transition: 'width 0.5s ease',
            }} />
          </div>

          {/* Pipeline Stages */}
          <div style={{ textAlign: 'left', display: 'flex', flexDirection: 'column', gap: 8, marginBottom: 24 }}>
            {['OCR Processing', 'L1 Regex', 'L2 LLM', 'L3 Ensemble', 'Fraud Detection'].map((stage, i) => (
              <div key={stage} style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                <span style={{
                  width: 20, height: 20, borderRadius: '50%',
                  background: progress > (i + 1) * 18
                    ? 'var(--color-success)'
                    : progress > i * 18
                    ? 'var(--accent-primary)'
                    : 'var(--bg-elevated)',
                  display: 'flex', alignItems: 'center', justifyContent: 'center',
                  fontSize: 10, color: 'white',
                }}>
                  {progress > (i + 1) * 18 ? '✓' : i + 1}
                </span>
                <span style={{ fontSize: 13, color: progress > (i + 1) * 18 ? 'var(--color-success)' : 'var(--text-secondary)' }}>
                  {stage}
                </span>
              </div>
            ))}
          </div>

          {isComplete && (
            <div style={{ display: 'flex', gap: 12, justifyContent: 'center' }}>
              <Link to={`/tenders/${id}/matrix`} className="btn btn-primary" style={{ padding: '10px 24px' }}>
                📊 View Matrix
              </Link>
              <Link to="/review" className="btn btn-secondary" style={{ padding: '10px 24px' }}>
                ⚖️ Review Queue
              </Link>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default EvaluationStatusPage;
