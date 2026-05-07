import React, { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { createBidder, getBidderDocuments, getTenderBidders, uploadDocument } from '../api/bidders';
import { getTender, startEvaluation } from '../api/tenders';

const statusClasses: Record<string, string> = {
  UPLOADED: 'badge-neutral',
  PROCESSING: 'badge-info',
  READY: 'badge-warning',
  EVALUATING: 'badge-info',
  COMPLETE: 'badge-success',
};

const TenderDetailPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const queryClient = useQueryClient();
  const [newBidderName, setNewBidderName] = useState('');
  const [newBidderType, setNewBidderType] = useState('GENERAL');
  const [registrationNumber, setRegistrationNumber] = useState('');
  const [dpiitNumber, setDpiitNumber] = useState('');
  const [selectedBidderId, setSelectedBidderId] = useState('');
  const [selectedDoc, setSelectedDoc] = useState<File | null>(null);
  const [message, setMessage] = useState('');

  const tenderQuery = useQuery({
    queryKey: ['tender', id],
    queryFn: () => getTender(id || ''),
    enabled: Boolean(id),
    refetchInterval: 8_000,
  });

  const biddersQuery = useQuery({
    queryKey: ['bidders', id],
    queryFn: () => getTenderBidders(id || ''),
    enabled: Boolean(id),
    refetchInterval: 8_000,
  });

  const documentsQuery = useQuery({
    queryKey: ['bidder-documents', selectedBidderId],
    queryFn: () => getBidderDocuments(selectedBidderId),
    enabled: Boolean(selectedBidderId),
    refetchInterval: 5_000,
  });

  const bidders = biddersQuery.data || [];
  const tender = tenderQuery.data;
  const selectedBidder = bidders.find((bidder) => bidder.id === selectedBidderId);

  const addBidder = useMutation({
    mutationFn: () => createBidder(id || '', {
      name: newBidderName.trim(),
      org_type: newBidderType,
      registration_number: registrationNumber.trim() || undefined,
      dpiit_cert_number: dpiitNumber.trim() || undefined,
    }),
    onSuccess: (bidder) => {
      setMessage('Bidder registered');
      setNewBidderName('');
      setRegistrationNumber('');
      setDpiitNumber('');
      setSelectedBidderId(bidder.id);
      queryClient.invalidateQueries({ queryKey: ['bidders', id] });
    },
    onError: (error) => setMessage((error as Error).message),
  });

  const uploadBidderDocument = useMutation({
    mutationFn: () => uploadDocument(selectedBidderId, selectedDoc as File, 'OTHER'),
    onSuccess: () => {
      setMessage('Submission uploaded. OCR processing has started.');
      setSelectedDoc(null);
      queryClient.invalidateQueries({ queryKey: ['bidder-documents', selectedBidderId] });
    },
    onError: (error) => setMessage((error as Error).message),
  });

  const startEval = useMutation({
    mutationFn: () => startEvaluation(id || ''),
    onSuccess: () => {
      setMessage('Evaluation started');
      queryClient.invalidateQueries({ queryKey: ['tender', id] });
    },
    onError: (error) => setMessage((error as Error).message),
  });

  if (tenderQuery.isLoading) {
    return <div className="loading-spinner"><div className="spinner" /></div>;
  }

  if (tenderQuery.isError || !tender) {
    return (
      <div className="empty-state">
        <h3>Tender not found</h3>
        <p>The backend did not return this tender.</p>
        <Link to="/dashboard" className="btn btn-primary">Back to Dashboard</Link>
      </div>
    );
  }

  const canEvaluate = tender.criteria.length > 0 && bidders.length > 0 && tender.tender.status === 'READY';
  const busy = addBidder.isPending || uploadBidderDocument.isPending || startEval.isPending;

  return (
    <div>
      <div className="page-header page-header-row">
        <div>
          <h1>{tender.tender.name}</h1>
          <p>{tender.tender.department} | {tender.tender.reference_number}</p>
        </div>
        <div className="action-row compact">
          <Link to={`/tenders/${id}/matrix`} className="btn btn-secondary">Matrix</Link>
          <Link to={`/tenders/${id}/evaluate`} className="btn btn-secondary">Status</Link>
          <button className="btn btn-primary" disabled={!canEvaluate || busy} onClick={() => startEval.mutate()}>
            Start Evaluation
          </button>
        </div>
      </div>

      <div className="stats-grid">
        <div className="stat-card"><div className="stat-label">Status</div><div className="stat-value small"><span className={`badge ${statusClasses[tender.tender.status] || 'badge-neutral'}`}>{tender.tender.status}</span></div></div>
        <div className="stat-card"><div className="stat-label">Criteria</div><div className="stat-value">{tender.criteria.length}</div></div>
        <div className="stat-card"><div className="stat-label">Bidders</div><div className="stat-value">{bidders.length}</div></div>
        <div className="stat-card"><div className="stat-label">Decision Slots</div><div className="stat-value">{tender.criteria.length * bidders.length}</div></div>
      </div>

      {message && <div className={`notice ${message.toLowerCase().includes('failed') || message.toLowerCase().includes('error') ? 'notice-error' : 'notice-success'}`}>{message}</div>}

      <div className="workspace-grid">
        <section className="card">
          <div className="card-header"><h3>Extracted Criteria</h3></div>
          <div className="card-body flush">
            {tender.criteria.length === 0 ? (
              <div className="empty-state"><h3>No criteria extracted</h3><p>Upload a text-readable tender PDF or edit criteria via the backend criteria endpoint.</p></div>
            ) : (
              <table className="data-table">
                <thead><tr><th>#</th><th>Criterion</th><th>Type</th><th>Required</th></tr></thead>
                <tbody>
                  {tender.criteria.map((criterion, index) => (
                    <tr key={criterion.id}>
                      <td>{index + 1}</td>
                      <td>{criterion.text}</td>
                      <td><span className="badge badge-info">{criterion.type}</span></td>
                      <td>{criterion.mandatory ? 'Yes' : 'No'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </section>

        <section className="card">
          <div className="card-header"><h3>Bidders</h3></div>
          <div className="card-body">
            <div className="form-stack">
              <input value={newBidderName} onChange={(e) => setNewBidderName(e.target.value)} placeholder="Bidder legal name" />
              <div className="form-row">
                <select value={newBidderType} onChange={(e) => setNewBidderType(e.target.value)}>
                  <option value="GENERAL">General</option>
                  <option value="MSE">MSE</option>
                  <option value="STARTUP">Startup</option>
                  <option value="WOMEN_SHG">Women SHG</option>
                </select>
                <input value={registrationNumber} onChange={(e) => setRegistrationNumber(e.target.value)} placeholder="Registration number" />
              </div>
              {newBidderType === 'STARTUP' && (
                <input value={dpiitNumber} onChange={(e) => setDpiitNumber(e.target.value)} placeholder="DPIIT certificate number" />
              )}
              <button className="btn btn-secondary" disabled={!newBidderName.trim() || addBidder.isPending} onClick={() => addBidder.mutate()}>
                Register Bidder
              </button>
            </div>

            <div className="list-panel">
              {bidders.length === 0 ? <p className="muted">No bidders registered yet.</p> : bidders.map((bidder) => (
                <button key={bidder.id} className={`list-row ${selectedBidderId === bidder.id ? 'active' : ''}`} onClick={() => setSelectedBidderId(bidder.id)}>
                  <span>{bidder.name}</span>
                  <span className="org-tag">{bidder.org_type}</span>
                </button>
              ))}
            </div>
          </div>
        </section>
      </div>

      <section className="card">
        <div className="card-header">
          <h3>Submission Documents</h3>
          <span className="badge badge-neutral">{selectedBidder?.name || 'Select bidder'}</span>
        </div>
        <div className="card-body document-panel">
          <div className="form-row">
            <input type="file" accept="application/pdf" onChange={(e) => setSelectedDoc(e.target.files?.[0] || null)} />
            <button className="btn btn-primary" disabled={!selectedBidderId || !selectedDoc || uploadBidderDocument.isPending} onClick={() => uploadBidderDocument.mutate()}>
              Upload Submission
            </button>
          </div>
          <div className="document-list">
            {(documentsQuery.data || []).length === 0 ? <p className="muted">No documents for the selected bidder.</p> : documentsQuery.data?.map((document) => (
              <div key={document.id} className="document-row">
                <span>{document.original_filename}</span>
                <span className="badge badge-info">{document.status}</span>
                <span>{document.ocr_quality == null ? 'OCR pending' : `${Math.round(document.ocr_quality * 100)}% OCR`}</span>
              </div>
            ))}
          </div>
        </div>
      </section>
    </div>
  );
};

export default TenderDetailPage;
