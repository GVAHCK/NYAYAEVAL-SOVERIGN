/**
 * Reports API module.
 */

export function getReportPdfUrl(tenderId: string): string {
  return `/api/v1/reports/${tenderId}/pdf`;
}

export function getReportExcelUrl(tenderId: string): string {
  return `/api/v1/reports/${tenderId}/excel`;
}

import { apiRequest } from "./client";

export async function getReportJson(tenderId: string): Promise<Record<string, unknown>> {
  return apiRequest({ url: `/reports/${tenderId}/json` });
}
