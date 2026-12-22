import type { AnalyzeRequest, AnalyzeResponse, CounterfactualResponse, EmailPage, EmailReview, FactorName, PriorityLevel, SimilarResponse, UploadResult } from "@/types/api";
import { request, requireFields, V1 } from "./api-client";

export type DeadlineStatus = "overdue" | "approaching";
export interface EmailFilters {
  search?: string; category?: string; priority?: PriorityLevel; department?: string; needs_review?: boolean; unresolved?: boolean; deadline_status?: DeadlineStatus; received_from?: string; received_to?: string;
}
export interface EmailListQuery extends EmailFilters { sort: "received_at" | "priority" | "sender"; order: "asc" | "desc"; page: number; page_size: number }

export const listEmails = (query: EmailListQuery, signal?: AbortSignal) => request<EmailPage>(`${V1}/emails`, { query: { ...query }, signal }).then((page) => requireFields(page, page.items[0], ["message_count"]));
export const getEmail = (id: number, signal?: AbortSignal) => request<EmailReview>(`${V1}/emails/${id}`, { signal });
export const getSimilar = (id: number, signal?: AbortSignal) => request<SimilarResponse>(`${V1}/emails/${id}/similar`, { query: { limit: 5 }, signal });
export const analyzeEmail = (body: AnalyzeRequest) => request<AnalyzeResponse>(`${V1}/emails/analyze`, { body });
export const runCounterfactual = (id: number, disabled_factors: FactorName[], signal?: AbortSignal) =>
  request<CounterfactualResponse>(`${V1}/emails/${id}/counterfactual`, { body: { disabled_factors }, signal });
export const exportEmails = (filters: EmailFilters = {}, signal?: AbortSignal) => request<string>(`${V1}/emails/export.csv`, { query: { ...filters }, as: "text", signal });
export const getUpload = (jobId: string, signal?: AbortSignal) => request<UploadResult>(`${V1}/emails/upload/${jobId}`, { signal });
export function uploadCsv(file: File) {
  const form = new FormData();
  form.append("file", file);
  return request<UploadResult>(`${V1}/emails/upload`, { query: { background: true }, body: form });
}
