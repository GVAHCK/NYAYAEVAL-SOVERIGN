/**
 * Review API module.
 */

import { apiRequest } from "./client";

interface ReviewQueueItem {
  id: string; tender_id: string; bidder_id: string; bidder_name: string;
  criterion_id: string; criterion_text: string; verdict: string;
  rule_applied: string | null; policy_applied: string | null;
  effective_threshold: number | null; fraud_score: number;
  routing: string; created_at: string; signed_doc_url: string | null;
}

export async function getReviewQueue(tenderId: string, params?: { limit?: number; offset?: number }): Promise<ReviewQueueItem[]> {
  return apiRequest<ReviewQueueItem[]>({
    url: "/review/queue",
    params: { tender_id: tenderId || undefined, limit: params?.limit ?? 50, offset: params?.offset ?? 0 },
  });
}

export async function getDecision(id: string): Promise<ReviewQueueItem> {
  return apiRequest<ReviewQueueItem>({ url: `/review/${id}` });
}

export async function approveDecision(id: string): Promise<{ message: string }> {
  return apiRequest({ method: "POST", url: `/review/${id}/approve` });
}

export async function overrideDecision(id: string, newVerdict: string, justification: string): Promise<{ message: string }> {
  return apiRequest({ method: "POST", url: `/review/${id}/override`, data: { new_verdict: newVerdict, justification } });
}

export async function rejectDecision(id: string, justification: string): Promise<{ message: string }> {
  return apiRequest({ method: "POST", url: `/review/${id}/reject`, data: { justification } });
}
