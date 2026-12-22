import type { CaseStatus, EmailReview, PriorityLevel, WorkflowState } from "@/types/api";

export const PRIORITIES: PriorityLevel[] = ["CRITICAL", "HIGH", "MEDIUM", "LOW"];
export const WORKFLOW_STATES: WorkflowState[] = ["RECEIVED", "CLASSIFIED", "ASSIGNED", "IN_PROGRESS", "RESOLVED", "REOPENED"];

/** Documented transitions, used only to disable impossible choices. The backend decides and may still answer 409. */
export const TRANSITIONS: Record<WorkflowState, WorkflowState[]> = {
  RECEIVED: ["CLASSIFIED"],
  CLASSIFIED: ["ASSIGNED", "IN_PROGRESS", "RESOLVED"],
  ASSIGNED: ["IN_PROGRESS", "RESOLVED", "CLASSIFIED"],
  IN_PROGRESS: ["ASSIGNED", "RESOLVED"],
  RESOLVED: ["REOPENED"],
  REOPENED: ["ASSIGNED", "IN_PROGRESS", "RESOLVED"],
};

export const CASE_LABEL: Record<CaseStatus, string> = { OPEN: "Open", RESOLVED: "Resolved", REOPENED: "Reopened" };

export const RULE_LABEL: Record<string, string> = {
  severe_operational_risk: "Severe risk override", major_impact: "Major impact", imminent_or_overdue_deadline: "Imminent or overdue deadline",
  persistent_follow_ups: "Persistent follow-ups", repeated_follow_up_past_sla: "Follow-ups past SLA", open_follow_up: "Open follow-up", actionable_request: "Actionable request",
  problem_returned: "Problem returned", promotional_email: "Promotional cap", resolved_case: "Resolved case", automatic_reply: "Automatic reply",
  unsupported_urgency: "Unsupported urgency words", explicit_non_urgency: "Sender says not urgent",
};

/** Which kind of number a classification carries. A cosine is never presented as a probability. */
export function classificationScore(prediction: EmailReview["prediction"]): { label: string; value: string; fraction: number; note: string } | null {
  const { probability, semantic_similarity } = prediction.category_details;
  if (prediction.category_engine === "trained_classifier" && probability !== null)
    return { label: "Probability", value: `${Math.round(probability * 100)}%`, fraction: probability, note: "Temperature-scaled classifier probability" };
  if (prediction.category_engine === "semantic_category" && semantic_similarity !== null)
    return { label: "Similarity", value: semantic_similarity.toFixed(2), fraction: semantic_similarity, note: "Cosine similarity to the category description. Not a probability." };
  return null;
}
export const ENGINE_LABEL: Record<EmailReview["prediction"]["category_engine"], string> = {
  trained_classifier: "Trained classifier", semantic_category: "Semantic match", keyword_baseline: "Keyword fallback (degraded)", none: "Not classified",
};
