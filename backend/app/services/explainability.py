"""Builds review and explanation payloads from stored evidence. Adds no new reasoning."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import Email, Feedback, Prediction
from app.repositories import conversation_repository, email_repository
from app.services.conversation_service import summarize


def effective_values(email: Email, prediction: Prediction, feedback: list[Feedback]) -> dict:
    """What an operator should act on: the latest human correction, otherwise the prediction."""
    values = {}
    predicted = {"category": prediction.category, "priority": email.current_level, "department": prediction.department}
    for name, value in predicted.items():
        correction = next((f for f in reversed(feedback) if getattr(f, f"corrected_{name}")), None)
        values[name] = {
            "value": getattr(correction, f"corrected_{name}") if correction else value,
            "source": "human_override" if correction else "prediction",
            "predicted_value": value,
            "override_reason": (f"Corrected by {correction.reviewer}" + (f": {correction.comment}" if correction.comment else "")) if correction else None,
            "overridden_at": correction.created_at if correction else None,
        }
    return values


def entity_payload(email: Email) -> dict:
    items = [{"entity_type": e.entity_type, "original_value": e.original_value, "normalized_value": e.normalized_value, "evidence": e.evidence,
              "field": e.field, "start": e.start, "end": e.end, "method": e.method, "attributes": e.attributes} for e in email.entities]

    def pick(*types: str) -> list[dict]:
        return [i for i in items if i["entity_type"] in types]

    return {
        "names": pick("PERSON"), "organizations": pick("ORGANIZATION"), "locations": pick("LOCATION"),
        "dates": pick("DATE", "DEADLINE"), "deadlines": pick("DEADLINE"),
        "reference_numbers": pick("INVOICE_NUMBER", "TICKET_NUMBER", "ORDER_ID", "PURCHASE_ORDER", "REFERENCE_ID"),
        "monetary_amounts": pick("MONETARY_AMOUNT"), "email_addresses": pick("EMAIL_ADDRESS"),
    }


def workflow_payload(w) -> dict:
    return {"id": w.id, "action_type": w.action_type, "department": w.department, "recommended_action": w.recommended_action,
            "evidence": w.evidence or None, "source": w.source, "state": w.state, "assignee": w.assignee}


def priority_payload(prediction: Prediction) -> dict:
    d = prediction.priority_details
    return {"level": d["level"], "score": d["score"], "raw_score": d["raw_score"], "factors": d["factors"], "applied_rules": d["rules"],
            "fake_urgency": d["fake_urgency"], "hidden_critical": d["hidden_critical"], "calculated_for": d["as_of"],
            "source_priority_model": {"label": prediction.ml_priority_label, **prediction.ml_priority_details,
                                      "version": prediction.priority_model_version}}


def build_review(session: Session, email: Email) -> dict:
    """The consolidated single-email response."""
    prediction = email.predictions[-1]
    feedback = email_repository.corrections(session, email.id)
    case = conversation_repository.load_cases(session, [email.conversation_id])[email.conversation_id]
    latest = max(m.received_at for m in case.messages)
    return {
        "id": email.id,
        "email": {"message_id": email.message_id, "sender": email.sender, "recipients": email.recipients, "subject": email.subject,
                  "body": email.body_text, "received_at": email.received_at, "is_auto_reply": email.is_auto_reply},
        "prediction": {
            "id": prediction.id, "category": prediction.category, "department": prediction.department, "category_engine": prediction.category_engine,
            "category_details": prediction.category_details, "classifier_version": prediction.classifier_version,
            "priority": priority_payload(prediction), "predicted_at": prediction.created_at,
            "needs_review": prediction.needs_review, "review_reasons": prediction.review_reasons},
        "current_priority": {"level": email.current_level, "score": email.current_score},
        "effective": effective_values(email, prediction, feedback),
        "entities": entity_payload(email),
        "requested_actions": prediction.signals["actions"],
        "workflows": [workflow_payload(w) for w in email.workflows],
        "conversation": {"id": email.conversation_id, "match_type": email.match_type, "match_evidence": email.match_evidence,
                         "as_of": latest, **summarize(case, latest)},
        "duplicate": {"is_duplicate": email.duplicate_of_id is not None, "duplicate_of": email.duplicate_of_id,
                      "reason": prediction.signals["duplicate_reason"]},
        "feedback_count": len(feedback),
    }


def build_explanation(email: Email) -> dict:
    prediction = email.predictions[-1]
    details, priority, signals = prediction.category_details, prediction.priority_details, prediction.signals
    rule_evidence = [{"factor": n, "points": f["points"], "explanation": f["explanation"],
                      "evidence": [e for e in f["evidence"] if e["type"] == "rule"]}
                     for n, f in priority["factors"].items() if any(e["type"] == "rule" for e in f["evidence"])]
    conversation_evidence = [{"factor": n, "points": f["points"], "explanation": f["explanation"],
                              "evidence": [e for e in f["evidence"] if e["type"] == "conversation"]}
                             for n, f in priority["factors"].items() if any(e["type"] == "conversation" for e in f["evidence"])]
    return {
        "email_id": email.id,
        "category": {"value": prediction.category, "engine": prediction.category_engine, "version": prediction.classifier_version, **details},
        "department": {"value": prediction.department, "reason": f"Configured default department of category '{prediction.category}'"
                       if prediction.category else "No category was assigned"},
        "priority": priority_payload(prediction),
        "model_evidence": {"category_terms": details["model_evidence"], "priority_terms": prediction.ml_priority_details["model_evidence"],
                           "method": "TF-IDF value x (class coefficient - mean coefficient) of the fitted linear model"},
        "rule_evidence": rule_evidence,
        "rules_applied": priority["rules"],
        "conversation_evidence": {"match_type": email.match_type, "match": email.match_evidence, "factors": conversation_evidence},
        "deadlines": [{"value": e.normalized_value, "phrase": e.original_value, "evidence": e.evidence, "attributes": e.attributes}
                      for e in email.entities if e.entity_type == "DEADLINE"],
        "requested_actions": signals["actions"],
        "suspicious_instructions": signals["instruction_to_system"],
        "needs_review": prediction.needs_review,
        "review_reasons": prediction.review_reasons,
    }
