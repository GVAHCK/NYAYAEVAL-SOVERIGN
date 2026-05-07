/**
 * Audit API module.
 */

import { apiRequest } from "./client";

export interface AuditRecord {
  id: string; entity_type: string; entity_id: string; actor_id: string;
  event: string; prev_state: Record<string, unknown> | null;
  new_state: Record<string, unknown> | null; justification: string;
  sha256: string; created_at: string;
}

export interface AuditTrailResponse {
  records: AuditRecord[];
  integrity_valid: boolean;
  integrity_violations: string[];
}

export async function getAuditTrail(entityId: string): Promise<AuditTrailResponse> {
  return apiRequest<AuditTrailResponse>({ url: `/audit/${entityId}` });
}

export async function getTenderAudit(tenderId: string): Promise<AuditTrailResponse> {
  const records = await apiRequest<AuditRecord[]>({ url: `/audit/tender/${tenderId}` });
  return { records, integrity_valid: true, integrity_violations: [] };
}

export async function getAllAuditRecords(): Promise<AuditTrailResponse> {
  const records = await apiRequest<AuditRecord[]>({ url: "/audit/all" });
  return { records, integrity_valid: true, integrity_violations: [] };
}
