/**
 * Backend response types.
 *
 * Schemas the backend publishes come from the generated OpenAPI file. Some endpoints publish only
 * "object"; those shapes are written here from verified responses (see API_INTEGRATION.md) and
 * checked against the live backend by e2e/contract.spec.ts.
 */
import type { components } from "./api.generated";

type Schemas = components["schemas"];
export type EmailListItem = Schemas["EmailListItem"];
export type EmailPage = Schemas["Page_EmailListItem_"];
export type SimilarResponse = Schemas["SimilarResponse"];
export type UploadResult = Schemas["UploadResult"];
export type Category = Schemas["CategoryOut"];
export type CategoryCreate = Schemas["CategoryCreate"];
export type CategoryUpdate = Schemas["CategoryUpdate"];
export type Workflow = Schemas["WorkflowOut"];
export type WorkflowPage = Schemas["Page_WorkflowOut_"];
export type WorkflowRule = Schemas["WorkflowRuleOut"];
export type WorkflowUpdate = Schemas["WorkflowUpdate"];
export type Feedback = Schemas["FeedbackOut"];
export type FeedbackCreate = Schemas["FeedbackCreate"];
export type Dashboard = Schemas["Dashboard"];
export type SessionInfo = Schemas["SessionOut"];
export type Security = Schemas["SecurityOut"];
export type TotpSetup = Schemas["TotpSetup"];
export type RecoveryCodes = Schemas["RecoveryCodes"];
export type GmailStatus = Schemas["GmailStatus"];
export type Credentials = Schemas["LoginRequest"];
export type AnalyzeRequest = Schemas["AnalyzeRequest"];

export type PriorityLevel = "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";
export type WorkflowState = Workflow["state"];
export type FactorName = "ml_urgency" | "business_impact" | "deadline" | "follow_ups" | "unresolved_duration" | "escalation";
export type CaseStatus = "OPEN" | "RESOLVED" | "REOPENED";
export type MatchType = "CONFIRMED" | "PROBABLE" | "SIMILAR" | "UNRELATED";

export interface FactorEvidence {
  type: "model" | "rule" | "conversation";
  evidence?: string;
  phrase?: string;
  detail?: string;
  signal?: string;
  deadline?: string;
  email_id?: number;
  method?: string;
  probabilities?: Record<string, number>;
}
export interface Factor { points: number; max_points: number; explanation: string; evidence: FactorEvidence[]; enabled: boolean }
export interface AppliedRule {
  rule: string; effect: string; depends_on: string[]; evidence: string | null;
  reason?: string; changed_score?: boolean; from?: number; to?: number;
}
export interface ModelTerm { term: string; contribution: number; original_phrase: string | null }

export interface Entity {
  entity_type: string; original_value: string; normalized_value: string | null; evidence: string;
  field: "subject" | "body"; start: number | null; end: number | null; method: string;
  attributes: { role?: string; ambiguous?: boolean; overdue_when_received?: boolean; has_time?: boolean };
}
export interface RequestedAction { action_type: string; evidence: string; phrase: string; field: "subject" | "body"; start: number; end: number; method: string }
export interface ReviewWorkflow {
  id: number | null; action_type: string; department: string; recommended_action: string; evidence: string | null; source: string;
  state: WorkflowState; assignee: string | null;
}
export interface EffectiveValue { value: string | null; source: "prediction" | "human_override"; predicted_value: string | null; override_reason: string | null; overridden_at: string | null }

export interface ConversationSummary {
  message_count: number; customer_follow_ups: number; first_message_at: string | null; last_message_at: string | null; unresolved_hours: number;
  status: CaseStatus; status_changed_at: string | null; related_reference_ids: string[]; participants: string[];
}

export interface EmailReview {
  id: number | null;
  email: { message_id: string | null; sender: string; recipients: string[]; subject: string; body: string; received_at: string; is_auto_reply: boolean };
  prediction: {
    id: number | null; category: string | null; department: string | null;
    category_engine: "trained_classifier" | "semantic_category" | "keyword_baseline" | "none";
    category_details: {
      probability: number | null; margin: number | null; semantic_similarity: number | null;
      alternatives: { category: string; probability: number | null }[]; policy: string; model_evidence: ModelTerm[];
    };
    classifier_version: string | null;
    priority: {
      level: PriorityLevel; score: number; raw_score: number; factors: Record<FactorName, Factor>; applied_rules: AppliedRule[];
      fake_urgency: boolean; hidden_critical: boolean; calculated_for: string;
      source_priority_model: { label: string | null; probabilities: Record<string, number> | null; model_evidence: ModelTerm[]; version: string | null };
    };
    predicted_at: string; needs_review: boolean; review_reasons: string[];
  };
  current_priority: { level: PriorityLevel | null; score: number | null };
  effective: { category: EffectiveValue; priority: EffectiveValue; department: EffectiveValue };
  entities: Record<"names" | "organizations" | "locations" | "dates" | "deadlines" | "reference_numbers" | "monetary_amounts" | "email_addresses", Entity[]>;
  requested_actions: RequestedAction[];
  workflows: ReviewWorkflow[];
  conversation: ConversationSummary & { id: number | null; match_type: MatchType; match_evidence: { type: string; detail: string; email_id?: number }[]; as_of: string };
  duplicate: { is_duplicate: boolean; duplicate_of: number | null; reason: string | null };
  feedback_count: number;
}
export type AnalyzeResponse = EmailReview & { stored: boolean; already_existed: boolean; processing_ms?: number };

export interface PriorityCalculation { score: number; level: PriorityLevel; raw_score: number; factors: Record<FactorName, Factor>; rules: AppliedRule[]; as_of: string }
export interface CounterfactualResponse {
  email_id: number; as_of: string; disabled_factors: FactorName[]; skipped_rules: string[]; original: PriorityCalculation; counterfactual: PriorityCalculation;
  score_change: number; persisted: false;
}

export interface ConversationListItem extends ConversationSummary { id: number; thread_id: string; subject: string }
export interface ConversationPage { items: ConversationListItem[]; total: number; page: number; page_size: number; pages: number }
export interface ConversationMessage {
  id: number; sender: string; subject: string; preview: string; received_at: string; match_type: MatchType; match_evidence: { type: string; detail: string }[];
  is_auto_reply: boolean; is_duplicate: boolean; priority_level: PriorityLevel | null; priority_score: number | null;
}
export interface ConversationDetail extends ConversationListItem {
  as_of: string; messages: ConversationMessage[];
  events: { event_type: "RESOLVED" | "REOPENED"; source: "email" | "workflow"; email_id: number | null; evidence: string; occurred_at: string }[];
}

export interface SimulationStatus { active: boolean; current_time: string; real_time: string; simulation_started_from: string | null; advanced_hours: number }
export interface SimulationChange {
  email_id: number; conversation_id: number; subject: string;
  before: { score: number; level: PriorityLevel }; after: { score: number; level: PriorityLevel };
  changed_factors: Partial<Record<FactorName, { before: number; after: number }>>; rules_after: string[];
}
export interface SimulationResult extends SimulationStatus { previous_time: string; open_cases_recalculated: number; changed: number; level_changes: number; items: SimulationChange[] }
export interface SimulationAdvanceRequest { hours: number; start?: "latest_email" | "now"; start_at?: string }

export interface ComponentState { ready: boolean; error?: string; version?: string; model?: string; trained_on_real_dataset?: boolean }
export interface Readiness { status: "ready" | "degraded" | "not_ready"; components: Record<"database" | "classification_model" | "priority_model" | "nlp_model" | "embedding_model", ComponentState> }

export interface MetricSummary { samples: number; accuracy: number; macro_precision: number; macro_recall: number; macro_f1: number; weighted_f1: number }
export interface ClassMetrics { precision: number; recall: number; f1: number; support: number }
export interface DefinedRate { value: number | null; definition: string; denominator: number }
export interface UrgencyMetrics { critical_recall: DefinedRate; missed_critical_count: number; critical_predicted_as_not_urgent: number; false_urgency_rate: DefinedRate }
export interface EvaluationReport extends MetricSummary {
  generated_at: string; trained_on_real_dataset: boolean; model_version: string; split: string; per_class: Record<string, ClassMetrics>;
  accuracy_95pct_interval: [number, number]; majority_class_accuracy: number;
  review_policy: { share_accepted: number; accuracy_when_accepted: number | null; accuracy_when_sent_to_review: number | null };
  latency: { single_email_ms_median: number; single_email_ms_p95: number; runs: number }; routing_accuracy?: DefinedRate; note?: string;
}
export interface ScenarioReport {
  samples: number; families: number; model_a_keyword_baseline: MetricSummary & { urgency: UrgencyMetrics }; model_c_hybrid: MetricSummary & { urgency: UrgencyMetrics };
  priority_accuracy_by_scenario: Record<string, { accuracy: number; support: number }>;
}
export interface Analytics {
  classification: EvaluationReport;
  priority: {
    source_labels_public_test: EvaluationReport;
    operational_levels_synthetic_scenarios?: {
      generated_at: string; ground_truth_status: string; caution: string; holdout_meaning: string;
      processing: { emails: number; failures: number; seconds: number; ms_per_email: number; includes: string }; holdout: ScenarioReport; development: ScenarioReport;
    };
  };
  comparison: {
    category: { records: string; model_a_keyword_baseline: MetricSummary; model_b_trained: MetricSummary; routing_accuracy: { model_a_keyword_baseline: number; model_b_trained: number } };
    priority: { records: string; model_a_keyword_baseline: MetricSummary; model_b_trained: MetricSummary };
    operational_priority?: { records: string; model_a_keyword_baseline: MetricSummary & { urgency: UrgencyMetrics }; model_c_hybrid: MetricSummary & { urgency: UrgencyMetrics } };
  };
  leakage_audit_status: string;
  leakage_audit: {
    status: string; generated_at: string; scope: string; models_audited: string[]; split_counts: Record<string, number>;
    checks: { check: string; status: "PASS" | "FAIL" | "NOT_VERIFIABLE"; reason: string | null }[]; duplicate_counts: Record<string, number>; temporal_checks: string;
  };
}
export interface ConfusionMatrixData { labels: string[]; matrix: number[][]; orientation: string; samples: number; model_version: string }
export interface Misclassifications {
  samples: number; errors: number; examples_note: string;
  most_frequent: { true: string; predicted: string; count: number; share_of_true_class: number }[];
  examples: { record_id: string; true: string; predicted: string; probability: number }[];
}
