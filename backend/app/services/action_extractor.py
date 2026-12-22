"""Requested-action extraction with deterministic intent patterns."""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass

from app.services.preprocessing import CleanEmail
from app.services.text_utils import sentences


@dataclass(frozen=True)
class ActionIntent:
    action_type: str
    department: str
    recommended_action: str
    pattern: re.Pattern


def _intent(action_type: str, department: str, recommended: str, pattern: str) -> ActionIntent:
    return ActionIntent(action_type, department, recommended, re.compile(pattern, re.I))


_G = r"(?:[\w'’#/&-]+\s+){0,5}"  # up to five words between verb and object

INTENTS: tuple[ActionIntent, ...] = (
    _intent("refund_payment", "Finance", "Verify the transaction and review the refund request",
            rf"\brefund\b|\brevers(?:e|al)\b {_G}(?:charge|payment|transaction|amount|debit)|\breturn (?:my|our|the) money\b|\bcredit back\b"),
    _intent("reset_password", "IT", "Verify identity and process the password reset request",
            rf"\breset(?:ting)? {_G}(?:password|passcode|pin|mfa|credentials)|\bpassword reset\b|\bunlock (?:my|the|our|his|her) {_G}account"),
    _intent("send_invoice", "Finance", "Prepare the requested invoice or billing document",
            rf"\b(?:send|share|provide|resend|email|issue|forward|generate|attach|get) {_G}(?:invoice|receipt|bill|statement|credit note|gst certificate)\b"),
    _intent("correct_billing", "Finance", "Check the billing record and correct any error",
            rf"\b(?:correct|fix|rectify|adjust|revise|amend) {_G}(?:invoice|bill|billing|charge|gst|tax)\b"),
    _intent("process_payment", "Finance", "Verify and schedule the payment for approval",
            rf"\b(?:release|process|clear|make|expedite|settle|remit|disburse) {_G}(?:payment|dues|reimbursement|balance)\b"),
    _intent("correct_payroll", "HR", "Review the payroll or salary discrepancy",
            rf"\b(?:correct|fix|check|credit|review|process|rectify|release) {_G}(?:salary|payroll|payslip|pf|overtime)\b|\b(?:send|share|provide) {_G}(?:payslip|form 16|salary slip)\b"),
    _intent("approve_leave", "HR", "Review the leave request",
            rf"\b(?:approve|grant|sanction|consider|process) {_G}(?:leave|time off|vacation)\b|\b(?:apply(?:ing)? for|request(?:ing)?|need|take) {_G}(?:leave|time off)\b"),
    _intent("provide_hr_document", "HR", "Prepare the requested HR document",
            rf"\b(?:send|share|provide|issue|need|prepare) {_G}(?:experience letter|relieving letter|employment letter|offer letter|employment certificate|address proof letter)\b"),
    _intent("grant_access", "IT", "Review and approve the access request",
            rf"\b(?:grant|give|provide|enable|restore|need|provision|create) {_G}(?:access|permissions?|login credentials|user accounts?)\b|\b(?:revoke|disable|remove) {_G}(?:access|permissions?|account)\b"),
    _intent("restore_service", "IT", "Create an incident ticket and investigate",
            rf"\b(?:fix|resolve|investigate|restore|look into|troubleshoot|repair|check) {_G}(?:issue|problem|error|server|system|outage|bug|network|connection|laptop|printer|vpn|service|website|portal|app|application|fault|crash)\b"),
    _intent("install_software", "IT", "Create a ticket for the installation or upgrade",
            rf"\b(?:install|upgrade|set ?up|configure|update) {_G}(?:software|license|laptop|application|workstation|tool|client|printer|vpn)\b"),
    _intent("replace_item", "Operations", "Verify the order and arrange the replacement or return",
            rf"\b(?:replace|exchange|swap) {_G}\w+|\b(?:send|ship|arrange|need|want) {_G}replacement\b|\b(?:arrange|schedule) {_G}(?:pickup|return)\b"),
    _intent("track_order", "Operations", "Check the shipment and share its status",
            rf"\b(?:track|expedite|dispatch|ship|deliver) {_G}(?:order|shipment|parcel|package|consignment|material|goods)\b|\bwhere is my (?:order|package|parcel)\b"),
    _intent("cancel_service", "Customer Service", "Confirm the cancellation request with the customer",
            rf"\b(?:cancel|terminate|discontinue|close) {_G}(?:subscription|order|account|plan|service|membership|booking|contract)\b"),
    _intent("send_quote", "Sales", "Assign a representative to prepare the quotation",
            rf"\b(?:send|share|provide|need|prepare|get) {_G}(?:quote|quotation|pricing|price list|proposal|brochure|estimate)\b"),
    _intent("schedule_meeting", "Administration", "Propose a time and confirm the meeting",
            rf"\b(?:schedule|arrange|set ?up|book|reschedule|organi[sz]e) {_G}(?:meeting|call|demo|appointment|session|interview|visit)\b"),
    _intent("verify_vendor", "Procurement", "Verify the vendor request",
            rf"\b(?:verify|approve|onboard|register|evaluate|review) {_G}(?:vendor|supplier|purchase order|po|purchase request|tender|bid)\b|\b(?:raise|issue|release) {_G}(?:purchase order|po)\b"),
    _intent("update_details", "Customer Service", "Verify and update the record",
            rf"\b(?:update|change|modify|correct) {_G}(?:address|phone|contact|mobile number|email address|bank details|profile|records?|nominee|details)\b"),
    _intent("review_document", "Administration", "Review the document and respond",
            rf"\b(?:review|sign|approve|go through|proofread|vet) {_G}(?:document|contract|agreement|report|draft|proposal|policy|deck|presentation|budget|nda|minutes)\b"),
    _intent("send_document", "Administration", "Locate and share the requested document",
            rf"\b(?:send|share|provide|submit|forward|upload) {_G}(?:document|report|contract|agreement|file|minutes|certificate|copy|details|documents|list|deck|presentation|timesheet|figures|data)\b"),
    _intent("provide_update", "Customer Service", "Check the open case and send a status update",
            rf"\bany (?:updates?|news|progress|luck|word)\b|\b(?:provide|share|give|send|need|want) {_G}(?:update|status)\b|\bupdate me\b|\blet (?:me|us) know (?:the|about|when|if)\b|\bstill waiting\b|\bwaiting (?:for|on) (?:a |your )?(?:response|reply|update)\b"),
)
INTENT_BY_TYPE = {i.action_type: i for i in INTENTS}

_REQUEST_CUE = re.compile(
    r"\b(?:please|kindly|pls|plz|could you|can you|would you|will you|can someone|could someone|i need|we need|need|need you to|i want|we want|"
    r"i(?:'d| would) (?:also )?like|we(?:'d| would) (?:also )?like|requesting|i request|we request|request you|request to|needs? to be|must be|should be|"
    r"help (?:me|us)|i am looking for|we are looking for|need to|appreciate if|grateful if|any (?:updates?|news|progress|luck|word)|waiting|applying for|apply for|where is my|let (?:me|us) know)\b", re.I)
# "Refund received" and "Issue with login" start with nouns, so those words need an object.
_IMPERATIVE = re.compile(r"^(?:and |also |then |next,? |(?:once|when) [\w\s]{1,25}, |\W|\d+[.)]?\s*)*(?:(?:reset|send|resend|share|provide|cancel|fix|approve|arrange|replace|verify|check|investigate|"
                         r"restore|grant|install|resolve|need)\b|(?:refund|update|schedule|process|release|review|track|correct|issue|raise)\s+(?:my|the|our|me|us|this|it|a|an|all)\b)", re.I)
_NEGATED = re.compile(r"\b(?:do not|don'?t|no need to|not (?:asking|requesting|looking) (?:for|to)|never|without|instead of|rather than|no longer (?:need|want|require))\s+(?:[\w']+\s+){0,3}$", re.I)
_DONE = re.compile(r"\b(?:already|has been|have been|was|were|thanks for|thank you for|received (?:the|my|our)|i have|we have|i've|we've|you have|you've|you already|they have)\s+(?:[\w']+\s+){0,2}$", re.I)
_PROMISE = re.compile(r"\b(?:i|we|he|she|they|team)(?:'ll| will| shall)\s+(?:[\w']+\s+){0,3}$", re.I)


@dataclass
class RequestedAction:
    action_type: str
    evidence: str
    phrase: str
    field: str
    start: int
    end: int
    method: str = "intent_rule"

    def as_dict(self) -> dict:
        return asdict(self)


def extract_actions(email: CleanEmail) -> list[RequestedAction]:
    """One entry per distinct requested action, in order of appearance."""
    text = email.analysis_text
    actions: dict[str, RequestedAction] = {}
    for sentence in sentences(text):
        is_request = _REQUEST_CUE.search(sentence.text) or _IMPERATIVE.search(sentence.text)
        if not is_request:
            continue
        for intent in INTENTS:
            for match in intent.pattern.finditer(sentence.text):
                before = sentence.text[:match.start()]
                if _NEGATED.search(before) or _DONE.search(before) or _PROMISE.search(before):
                    continue
                if intent.action_type not in actions:
                    start = sentence.start + match.start()
                    where, a, b = email.locate(start, start + len(match.group()))
                    actions[intent.action_type] = RequestedAction(intent.action_type, sentence.text, match.group().strip(), where, a, b)
                break
    # A specific document request also matches the generic one; keep the specific one.
    specific = {"send_invoice", "correct_payroll", "provide_hr_document", "send_quote"}
    if "send_document" in actions and any(
            k in actions and actions[k].evidence == actions["send_document"].evidence for k in specific):
        generic = actions["send_document"]
        if any(actions[k].start <= generic.start < actions[k].end for k in specific if k in actions):
            del actions["send_document"]
    return sorted(actions.values(), key=lambda a: (a.field != "subject", a.start))
