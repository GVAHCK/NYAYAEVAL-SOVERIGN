import React from 'react';
import { useNavigate } from 'react-router-dom';
import { TenderUpload } from '../components/TenderUpload';

const NewTenderPage: React.FC = () => {
  const navigate = useNavigate();

  return (
    <div>
      <div className="page-header">
        <h1>New Tender</h1>
        <p>Upload the real tender PDF. The backend will OCR it and extract live eligibility criteria.</p>
      </div>
      <TenderUpload onSuccess={(tenderId) => navigate(`/tenders/${tenderId}`)} />
    </div>
  );
};

export default NewTenderPage;
