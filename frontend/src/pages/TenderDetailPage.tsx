import React, { useState, useEffect } from 'react';
import { useParams, Link } from 'react-router-dom';
import { createBidder, getTenderBidders, uploadDocument } from '../api/bidders';
import { startEvaluation } from '../api/tenders';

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
  const [newBidderName, setNewBidderName] = useState('');
  const [newBidderType, setNewBidderType] = useState('GENERAL');
  const [selectedBidderId, setSelectedBidderId] = useState('');
  const [selectedDoc, setSelectedDoc] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');

  useEffect(() => {
    const fetchData = async () => {
      try {
        const res = await fetch(`/api/v1/tenders/${id}`);
        if (res.ok) setTender(await res.json());
        if (id) {
          const bidList = await getTenderBidders(id);
          setBidders(bidList);
          if (bidList.length > 0) setSelectedBidderId(bidList[0].id);
        }
      } catch { /* Use demo data */ }
    };
    if (id && !id.startsWith('demo')) fetchData();
  }, [id]);

  const refreshBidders = async () => {
    if (!id) return;
    const bidList = await getTenderBidders(id);
    setBidders(bidList);
    if (bidList.length > 0 && !selectedBidderId) setSelectedBidderId(bidList[0].id);
  };

  const handleAddBidder = async () => {
    if (!id || !newBidderName.trim()) return;
    setBusy(true);
    setMessage('');
    try {
      const bidder = await createBidder(id, {
        name: newBidderName.trim(),
        org_type: newBidderType,
      });
      setNewBidderName('');
      setSelectedBidderId(bidder.id);
      await refreshBidders();
      setMessage('Bidder added successfully');
    } catch (e) {
      setMessage((e as Error).message || 'Failed to add bidder');
    } finally {
      setBusy(false);
    }
  };

  const handleUploadDoc = async () => {
    if (!selectedBidderId || !selectedDoc) return;
    setBusy(true);
    setMessage('');
    try {
      await uploadDocument(selectedBidderId, selectedDoc, 'OTHER');
      setSelectedDoc(null);
      setMessage('Document uploaded successfully');
    } catch (e) {
      setMessage((e as Error).message || 'Document upload failed');
    } finally {
      setBusy(false);
    }
  };

  const handleStartEvaluation = async () => {
    if (!id) return;
    setBusy(true);
    setMessage('');
    try {
      await startEvaluation(id);
      setMessage('Evaluation started. Open matrix/review pages to track outputs.');
    } catch (e) {
      setMessage((e as Error).message || 'Failed to start evaluation');
    } finally {
      setBusy(false);
    }
  };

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

      {!String(id).startsWith('demo') && (
        <div className="card" style={{ marginTop: 24, background: 'linear-gradient(145deg, var(--surface-light), var(--surface))', border: '1px solid rgba(0, 255, 136, 0.15)' }}>
          <div className="card-header" style={{ borderBottom: '1px solid rgba(255, 255, 255, 0.05)', paddingBottom: 16 }}>
            <h3 style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <span style={{ fontSize: 20 }}>⚙️</span> Evaluation Control Center
            </h3>
            <p style={{ color: 'var(--text-secondary)', fontSize: 13, marginTop: 4 }}>Manage bidders, upload submissions, and trigger the AI evaluation pipeline.</p>
          </div>
          
          <div className="card-body" style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
            
            {/* Split Grid for Adding Bidder & Uploading Doc */}
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 24 }}>
              
              {/* Add Bidder Column */}
              <div style={{ background: 'rgba(0,0,0,0.2)', padding: 20, borderRadius: 12, border: '1px solid rgba(255,255,255,0.03)' }}>
                <h4 style={{ margin: '0 0 16px 0', fontSize: 14, color: 'var(--text-primary)' }}>1. Register New Bidder</h4>
                <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
                  <input
                    className="form-input"
                    value={newBidderName}
                    onChange={(e) => setNewBidderName(e.target.value)}
                    placeholder="e.g., TechCorp Solutions"
                    style={{ padding: '10px 14px', borderRadius: 8, border: '1px solid var(--border-color)', background: 'var(--background)' }}
                  />
                  <div style={{ display: 'flex', gap: 8 }}>
                    <select 
                      className="form-input" 
                      value={newBidderType} 
                      onChange={(e) => setNewBidderType(e.target.value)}
                      style={{ flex: 1, padding: '10px 14px', borderRadius: 8, border: '1px solid var(--border-color)', background: 'var(--background)', color: 'var(--text-primary)' }}
                    >
                      <option value="GENERAL">General</option>
                      <option value="MSE">MSE</option>
                      <option value="STARTUP">Startup</option>
                      <option value="WOMEN_SHG">Women SHG</option>
                    </select>
                    <button 
                      className="btn" 
                      onClick={handleAddBidder} 
                      disabled={busy || !newBidderName.trim()}
                      style={{ background: 'rgba(255,255,255,0.1)', border: '1px solid rgba(255,255,255,0.2)', color: '#fff', borderRadius: 8, padding: '0 16px', fontWeight: 500, transition: 'all 0.2s' }}
                    >
                      + Add
                    </button>
                  </div>
                </div>
              </div>

              {/* Upload Doc Column */}
              <div style={{ background: 'rgba(0,0,0,0.2)', padding: 20, borderRadius: 12, border: '1px solid rgba(255,255,255,0.03)' }}>
                <h4 style={{ margin: '0 0 16px 0', fontSize: 14, color: 'var(--text-primary)' }}>2. Upload Submission PDF</h4>
                <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
                  <select 
                    className="form-input"
                    value={selectedBidderId} 
                    onChange={(e) => setSelectedBidderId(e.target.value)}
                    style={{ padding: '10px 14px', borderRadius: 8, border: '1px solid var(--border-color)', background: 'var(--background)', color: 'var(--text-primary)' }}
                  >
                    <option value="">Select a bidder...</option>
                    {bidders.map((b: any) => (
                      <option key={b.id} value={b.id}>{b.name}</option>
                    ))}
                  </select>
                  
                  <div style={{ display: 'flex', gap: 8 }}>
                    <label style={{ 
                      flex: 1, 
                      display: 'flex', 
                      alignItems: 'center', 
                      justifyContent: 'center',
                      padding: '8px 12px', 
                      border: '1px dashed rgba(255,255,255,0.3)', 
                      borderRadius: 8, 
                      cursor: 'pointer',
                      background: selectedDoc ? 'rgba(0,255,136,0.1)' : 'transparent',
                      color: selectedDoc ? 'var(--primary-color)' : 'var(--text-secondary)',
                      fontSize: 13,
                      transition: 'all 0.2s'
                    }}>
                      <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', maxWidth: '100%' }}>
                        {selectedDoc ? selectedDoc.name : '📄 Choose PDF file'}
                      </span>
                      <input
                        type="file"
                        accept="application/pdf"
                        onChange={(e) => setSelectedDoc(e.target.files?.[0] || null)}
                        style={{ display: 'none' }}
                      />
                    </label>
                    <button 
                      className="btn" 
                      onClick={handleUploadDoc} 
                      disabled={busy || !selectedBidderId || !selectedDoc}
                      style={{ background: 'rgba(255,255,255,0.1)', border: '1px solid rgba(255,255,255,0.2)', color: '#fff', borderRadius: 8, padding: '0 16px', fontWeight: 500, transition: 'all 0.2s' }}
                    >
                      Upload
                    </button>
                  </div>
                </div>
              </div>
            </div>

            {/* Action Bar */}
            <div style={{ display: 'flex', gap: 16, alignItems: 'center', background: 'rgba(0,0,0,0.3)', padding: 20, borderRadius: 12, border: '1px solid rgba(0, 255, 136, 0.2)' }}>
              <button 
                className="btn btn-primary" 
                onClick={handleStartEvaluation} 
                disabled={busy || bidders.length === 0}
                style={{ 
                  flex: 1, 
                  justifyContent: 'center', 
                  fontSize: 16, 
                  padding: '16px 24px', 
                  borderRadius: 8,
                  boxShadow: '0 4px 20px rgba(0, 255, 136, 0.25)',
                  letterSpacing: '0.5px'
                }}
              >
                {busy ? '⏳ Processing...' : '🚀 Start AI Evaluation Pipeline'}
              </button>
              
              <div style={{ display: 'flex', gap: 12 }}>
                <Link to={`/tenders/${id}/matrix`} className="btn" style={{ background: 'rgba(255,255,255,0.05)', color: 'var(--text-primary)', border: '1px solid rgba(255,255,255,0.1)', borderRadius: 8 }}>
                  📊 Open Matrix
                </Link>
                <Link to="/review" className="btn" style={{ background: 'rgba(255,255,255,0.05)', color: 'var(--text-primary)', border: '1px solid rgba(255,255,255,0.1)', borderRadius: 8 }}>
                  ⚖️ Review Queue
                </Link>
                <Link to={`/tenders/${id}/audit`} className="btn" style={{ background: 'rgba(255,255,255,0.05)', color: 'var(--text-primary)', border: '1px solid rgba(255,255,255,0.1)', borderRadius: 8 }}>
                  🔍 Audit Trail
                </Link>
              </div>
            </div>

            {message && (
              <div style={{ 
                padding: '12px 16px', 
                background: message.includes('failed') ? 'rgba(255, 68, 68, 0.1)' : 'rgba(0, 255, 136, 0.1)', 
                color: message.includes('failed') ? '#ff4444' : 'var(--primary-color)',
                border: message.includes('failed') ? '1px solid rgba(255, 68, 68, 0.2)' : '1px solid rgba(0, 255, 136, 0.2)',
                borderRadius: 8,
                fontSize: 14,
                display: 'flex',
                alignItems: 'center',
                gap: 8
              }}>
                {message.includes('failed') ? '⚠️' : '✅'} {message}
              </div>
            )}
            
          </div>
        </div>
      )}
    </div>
  );
};

export default TenderDetailPage;
