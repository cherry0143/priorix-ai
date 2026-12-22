import type { PriorityLevel, WorkflowState } from "./api";

export interface InboxRow {
  id: number; sender: string; subject: string; receivedAt: string; category: string | null; department: string | null; priority: PriorityLevel | null; score: number | null;
  needsReview: boolean; isDuplicate: boolean; corrected: boolean;
  preview: string; deadline: string | null; state: WorkflowState | null; messages: number; followUps: number;
}
export interface PrioritySlice { level: PriorityLevel; count: number; share: number }
