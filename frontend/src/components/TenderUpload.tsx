import React, { useCallback, useState } from "react";
import { useDropzone } from "react-dropzone";
import { useMutation, useQuery } from "@tanstack/react-query";
import { createTender, getTender } from "../api/tenders";

interface TenderUploadProps {
  onSuccess?: (tenderId: string) => void;
}

export const TenderUpload: React.FC<TenderUploadProps> = ({ onSuccess }) => {
  const [file, setFile] = useState<File | null>(null);
  const [name, setName] = useState("");
  const [refNumber, setRefNumber] = useState("");
  const [department, setDepartment] = useState("");
  const [uploadProgress, setUploadProgress] = useState(0);
  const [tenderId, setTenderId] = useState<string | null>(null);

  const uploadMutation = useMutation({
    mutationFn: async () => {
      if (!file) throw new Error("No PDF selected");
      const formData = new FormData();
      formData.append("file", file);
      formData.append("name", name);
      formData.append("reference_number", refNumber);
      formData.append("department", department);
      return createTender(formData);
    },
    onSuccess: (data) => setTenderId(data.id),
  });

  const criteriaQuery = useQuery({
    queryKey: ["tender", tenderId],
    queryFn: () => getTender(tenderId || ""),
    enabled: Boolean(tenderId),
  });

  const onDrop = useCallback((accepted: File[]) => {
    const nextFile = accepted[0];
    if (nextFile) {
      setFile(nextFile);
      setUploadProgress(0);
    }
  }, []);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: { "application/pdf": [".pdf"] },
    maxFiles: 1,
    maxSize: 50 * 1024 * 1024,
  });

  const handleSubmit = (event: React.FormEvent) => {
    event.preventDefault();
    setUploadProgress(15);
    uploadMutation.mutate(undefined, {
      onSettled: () => setUploadProgress(100),
    });
  };

  return (
    <div className="upload-shell">
      {!tenderId ? (
        <form onSubmit={handleSubmit} className="upload-form">
          <div className="form-row">
            <div className="form-group">
              <label htmlFor="tender-name">Tender Name</label>
              <input id="tender-name" value={name} onChange={(e) => setName(e.target.value)} required placeholder="Procurement title" />
            </div>
            <div className="form-group">
              <label htmlFor="ref-number">Reference Number</label>
              <input id="ref-number" value={refNumber} onChange={(e) => setRefNumber(e.target.value)} required placeholder="Tender / RFP number" />
            </div>
          </div>

          <div className="form-group">
            <label htmlFor="department">Department</label>
            <input id="department" value={department} onChange={(e) => setDepartment(e.target.value)} required placeholder="Issuing department" />
          </div>

          <div {...getRootProps()} className={`dropzone ${isDragActive ? "dropzone-active" : ""} ${file ? "dropzone-has-file" : ""}`} role="button" tabIndex={0}>
            <input {...getInputProps()} />
            {file ? (
              <div className="file-info">
                <strong>{file.name}</strong>
                <span>{(file.size / (1024 * 1024)).toFixed(1)} MB</span>
              </div>
            ) : (
              <div>
                <strong>Drop tender PDF here</strong>
                <p>or browse from your computer. Maximum size 50 MB.</p>
              </div>
            )}
          </div>

          {uploadMutation.isPending && (
            <div className="progress-track"><div className="progress-fill" style={{ width: `${uploadProgress}%` }} /></div>
          )}

          {uploadMutation.isError && (
            <div className="notice notice-error">{(uploadMutation.error as Error).message}</div>
          )}

          <button type="submit" disabled={!file || !name || !refNumber || !department || uploadMutation.isPending} className="btn btn-primary">
            {uploadMutation.isPending ? "Uploading and extracting..." : "Upload and Extract Criteria"}
          </button>
        </form>
      ) : (
        <div className="criteria-preview">
          <div className="section-title">
            <h3>Extracted Criteria</h3>
            <span className="badge badge-info">{criteriaQuery.data?.tender.status || "PROCESSING"}</span>
          </div>

          {criteriaQuery.isLoading ? (
            <div className="loading-spinner"><div className="spinner" /></div>
          ) : criteriaQuery.data?.criteria.length ? (
            <table className="data-table">
              <thead><tr><th>#</th><th>Criterion</th><th>Type</th><th>Mandatory</th></tr></thead>
              <tbody>
                {criteriaQuery.data.criteria.map((criterion, index) => (
                  <tr key={criterion.id}>
                    <td>{index + 1}</td>
                    <td>{criterion.text}</td>
                    <td><span className="badge badge-info">{criterion.type}</span></td>
                    <td>{criterion.mandatory ? "Yes" : "No"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <div className="empty-state">
              <h3>No criteria extracted</h3>
              <p>The tender was uploaded, but the extractor did not find criteria in the PDF text.</p>
            </div>
          )}

          <button onClick={() => onSuccess?.(tenderId)} className="btn btn-primary">
            Continue to Tender Workspace
          </button>
        </div>
      )}
    </div>
  );
};

export default TenderUpload;
