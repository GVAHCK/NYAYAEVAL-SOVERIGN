/**
 * NyayaEval Sovereign — TypeScript Types
 * Discriminated unions for all API response shapes.
 */

// ── API Response Wrapper ────────────────────────────────────

export type ApiResponse<T> =
  | { success: true; data: T }
  | { success: false; error: string; code: number };

// ── Enums ───────────────────────────────────────────────────

export type TenderStatus = "UPLOADED" | "PROCESSING" | "READY" | "EVALUATING" | "COMPLETE";
export type CriterionType = "NUMERIC_GTE" | "NUMERIC_LTE" | "NUMERIC_RANGE" | "BOOLEAN" | "DATE_AFTER" | "DATE_WITHIN" | "CATEGORICAL" | "TEXT_PRESENCE";
export type OrgType = "GENERAL" | "MSE" | "STARTUP" | "WOMEN_SHG";
export type DocType = "FINANCIAL" | "CERT" | "EXPERIENCE" | "LEGAL" | "OTHER";
export type DocumentStatus = "UPLOADED" | "SCANNING" | "OCR_PROCESSING" | "PROCESSED" | "FAILED";
export type VerdictType = "ELIGIBLE" | "NOT_ELIGIBLE" | "NEEDS_REVIEW" | "EXEMPT";
export type RoutingAction = "AUTO_COMMIT" | "HUMAN_REVIEW" | "RESCAN_REQUEST" | "AUTO_REJECT";
export type ReviewActionType = "APPROVED" | "OVERRIDDEN" | "REJECTED";
export type FraudSeverity = "CRITICAL" | "HIGH" | "MEDIUM" | "LOW";
export type Role = "OFFICER" | "REVIEWER" | "ADMIN" | "AUDITOR";

// ── Core Models ─────────────────────────────────────────────

export interface Tender {
  id: string;
  name: string;
  reference_number: string;
  department: string;
  status: TenderStatus;
  created_at: string;
}

export interface Criterion {
  id: string;
  text: string;
  type: CriterionType;
  comparator: string | null;
  threshold_value: number | null;
  threshold_unit: string | null;
  mandatory: boolean;
}

export interface Bidder {
  id: string;
  name: string;
  org_type: OrgType;
  registration_number: string | null;
  dpiit_cert_number: string | null;
  created_at: string;
}

export interface BidderDocument {
  id: string;
  original_filename: string;
  doc_type: DocType;
  ocr_quality: number | null;
  status: DocumentStatus;
  created_at: string;
}

export interface Extraction {
  id: string;
  criterion_id: string;
  raw_value: string | null;
  normalized_value: number | null;
  confidence_l1: number;
  confidence_l2: number;
  confidence_l3: number;
}

export interface Decision {
  id: string;
  tender_id: string;
  bidder_id: string;
  criterion_id: string;
  verdict: VerdictType;
  rule_applied: string | null;
  policy_applied: string | null;
  effective_threshold: number | null;
  fraud_score: number;
  routing: RoutingAction;
  reviewed_by: string | null;
  review_action: ReviewActionType | null;
  review_justification: string | null;
  reviewed_at: string | null;
  created_at: string;
}

export interface AuditRecord {
  id: string;
  entity_type: string;
  entity_id: string;
  actor_id: string;
  event: string;
  prev_state: Record<string, unknown> | null;
  new_state: Record<string, unknown> | null;
  justification: string;
  sha256: string;
  created_at: string;
}

export interface FraudFlag {
  id: string;
  rule_id: string;
  name: string;
  severity: FraudSeverity;
  evidence: Record<string, unknown>;
  created_at: string;
}

// ── Composite Types ─────────────────────────────────────────

export interface TenderDetail {
  tender: Tender;
  criteria: Criterion[];
}

export interface EligibilityMatrix {
  tender_id: string;
  bidders: Bidder[];
  criteria: Criterion[];
  decisions: Decision[];
}

export interface ReviewQueueItem {
  id: string;
  tender_id: string;
  bidder_id: string;
  criterion_id: string;
  verdict: VerdictType;
  rule_applied: string | null;
  policy_applied: string | null;
  effective_threshold: number | null;
  fraud_score: number;
  routing: RoutingAction;
  created_at: string;
}

export interface AuditTrailResponse {
  entity_id: string;
  records: AuditRecord[];
  integrity_valid: boolean;
  integrity_violations: string[];
}

// ── Request Types ───────────────────────────────────────────

export interface TenderCreateRequest {
  name: string;
  reference_number: string;
  department: string;
}

export interface CriterionRequest {
  text: string;
  type: CriterionType;
  comparator: string | null;
  threshold_value: number | null;
  threshold_unit: string | null;
  mandatory: boolean;
}

export interface ReviewOverrideRequest {
  new_verdict: VerdictType;
  justification: string;
}

export interface ReviewRejectRequest {
  justification: string;
}

// ── Auth Types ──────────────────────────────────────────────

export interface User {
  id: string;
  username: string;
  role: Role;
}

export interface AuthTokens {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

export interface LoginRequest {
  username: string;
  password: string;
}

// ── WebSocket Types ─────────────────────────────────────────

export interface EvaluationProgress {
  tender_id: string;
  status: TenderStatus;
  current_bidder: string | null;
  decisions_complete: number;
  total_decisions: number;
  progress_pct: number;
}
