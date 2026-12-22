from __future__ import annotations

from pydantic import BaseModel


class CountItem(BaseModel):
    name: str | None
    count: int


class DeadlineCounts(BaseModel):
    approaching: int
    overdue: int
    window_hours: int


class Dashboard(BaseModel):
    total_emails: int
    by_priority: list[CountItem]
    by_category: list[CountItem]
    by_department: list[CountItem]
    needs_review: int
    duplicates: int
    human_corrections: int
    conversations: int
    open_conversations: int
    critical_unresolved: int
    deadlines: DeadlineCounts
    workflow_states: list[CountItem]
    top_priority_emails: list[dict]
