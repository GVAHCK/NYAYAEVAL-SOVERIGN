/**
 * Tenders API module.
 */

import { apiRequest } from "./client";

export interface TenderResponse {
  id: string; name: string; reference_number: string; department: string;
  status: string; created_at: string; criteria_count: number; bidder_count: number;
}

export interface CriterionResponse {
  id: string; text: string; type: string; comparator: string | null;
  threshold_value: number | null; threshold_unit: string | null; mandatory: boolean;
}

export interface TenderDetailResponse {
  tender: TenderResponse;
  criteria: CriterionResponse[];
}

interface CriterionRequest {
  text: string; type: string; comparator?: string | null;
  threshold_value?: number | null; threshold_unit?: string | null; mandatory: boolean;
}

interface EvalTriggerResponse {
  message: string; tender_id: string; task_ids: string[]; ws_url: string;
}

export async function createTender(data: FormData): Promise<TenderResponse> {
  return apiRequest<TenderResponse>({
    method: "POST", url: "/tenders", data,
    headers: { "Content-Type": "multipart/form-data" },
  });
}

export async function getTender(id: string): Promise<TenderDetailResponse> {
  return apiRequest<TenderDetailResponse>({ url: `/tenders/${id}` });
}

export async function listTenders(params?: { limit?: number; offset?: number; status?: string }): Promise<TenderResponse[]> {
  return apiRequest<TenderResponse[]>({
    url: "/tenders",
    params: { limit: params?.limit ?? 50, offset: params?.offset ?? 0, status_filter: params?.status },
  });
}

export async function updateCriteria(id: string, criteria: CriterionRequest[]): Promise<CriterionResponse[]> {
  return apiRequest<CriterionResponse[]>({
    method: "PUT", url: `/tenders/${id}/criteria`, data: { criteria },
  });
}

export async function startEvaluation(id: string): Promise<EvalTriggerResponse> {
  return apiRequest<EvalTriggerResponse>({ method: "POST", url: `/tenders/${id}/evaluate` });
}

export async function getTenderStatus(id: string): Promise<Record<string, unknown>> {
  return apiRequest({ url: `/tenders/${id}/status` });
}
