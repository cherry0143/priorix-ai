"""Hybrid entity extraction: regex for identifiers, rules + dateparser for dates, spaCy for names."""
from __future__ import annotations

import logging
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, time, timedelta, timezone
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo

import dateparser

from app.services.preprocessing import CleanEmail
from app.services.text_utils import Span, sentence_at, sentences

logger = logging.getLogger("priorix.nlp")


@dataclass
class Entity:
    entity_type: str
    original_value: str
    normalized_value: str | None
    evidence: str
    field: str
    start: int | None
    end: int | None
    method: str
    attributes: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        return asdict(self)


# --------------------------------------------------------------------------- identifiers
_CODE = r"[A-Z0-9]+(?:[-/][A-Z0-9]+)*"
_ID_PATTERNS: list[tuple[str, re.Pattern]] = [
    ("INVOICE_NUMBER", re.compile(rf"\b(INV[-/#]?{_CODE})\b", re.I)),
    ("INVOICE_NUMBER", re.compile(rf"\binvoice\s*(?:no\.?|number|id)?\s*[:#]?\s*({_CODE})\b", re.I)),
    ("TICKET_NUMBER", re.compile(rf"\b((?:TKT|TICKET|INC|SR)[-/#]{_CODE})\b", re.I)),
    ("TICKET_NUMBER", re.compile(rf"\bticket\s*(?:no\.?|number|id)?\s*[:#]?\s*({_CODE})\b", re.I)),
    ("ORDER_ID", re.compile(rf"\b((?:ORD|ORDER)[-/#]{_CODE})\b", re.I)),
    ("ORDER_ID", re.compile(rf"\border\s*(?:no\.?|number|id)?\s*[:#]?\s*({_CODE})\b", re.I)),
    ("PURCHASE_ORDER", re.compile(rf"\b(PO[-/#]{_CODE})\b", re.I)),
    ("REFERENCE_ID", re.compile(rf"\b((?:REF|CASE|TXN|UTR|REQ|CLM|CRN|EMP|CTR|RMA|PRJ|SHP|VEN)[-/#]{_CODE})\b", re.I)),
    ("REFERENCE_ID", re.compile(
        rf"\b(?:reference|ref|case|transaction|claim|request|tracking)\s*(?:no\.?|number|id)?\s*[:#]?\s*({_CODE})\b", re.I)),
]
REFERENCE_TYPES = {"INVOICE_NUMBER", "TICKET_NUMBER", "ORDER_ID", "PURCHASE_ORDER", "REFERENCE_ID"}
_EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")

# --------------------------------------------------------------------------- money
_NUMBER = r"\d+(?:,\d{2,3})*(?:\.\d+)?"
_SCALE = r"(?:\s*(lakhs?|lacs?|crores?|cr|k|thousand|million|mn|billion|bn)\b)?"
_MONEY = [
    re.compile(rf"(?P<cur>₹|\bRs\.?|\bINR|\bUS\$|\bUSD|\$|€|\bEUR|£|\bGBP|\bAED|\bSGD)\s*(?P<num>{_NUMBER}){_SCALE}(?:/-)?", re.I),
    re.compile(rf"\b(?P<num>{_NUMBER}){_SCALE}\s*(?P<cur>rupees|INR|USD|dollars|EUR|euros|GBP|pounds|AED|SGD)\b", re.I),
    re.compile(rf"\b(?P<num>{_NUMBER})\s*(?P<ind>lakhs?|lacs?|crores?)\b(?!\s*(?:rupees|INR|users|customers|people|records))", re.I),
]
_CURRENCY = {"₹": "INR", "rs": "INR", "rs.": "INR", "inr": "INR", "rupees": "INR", "$": "USD", "us$": "USD",
             "usd": "USD", "dollars": "USD", "€": "EUR", "eur": "EUR", "euros": "EUR", "£": "GBP", "gbp": "GBP",
             "pounds": "GBP", "aed": "AED", "sgd": "SGD"}
_MULTIPLIER = {"lakh": 100_000, "lac": 100_000, "crore": 10_000_000, "cr": 10_000_000, "k": 1_000, "thousand": 1_000,
               "million": 1_000_000, "mn": 1_000_000, "billion": 1_000_000_000, "bn": 1_000_000_000}

# --------------------------------------------------------------------------- dates
_MONTH = (r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|"
          r"oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)")
_DAY = r"(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)"
_WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
_COUNT = r"(?:\d{1,3}|an?|one|two|three|four|five|six|seven|eight|nine|ten|twelve|twenty[- ]four|forty[- ]eight)"
_WORD_NUMBERS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
                 "nine": 9, "ten": 10, "twelve": 12, "twenty four": 24, "forty eight": 48}
_UNIT = r"(?:minutes?|mins?|hours?|hrs?|(?:business |working )?days?|weeks?)"

_DATE_PATTERNS: list[tuple[str, re.Pattern]] = [
    ("explicit", re.compile(r"\b\d{4}-\d{2}-\d{2}\b")),
    ("explicit", re.compile(r"(?<![\w/-])\d{1,2}[/-]\d{1,2}[/-]\d{4}(?![\w/-])")),
    ("explicit", re.compile(rf"\b\d{{1,2}}(?:st|nd|rd|th)?\s+(?:of\s+)?{_MONTH}\b\.?(?:,?\s+\d{{4}}\b)?", re.I)),
    ("explicit", re.compile(rf"\b{_MONTH}\.?\s+\d{{1,2}}(?:st|nd|rd|th)?\b(?!\s*%)(?:,?\s+\d{{4}}\b)?", re.I)),
    ("ago", re.compile(rf"\b(?P<n>{_COUNT})\s+(?P<unit>{_UNIT})\s+(?:ago|back)\b", re.I)),
    ("within", re.compile(rf"\b(?:with ?in|in)\s+(?:the\s+)?(?:next\s+)?(?P<n>{_COUNT})\s+(?P<unit>{_UNIT})\b", re.I)),
    ("day_after_tomorrow", re.compile(r"\bday after tomm?orr?ow\b", re.I)),
    ("tomorrow", re.compile(r"\b(?:tomm?orr?ow|tmrw|tmr)\b", re.I)),
    ("yesterday", re.compile(r"\byesterday\b", re.I)),
    ("end_of_day", re.compile(r"\b(?:end of (?:the )?(?:business )?day|close of business)(?:\s+today)?\b|\b(?:EOD|COB)\b(?:\s+today)?", re.I)),
    ("end_of_week", re.compile(r"\bend of (?:the |this )?week\b|\bEOW\b", re.I)),
    ("end_of_month", re.compile(r"\bend of (?:the |this )?month\b|\bmonth[- ]end\b", re.I)),
    ("last_period", re.compile(r"\blast (?:week|month|year|quarter|night)\b", re.I)),
    ("next_week", re.compile(r"\bnext week\b", re.I)),
    ("weekday", re.compile(rf"\b(?:(?P<mod>next|this|coming|last|past)\s+)?(?P<day>{_DAY})\b", re.I)),
    ("today", re.compile(r"\b(?:today|tonight|this (?:morning|afternoon|evening))\b", re.I)),
]
_TIME = re.compile(r"\b(?P<h>\d{1,2})(?:[:.](?P<m>\d{2}))?\s*(?P<ap>a\.?m\b\.?|p\.?m\b\.?)|\b(?P<h24>[01]?\d|2[0-3]):(?P<m24>[0-5]\d)\b"
                   r"|\b(?P<word>noon|midnight)\b", re.I)
_TIME_JOIN = re.compile(r"^[\s,(]*(?:at|by|before|on|around|till|until)?[\s,]*(?:the\s+)?$", re.I)
_ZONE_TAIL = re.compile(r"\s*(?:IST|hrs)\b")

_DEADLINE_LEAD = re.compile(
    r"(?:\b(?:by|before|until|till|no later than|not later than|latest(?: by)?|on or before|prior to|due(?: date)?(?: (?:is|on|by|for|today|at))*|"
    r"deadline(?: (?:is|of|on|for [\w\s]{1,40} is))?|last date(?: [\w\s]{0,30})? is|expir(?:es?|ing|y)(?: (?:on|at|in|is))*|"
    r"clos(?:es?|ing)(?: (?:on|at|in))*|ends?(?: (?:on|at))*|lapses?(?: on)?|cut-?off(?: (?:is|on|at))*))[\s:,-]*(?:the\s+)?$", re.I)
_DEADLINE_CONTEXT = re.compile(r"\b(?:deadline|due|cut-?off|last date|expires?|closes?|lapses?|must be (?:submitted|filed|paid|completed))\b", re.I)
_PAST_DEADLINE = re.compile(
    r"\b(?:was|were|had been) (?:originally |initially )?(?:due|supposed to|scheduled|promised)\b|\b(?:deadline|due date|last date)(?: [\w\s]{0,30})? (?:was|had)\b|"
    r"\b(?:missed|previous|earlier|original|old|past|last (?:year|month|quarter)'?s?) (?:\w+ ){0,2}(?:deadline|due date)\b", re.I)
_UNMET = re.compile(r"\b(?:still|not yet|hasn'?t|haven'?t|has not|have not|not been|pending|outstanding|overdue|unpaid|past due|not received|awaiting|no response)\b", re.I)
_MET = re.compile(r"\b(?:was|were|has been|have been|already|successfully) (?:\w+ )?(?:met|completed|submitted|paid|closed|filed|delivered|resolved|settled|done)\b|\bwe met\b", re.I)
_MEETING = re.compile(r"\b(?:meeting|call|interview|webinar|appointment|conference|workshop|training|session|demo|stand-?up|town ?hall|catch[- ]?up|orientation|offsite|event)\b", re.I)
_PAST_VERB = re.compile(r"\b(?:was|were|had|did|paid|sent|raised|submitted|placed|received|ordered|purchased|reported|joined|spoke|wrote|emailed|called|completed|attended|delivered|debited|charged|happened|started|since|dated)\b", re.I)
_REQUEST = re.compile(r"\b(?:please|kindly|pls|plz|need|needs|require[sd]?|must|request|could you|can you|would you|want|asap|have to|has to)\b", re.I)
_COMMITMENT = re.compile(r"\b(?:I|we|(?:our|my|the) (?:\w+ )?team|he|she|they)(?:'ll| will| shall|'m going to|'re going to| am going to| are going to| promise to| commit to)\b"
                         r"(?! (?:need|require|have to|be charged|lose|miss|face))|\byou will (?:receive|get|have)\b", re.I)


def _count(value: str) -> int:
    value = value.lower().replace("-", " ")
    return int(value) if value.isdigit() else _WORD_NUMBERS[value]


def _add_business_days(moment: datetime, days: int) -> datetime:
    while days:
        moment += timedelta(days=1)
        days -= moment.weekday() < 5
    return moment


@dataclass
class _DateMention:
    start: int
    end: int
    kind: str
    moment: datetime | None  # application timezone
    has_time: bool = False
    ambiguous: bool = False
    method: str = "rule"


class EntityExtractor:
    def __init__(self, timezone_name: str, spacy_model: str | None):
        self.zone = ZoneInfo(timezone_name)
        self.spacy_model_name = spacy_model
        self.nlp = None
        self.error: str | None = None

    @property
    def ready(self) -> bool:
        return self.nlp is not None

    def load(self) -> bool:
        if not self.spacy_model_name:
            self.error = "spaCy is disabled"
            return False
        try:
            import spacy

            self.nlp = spacy.load(self.spacy_model_name, disable=["lemmatizer", "textcat"])
        except Exception as exc:
            self.error = f"{exc.__class__.__name__}: spaCy model '{self.spacy_model_name}' could not be loaded"
            logger.warning(self.error)
        return self.ready

    # ------------------------------------------------------------------ public
    def extract(self, email: CleanEmail, received_at: datetime) -> list[Entity]:
        if received_at.tzinfo is None:
            raise ValueError("received_at must be timezone-aware")
        text = email.analysis_text
        spans = sentences(text)
        found: list[Entity] = []
        taken: list[tuple[int, int]] = []

        def add(kind, start, end, normalized, method, **attributes) -> None:
            sentence = sentence_at(spans, start)
            where, local_start, local_end = email.locate(start, end)
            found.append(Entity(kind, text[start:end], normalized, sentence.text if sentence else text[start:end],
                                where, local_start, local_end, method, attributes))
            taken.append((start, end))

        for m in _EMAIL.finditer(text):
            add("EMAIL_ADDRESS", m.start(), m.end(), m.group().lower(), "regex")
        self._identifiers(text, taken, add)
        self._money(text, taken, add)
        self._dates(text, spans, received_at.astimezone(self.zone), taken, add)
        self._names(text, spans, taken, add)
        return sorted(found, key=lambda e: (e.field != "subject", e.start or 0))

    # ------------------------------------------------------------------ parts
    @staticmethod
    def _overlaps(start: int, end: int, taken: list[tuple[int, int]]) -> bool:
        return any(start < e and s < end for s, e in taken)

    def _identifiers(self, text, taken, add) -> None:
        for kind, pattern in _ID_PATTERNS:
            for m in pattern.finditer(text):
                value = m.group(1)
                digits = sum(c.isdigit() for c in value)
                # Words after "order" or "invoice" and short counts are not identifiers.
                if digits < 3 or re.fullmatch(r"\d{1,2}[-/]\d{1,2}[-/]\d{2,4}|\d{4}-\d{2}-\d{2}", value):
                    continue
                if self._overlaps(m.start(1), m.end(1), taken):
                    continue
                add(kind, m.start(1), m.end(1), re.sub(r"[/#]", "-", value.upper()), "regex")

    def _money(self, text, taken, add) -> None:
        for pattern in _MONEY:
            for m in pattern.finditer(text):
                if self._overlaps(m.start(), m.end(), taken):
                    continue
                groups = m.groupdict()
                scale = groups.get("ind") or next((g for g in m.groups() if g and g.lower().rstrip("s") in _MULTIPLIER), None)
                try:
                    amount = Decimal(m.group("num").replace(",", ""))
                except InvalidOperation:
                    continue
                if scale:
                    amount *= _MULTIPLIER[scale.lower().rstrip("s")]
                currency = _CURRENCY[groups["cur"].lower()] if groups.get("cur") else "INR"
                normalized = f"{currency} {amount.quantize(Decimal('0.01'))}"
                add("MONETARY_AMOUNT", m.start(), m.end(), normalized, "regex", amount=float(amount), currency=currency,
                    currency_inferred=not groups.get("cur"))

    # ------------------------------------------------------------------ dates
    def _dates(self, text, spans: list[Span], local: datetime, taken, add) -> None:
        mentions: list[_DateMention] = []
        for kind, pattern in _DATE_PATTERNS:
            for m in pattern.finditer(text):
                if self._overlaps(m.start(), m.end(), taken) or self._overlaps(
                        m.start(), m.end(), [(x.start, x.end) for x in mentions]):
                    continue
                sentence = sentence_at(spans, m.start())
                before = text[sentence.start:m.start()] if sentence else ""
                past = bool(_PAST_VERB.search(before[-60:])) and not _DEADLINE_LEAD.search(before)
                past = past or bool(_PAST_DEADLINE.search(before))
                mention = self._resolve(kind, m, local, past)
                if mention:
                    mentions.append(mention)
        times = [t for t in _TIME.finditer(text) if not self._overlaps(t.start(), t.end(), taken)
                 and not self._overlaps(t.start(), t.end(), [(x.start, x.end) for x in mentions])]
        mentions.sort(key=lambda x: x.start)
        for t in times:
            clock = self._clock_time(t)
            if clock is None:
                continue
            z = _ZONE_TAIL.match(text, t.end())
            end = z.end() if z else t.end()
            host = next((x for x in mentions if not x.has_time and x.moment and x.kind != "within" and (
                (x.end <= t.start() and _TIME_JOIN.match(text[x.end:t.start()]))
                or (end <= x.start and _TIME_JOIN.match(text[end:x.start])))), None)
            if host:
                host.moment = datetime.combine(host.moment.date(), clock, self.zone)
                host.start, host.end, host.has_time = min(host.start, t.start()), max(host.end, end), True
            else:
                moment = datetime.combine(local.date(), clock, self.zone)
                passed = moment < local
                sentence = sentence_at(spans, t.start())
                historical = sentence and _PAST_VERB.search(text[sentence.start:t.start()][-60:])
                if passed and not historical:
                    moment += timedelta(days=1)
                mentions.append(_DateMention(t.start(), end, "time", moment, True, passed))
        for x in mentions:
            role, attributes = self._role(text, spans, x, local)
            attributes |= {"has_time": x.has_time, "ambiguous": x.ambiguous, "expression": x.kind}
            utc = x.moment.astimezone(timezone.utc).isoformat() if x.moment else None
            add(role, x.start, x.end, utc, x.method, **attributes)

    @staticmethod
    def _clock_time(m: re.Match) -> time | None:
        if m.group("word"):
            return time(12) if m.group("word").lower() == "noon" else time(23, 59)
        if m.group("h24"):
            return time(int(m.group("h24")), int(m.group("m24")))
        hour, minute = int(m.group("h")), int(m.group("m") or 0)
        if not 1 <= hour <= 12 or minute > 59:
            return None
        return time(hour % 12 + (12 if m.group("ap").lower().startswith("p") else 0), minute)

    def _resolve(self, kind: str, m: re.Match, local: datetime, past: bool) -> _DateMention | None:
        """Turn an expression into a local datetime relative to the received time."""
        day_end = lambda d: datetime.combine(d, time(23, 59), self.zone)  # noqa: E731
        today = local.date()
        moment: datetime | None
        has_time = ambiguous = False
        method = "rule"
        if kind == "explicit":
            has_year = bool(re.search(r"\d{4}", m.group()))
            # dateparser does not know "5th of March"; the ordinal words carry no information.
            cleaned = re.sub(r"(?<=\d)(?:st|nd|rd|th)\b|\bof\b", "", m.group(), flags=re.I)
            iso = re.fullmatch(r"\d{4}-\d{2}-\d{2}", m.group())
            parsed = dateparser.parse(cleaned, languages=["en"], settings={
                "RELATIVE_BASE": local.replace(tzinfo=None), "DATE_ORDER": "YMD" if iso else "DMY",
                "PREFER_DATES_FROM": "past" if past else "future", "REQUIRE_PARTS": ["day", "month"]})
            if parsed is None:
                return None
            moment, ambiguous, method = day_end(parsed.date()), not has_year, "dateparser"
        elif kind in ("within", "ago"):
            n, unit = _count(m.group("n")), m.group("unit").lower()
            sign = -1 if kind == "ago" else 1
            if "business" in unit or "working" in unit:
                moment = day_end((_add_business_days(local, n) if sign > 0 else local - timedelta(days=n)).date())
            elif unit.startswith("min"):
                moment, has_time = local + sign * timedelta(minutes=n), True
            elif unit.startswith("h"):
                moment, has_time = local + sign * timedelta(hours=n), True
            else:
                moment = day_end(today + sign * timedelta(days=n * (7 if unit.startswith("week") else 1)))
        elif kind == "weekday":
            target = _WEEKDAYS.index(m.group("day").lower())
            modifier = (m.group("mod") or "").lower()
            if modifier in ("last", "past") or (past and modifier not in ("next", "coming", "this")):
                delta = -((today.weekday() - target) % 7 or 7)
            elif modifier == "next":  # the named day in the following calendar week
                delta = 7 - today.weekday() + target
                ambiguous = delta > 7
            else:
                delta = (target - today.weekday()) % 7
                if delta == 0 and modifier != "this":
                    delta, ambiguous = 7, True
            moment = day_end(today + timedelta(days=delta))
        elif kind == "end_of_day":
            moment, has_time = datetime.combine(today, time(18), self.zone), True
            if moment < local:
                moment = day_end(today)
        elif kind == "end_of_week":
            moment = day_end(today + timedelta(days=(4 - today.weekday()) % 7))
        elif kind == "end_of_month":
            first_next = (today.replace(day=1) + timedelta(days=32)).replace(day=1)
            moment = day_end(first_next - timedelta(days=1))
        elif kind == "next_week":
            moment, ambiguous = day_end(today + timedelta(days=11 - today.weekday())), True
        elif kind == "last_period":
            moment, ambiguous = None, True
        else:
            offset = {"today": 0, "tomorrow": 1, "day_after_tomorrow": 2, "yesterday": -1}[kind]
            moment = day_end(today + timedelta(days=offset))
        return _DateMention(m.start(), m.end(), kind, moment, has_time, ambiguous, method)

    def _role(self, text: str, spans: list[Span], x: _DateMention, local: datetime) -> tuple[str, dict]:
        sentence = sentence_at(spans, x.start) or Span(text, 0, len(text))
        before = text[sentence.start:x.start]
        after = text[x.end:sentence.end]
        following = next((s.text for s in spans if s.start >= sentence.end), "")
        is_past = x.moment is None or x.moment < local
        lead = bool(_DEADLINE_LEAD.search(before))
        about_deadline = bool(_DEADLINE_CONTEXT.search(before[-70:]) or _DEADLINE_CONTEXT.search(after[:40]))

        if x.kind in ("ago", "last_period", "yesterday"):
            is_past = True
        if is_past or _PAST_DEADLINE.search(sentence.text):
            unmet = _UNMET.search(sentence.text) or _UNMET.search(following)
            if (is_past and x.moment and x.kind != "ago" and unmet and not _MET.search(sentence.text)
                    and (lead or about_deadline or _PAST_DEADLINE.search(before))):
                return "DEADLINE", {"role": "REQUESTED_DEADLINE", "overdue_when_received": True}
            return "DATE", {"role": "HISTORICAL_DATE"}
        if _COMMITMENT.search(before):
            return "DATE", {"role": "COMMITMENT_DATE"}
        if lead or (x.kind == "within" and re.match(r"with", text[x.start:x.end], re.I)
                    and not re.search(r"\b(?:usually|typically|generally|normally|was|were|got)\b", before, re.I)):
            return "DEADLINE", {"role": "REQUESTED_DEADLINE", "overdue_when_received": False}
        if _MEETING.search(before[-80:]) or _MEETING.search(after[:50]):
            return "DATE", {"role": "MEETING_DATE"}
        if about_deadline:
            return "DEADLINE", {"role": "REQUESTED_DEADLINE", "overdue_when_received": False}
        if x.kind in ("today", "tomorrow", "end_of_day", "end_of_week", "end_of_month") and _REQUEST.search(sentence.text):
            return "DEADLINE", {"role": "REQUESTED_DEADLINE", "overdue_when_received": False}
        return "DATE", {"role": "MENTIONED_DATE"}

    # ------------------------------------------------------------------ names
    _SIGNATURE = re.compile(
        r"(?:regards|thanks|thank you|sincerely|cheers|best|warmly|respectfully)[ \t]*,?[ \t]*\n+[ \t]*"
        r"(?P<name>[A-Z][a-z]+(?:[ \t]+[A-Z][a-z]*\.?){0,2})[ \t]*(?=\n|$|,)", re.I)
    _SALUTATION = re.compile(r"^(?:dear|hi|hello|hey)[ \t]+(?:(?:Mr|Ms|Mrs|Dr)\.?[ \t]+)?(?P<name>[A-Z][a-z]+(?:[ \t]+[A-Z][a-z]+)?)[ \t]*[,!:\n]", re.M | re.I)
    # A name alone on a line near the end: "...thanks\n\nPriya Sharma\nSuvarna Textiles"
    _CLOSING_LINE = re.compile(r"\n[ \t]*(?P<name>[A-Z][a-z]+(?:[ \t]+[A-Z][a-z]+){1,2})[ \t]*(?=\n[^\n]{0,60}\s*$|\s*$)")
    # The English model often labels Indian cities as people or companies.
    _CITIES = re.compile(
        r"\b(?:New Delhi|Delhi|Mumbai|Bengaluru|Bangalore|Chennai|Kolkata|Hyderabad|Pune|Ahmedabad|Jaipur|Lucknow|Kanpur|Nagpur|Indore|Bhopal|Patna|"
        r"Kochi|Coimbatore|Mysuru|Visakhapatnam|Vadodara|Surat|Noida|Gurugram|Gurgaon|Chandigarh|Thiruvananthapuram|Madurai|Bhubaneswar|Guwahati|Nashik|Goa)\b")
    _NOT_NAMES = {
        "guys", "asap", "pan", "gst", "pongal", "diwali", "holi", "wi-fi",
        "team", "support", "sir", "madam", "all", "everyone", "customer", "finance", "hr", "it", "sales", "billing", "there",
        "regards", "thanks", "hello", "hi", "dear", "urgent", "invoice", "kindly", "please", "refund", "accounts", "admin",
        "service", "services", "help", "helpdesk", "department", "manager", "folks", "colleagues", "procurement", "vendor",
        "best", "sincerely", "re", "fwd", "subject", "order", "ticket", "password", "server", "payroll", "operations",
        "portal", "wifi", "vpn", "attached", "greetings", "partner", "partners", "user", "users", "employee", "employees",
    }

    def _names(self, text, spans, taken, add) -> None:
        def is_name(value: str) -> bool:
            words = value.split()
            return (0 < len(words) <= 4 and all(w[0].isupper() and re.fullmatch(r"[^\W\d_][\w.'’-]*", w) and not (w.isupper() and len(w) > 3)
                                                for w in words)
                    and not any(w.lower().strip(".") in self._NOT_NAMES for w in words))

        for pattern, method in ((self._SIGNATURE, "signature_rule"), (self._SALUTATION, "salutation_rule")):
            for m in pattern.finditer(text):
                name = m.group("name")
                if is_name(name) and not self._overlaps(*m.span("name"), taken):
                    add("PERSON", *m.span("name"), name, method)
        for m in self._CITIES.finditer(text):
            if not self._overlaps(*m.span(), taken):
                add("LOCATION", *m.span(), m.group(), "city_list")
        # Only the first closing line: the one after it is usually a company.
        if m := self._CLOSING_LINE.search(text):
            if is_name(m.group("name")) and not self._overlaps(*m.span("name"), taken):
                add("PERSON", *m.span("name"), m.group("name"), "closing_line_rule")
        if self.nlp is None:
            return
        labels = {"PERSON": "PERSON", "ORG": "ORGANIZATION", "GPE": "LOCATION", "LOC": "LOCATION", "DATE": "DATE"}
        for ent in self.nlp(text).ents:
            kind = labels.get(ent.label_)
            if kind is None or self._overlaps(ent.start_char, ent.end_char, taken) or "\n" in ent.text:
                continue
            if kind == "DATE":
                # Expressions the rules did not cover are reported unresolved, never guessed.
                add("DATE", ent.start_char, ent.end_char, None, "spacy", role="MENTIONED_DATE", expression="unresolved")
            elif kind == "PERSON" and " " not in ent.text and (first := sentence_at(spans, ent.start_char)) and first.start == ent.start_char:
                continue  # a single capitalised word that starts a sentence is weak evidence
            elif is_name(ent.text) or (kind == "ORGANIZATION" and len(ent.text) > 3 and ent.text[0].isupper()
                                       and not any(w.lower() in self._NOT_NAMES for w in ent.text.split())):
                add(kind, ent.start_char, ent.end_char, re.sub(r"\s+", " ", ent.text), "spacy")


def deadlines(entities: list[Entity]) -> list[Entity]:
    return [e for e in entities if e.entity_type == "DEADLINE" and e.normalized_value]


def reference_ids(entities: list[Entity]) -> list[str]:
    return sorted({e.normalized_value for e in entities if e.entity_type in REFERENCE_TYPES and e.normalized_value})
