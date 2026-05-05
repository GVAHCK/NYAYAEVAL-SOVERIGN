import React from 'react';
import { TenderUpload } from '../components/TenderUpload';

const NewTenderPage: React.FC = () => {
  return (
    <div>
      <div className="page-header">
        <h1>New Tender</h1>
        <p>Upload a procurement tender document for AI-powered eligibility evaluation</p>
      </div>
      <TenderUpload />
    </div>
  );
};

export default NewTenderPage;
