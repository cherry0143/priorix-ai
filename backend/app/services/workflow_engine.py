"""Workflow recommendations and local state changes. Nothing here performs an external action."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError
from app.models import Category, ConversationEvent, Email, Workflow, WorkflowEvent, WorkflowRule
from app.services.action_extractor import INTENTS, RequestedAction

STATES = ("RECEIVED", "CLASSIFIED", "ASSIGNED", "IN_PROGRESS", "RESOLVED", "REOPENED")
TRANSITIONS = {
    "RECEIVED": {"CLASSIFIED"},
    "CLASSIFIED": {"ASSIGNED", "IN_PROGRESS", "RESOLVED"},
    "ASSIGNED": {"IN_PROGRESS", "RESOLVED", "CLASSIFIED"},
    "IN_PROGRESS": {"ASSIGNED", "RESOLVED"},
    "RESOLVED": {"REOPENED"},
    "REOPENED": {"ASSIGNED", "IN_PROGRESS", "RESOLVED"},
}

# (name, description, department, action, SLA hours, examples)
DEFAULT_CATEGORIES = [
    ("Technical Support", "Errors, crashes and malfunctions in software or devices", "IT", "Create support ticket", 24,
     ["The application shows an error and crashes", "A feature stopped working after the update"]),
    ("Product Support", "Help with using, configuring or understanding a product", "Product", "Assign a product specialist", 48,
     ["How do I use this feature?", "Where is this option in the product?"]),
    ("Customer Service", "Complaints, feedback and account assistance for customers", "Customer Service", "Respond to the customer", 48,
     ["I am unhappy with the service I received", "Please update my customer details"]),
    ("IT Support", "Internal IT needs such as access, passwords, devices and networks", "IT", "Create IT helpdesk ticket", 24,
     ["Please give me access to the shared folder", "My laptop cannot connect to the VPN"]),
    ("Billing and Payments", "Invoices, charges, refunds and payment problems", "Finance", "Verify transaction", 48,
     ["Please send a copy of the invoice", "I was charged twice and want a refund", "Payment for the invoice is pending"]),
    ("Returns and Exchanges", "Returning, exchanging or replacing purchased goods", "Operations", "Verify return eligibility", 72,
     ["The item arrived damaged, please replace it", "I want to return my order"]),
    ("Service Outages and Maintenance", "Service disruption, downtime and maintenance", "IT", "Open an incident", 8,
     ["The service is down for all users", "The website has been unreachable since morning"]),
    ("Sales and Pre-Sales", "Pricing, quotations, demos and purchase enquiries", "Sales", "Assign representative", 48,
     ["Please send a quotation for your product", "We would like a product demo and pricing"]),
    ("Human Resources", "Leave, payroll, recruitment and employee matters", "HR", "Review employee request", 72,
     ["I would like to apply for leave", "There is a mistake in my salary slip", "Submit your tax documents to HR"]),
    ("General Inquiry", "General questions that fit no other category", "Administration", "Review and route manually", 72,
     ["What are your office hours?", "General information for everyone"]),
    ("Procurement", "Vendor onboarding, purchase orders, tenders and supplier contracts", "Procurement", "Verify vendor request", 72,
     ["Request to register our company as an approved supplier", "Please issue the purchase order for the approved quotation",
      "Submission of vendor documents for a tender", "Delivery status of goods ordered under our purchase order"]),
]

_INCIDENTS = {
    "safety_hazard": ("Administration", "Start the emergency and site-safety procedure"),
    "security_breach": ("IT", "Open a security incident and assess containment"),
    "data_loss": ("IT", "Open a data-loss incident and check backups"),
    "payment_failure_at_scale": ("Finance", "Open a payment incident with the gateway provider"),
}
_DEFAULT_INCIDENT = ("IT", "Open a critical incident and assign an owner")


def seed_defaults(session: Session, now: datetime) -> None:
    """Insert missing defaults without overwriting administrator changes."""
    existing = set(session.scalars(select(Category.name)))
    for name, description, department, action, sla, examples in DEFAULT_CATEGORIES:
        if name not in existing:
            session.add(Category(name=name, description=description, default_department=department, default_action=action,
                                 sla_hours=sla, example_phrases=examples, created_at=now, updated_at=now))
    known = set(session.scalars(select(WorkflowRule.action_type)))
    for intent in INTENTS:
        if intent.action_type not in known:
            session.add(WorkflowRule(action_type=intent.action_type, department=intent.department, recommended_action=intent.recommended_action))
    session.flush()


def recommend(session: Session, email: Email, category: Category | None, actions: list[RequestedAction], signals: dict, now: datetime) -> list[Workflow]:
    """One task per requested action; the category default only when nothing specific was asked."""
    if email.duplicate_of_id or signals["is_auto_reply"] or signals["resolution"] or (
            signals["promotional"] and not any(h["severity"] >= 0.7 for h in signals["impact"])):
        return []
    tasks: list[Workflow] = []

    def add(kind: str, department: str, action: str, evidence: str, source: str) -> None:
        tasks.append(Workflow(email_id=email.id, action_type=kind, department=department, recommended_action=action, evidence=evidence,
                              source=source, state="CLASSIFIED", created_at=now, updated_at=now))

    critical = next((h for h in signals["impact"] if h["critical"]), None)
    if critical:
        add("incident_response", *_INCIDENTS.get(critical["signal"], _DEFAULT_INCIDENT), critical["evidence"], "critical_risk_rule")
    rules = {r.action_type: r for r in session.scalars(select(WorkflowRule).where(WorkflowRule.is_active))}
    for action in actions:
        if rule := rules.get(action.action_type):
            add(action.action_type, rule.department, rule.recommended_action, action.evidence, "action_rule")
    if not tasks and category and signals["requires_response"]:
        add("category_default", category.default_department, category.default_action, "", "category_default")
    for task in tasks:
        task.events = [
            WorkflowEvent(from_state=None, to_state="RECEIVED", actor="system", occurred_at=now),
            WorkflowEvent(from_state="RECEIVED", to_state="CLASSIFIED", actor="system", occurred_at=now),
        ]
    session.add_all(tasks)
    session.flush()
    return tasks


def change_state(session: Session, workflow: Workflow, state: str, actor: str, note: str, now: datetime) -> bool:
    """Apply an approved transition. Returns True when the conversation status changed."""
    if state not in TRANSITIONS[workflow.state]:
        allowed = sorted(TRANSITIONS[workflow.state])
        raise ConflictError(f"Cannot move from {workflow.state} to {state}", {"allowed": allowed})
    session.add(WorkflowEvent(workflow_id=workflow.id, from_state=workflow.state, to_state=state, actor=actor, note=note, occurred_at=now))
    workflow.state, workflow.updated_at = state, now
    session.flush()
    conversation_id = workflow.email.conversation_id
    if state == "REOPENED":
        kind = "REOPENED"
    elif state == "RESOLVED" and not session.scalars(
            select(Workflow.id).join(Email).where(Email.conversation_id == conversation_id, Workflow.state != "RESOLVED")).first():
        kind = "RESOLVED"
    else:
        return False
    session.add(ConversationEvent(conversation_id=conversation_id, event_type=kind, source="workflow",
                                  evidence=f"Workflow {workflow.id} set to {state} by {actor}", occurred_at=now))
    session.flush()
    return True
