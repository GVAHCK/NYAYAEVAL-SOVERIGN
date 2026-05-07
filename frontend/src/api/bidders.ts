/**
 * Bidders API module.
 */

import { apiRequest } from "./client";

export interface BidderResponse {
  id: string; name: string; org_type: string; registration_number: string | null;
  dpiit_cert_number: string | null; created_at: string; fraud_score: number;
}

export interface DocumentResponse {
  id: string; original_filename: string; doc_type: string;
  ocr_quality: number | null; status: string; created_at: string;
}

export interface ExtractionResponse {
  id: string; criterion_id: string; raw_value: string | null;
  normalized_value: number | null; confidence_l1: number; confidence_l2: number; confidence_l3: number;
}

export async function createBidder(tenderId: string, data: { name: string; org_type: string; registration_number?: string; dpiit_cert_number?: string }): Promise<BidderResponse> {
  return apiRequest<BidderResponse>({ method: "POST", url: `/bidders/tenders/${tenderId}/bidders`, data });
}

export async function uploadDocument(bidderId: string, file: File, docType: string): Promise<DocumentResponse> {
  const form = new FormData();
  form.append("file", file);
  form.append("doc_type", docType);
  return apiRequest<DocumentResponse>({
    method: "POST", url: `/bidders/${bidderId}/documents`, data: form,
    headers: { "Content-Type": "multipart/form-data" },
  });
}

export async function getBidderExtractions(bidderId: string): Promise<ExtractionResponse[]> {
  return apiRequest<ExtractionResponse[]>({ url: `/bidders/${bidderId}/extractions` });
}

export async function getTenderBidders(tenderId: string): Promise<BidderResponse[]> {
  return apiRequest<BidderResponse[]>({ url: `/bidders/tenders/${tenderId}/bidders` });
}

export async function getBidderDocuments(bidderId: string): Promise<DocumentResponse[]> {
  return apiRequest<DocumentResponse[]>({ url: `/bidders/${bidderId}/documents` });
}
