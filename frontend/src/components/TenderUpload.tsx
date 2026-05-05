/**
 * TenderUpload — PDF drag-drop upload with criteria preview.
 */

import React, { useCallback, useState } from "react";
import { useDropzone } from "react-dropzone";
import { useMutation, useQuery } from "@tanstack/react-query";
import { apiRequest } from "../api/client";
import type { Criterion, Tender, TenderDetail } from "../types";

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
      if (!file) throw new Error("No file selected");

      const formData = new FormData();
      formData.append("file", file);
      formData.append("name", name);
      formData.append("reference_number", refNumber);
      formData.append("department", department);

      return apiRequest<Tender>({
        method: "POST",
        url: "/tenders",
        data: formData,
        headers: { "Content-Type": "multipart/form-data" },
        onUploadProgress: (e) => {
          if (e.total) setUploadProgress(Math.round((e.loaded / e.total) * 100));
        },
      });
    },
    onSuccess: (data) => {
      setTenderId(data.id);
    },
  });

  const criteriaQuery = useQuery({
    queryKey: ["tender-criteria", tenderId],
    queryFn: () => apiRequest<TenderDetail>({ url: `/tenders/${tenderId}` }),
    enabled: !!tenderId,
  });

  const onDrop = useCallback((accepted: File[]) => {
    if (accepted.length > 0) {
      setFile(accepted[0]);
      setUploadProgress(0);
    }
  }, []);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: { "application/pdf": [".pdf"] },
    maxFiles: 1,
    maxSize: 50 * 1024 * 1024,
  });

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    uploadMutation.mutate();
  };

  const handleProceed = () => {
    if (tenderId && onSuccess) onSuccess(tenderId);
  };

  return (
    <div className="tender-upload">
      <h2>Upload Tender Document</h2>

      {!tenderId ? (
        <form onSubmit={handleSubmit} className="upload-form">
          <div className="form-group">
            <label htmlFor="tender-name">Tender Name</label>
            <input
              id="tender-name"
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
              aria-label="Tender name"
              placeholder="e.g., CRPF Tactical Equipment Procurement"
            />
          </div>

          <div className="form-group">
            <label htmlFor="ref-number">Reference Number</label>
            <input
              id="ref-number"
              type="text"
              value={refNumber}
              onChange={(e) => setRefNumber(e.target.value)}
              required
              aria-label="Reference number"
              placeholder="e.g., CRPF/PROC/2025-26/001"
            />
          </div>

          <div className="form-group">
            <label htmlFor="department">Department</label>
            <input
              id="department"
              type="text"
              value={department}
              onChange={(e) => setDepartment(e.target.value)}
              required
              aria-label="Department name"
              placeholder="e.g., Ministry of Home Affairs"
            />
          </div>

          <div
            {...getRootProps()}
            className={`dropzone ${isDragActive ? "dropzone-active" : ""} ${file ? "dropzone-has-file" : ""}`}
            role="button"
            aria-label="Drop PDF file here or click to browse"
            tabIndex={0}
          >
            <input {...getInputProps()} aria-label="File input" />
            {isDragActive ? (
              <p>Drop the tender PDF here...</p>
            ) : file ? (
              <div className="file-info">
                <span className="file-icon">📄</span>
                <span>{file.name}</span>
                <span className="file-size">
                  ({(file.size / (1024 * 1024)).toFixed(1)} MB)
                </span>
              </div>
            ) : (
              <div>
                <p>Drag & drop tender PDF here</p>
                <p className="dropzone-hint">or click to browse (max 50MB)</p>
              </div>
            )}
          </div>

          {uploadProgress > 0 && uploadProgress < 100 && (
            <div className="progress-bar" role="progressbar" aria-valuenow={uploadProgress}>
              <div className="progress-fill" style={{ width: `${uploadProgress}%` }} />
              <span>{uploadProgress}%</span>
            </div>
          )}

          {uploadMutation.isError && (
            <div className="error-banner" role="alert">
              <p>Upload failed: {(uploadMutation.error as Error).message}</p>
              <button type="button" onClick={() => uploadMutation.reset()}>
                Retry
              </button>
            </div>
          )}

          <button
            type="submit"
            disabled={!file || !name || !refNumber || !department || uploadMutation.isPending}
            className="btn-primary"
          >
            {uploadMutation.isPending ? "Uploading..." : "Upload Tender"}
          </button>
        </form>
      ) : (
        <div className="criteria-preview">
          <h3>Extracted Criteria</h3>

          {criteriaQuery.isLoading && <p>Extracting criteria from tender...</p>}

          {criteriaQuery.data && (
            <>
              <table className="criteria-table" aria-label="Extracted criteria">
                <thead>
                  <tr>
                    <th>#</th>
                    <th>Criterion</th>
                    <th>Type</th>
                    <th>Threshold</th>
                    <th>Mandatory</th>
                  </tr>
                </thead>
                <tbody>
                  {criteriaQuery.data.criteria.map((c: Criterion, i: number) => (
                    <tr key={c.id}>
                      <td>{i + 1}</td>
                      <td>{c.text}</td>
                      <td><span className="badge">{c.type}</span></td>
                      <td>{c.threshold_value ?? "—"} {c.threshold_unit ?? ""}</td>
                      <td>{c.mandatory ? "✅" : "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>

              <button onClick={handleProceed} className="btn-primary">
                Confirm & Proceed to Editor
              </button>
            </>
          )}
        </div>
      )}
    </div>
  );
};

export default TenderUpload;
