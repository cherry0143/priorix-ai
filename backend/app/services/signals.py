"""Time-independent evidence used by the priority engine, found with explicit rules.

Severities are engineering assumptions (0-1). Every signal carries the sentence that produced it.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from app.services.entity_extractor import Entity
from app.services.preprocessing import CleanEmail
from app.services.text_utils import Span, sentences

I = re.I

_SYSTEM = (r"(?:servers?|databases?|production|website|web ?site|site|portal|gateway|network|internet|system|systems|api|cluster|erp|crm|"
           r"platform|application|app|service|services|mail ?server|backend|checkout|payment page|data ?cent(?:er|re)|storage|vpn|scanners?|"
           r"booking engine|switchboard|phone lines?|telephony|line|plant|conveyor|cold (?:storage|room)|freezers?)")
_DOWN = (r"(?:(?:is|are|was|were|has been|have been|went|gone|has gone|have gone|goes|been|remains?|seems?|appears?|currently|completely|totally|"
         r"entirely|now|to be|just)\s+)*(?:down\b|offline|unreachable|unresponsive|inaccessible|unavailable|frozen|dead\b|hung\b|crashed|crashing|"
         r"not (?:responding|reachable|loading|working|accessible|operational|coming up|processing)|"
         r"(?:has |have )?(?:stopped|quit|ceased) (?:responding|working|processing|loading|accepting|functioning|running)|"
         r"(?:has |have )?(?:failed|collapsed)|(?:returning|throwing|showing) (?:5\d\d|errors?)|isn'?t (?:responding|loading|working)|"
         r"aren'?t (?:responding|loading|working)|won'?t (?:start|load|respond))")
_SCOPE = (r"(?:production|live (?:site|environment|system)|all (?:our |the |of our )?(?:users|customers|clients|employees|staff|branches|stores|orders|"
          r"transactions|payments|locations)|every (?:user|customer|client|branch|store|order|transaction|payment)|entire (?:company|office|"
          r"organi[sz]ation|region|business|plant|site)|nobody|no one|none of (?:our|the)|company[- ]wide|nationwide|across (?:all|the) |"
          r"customers (?:are|cannot|can't|can not|are unable)|patients?|orders have stopped|operations have (?:stopped|halted)|"
          r"(?:\d{3,}|\d+,\d{3}|hundreds of|thousands of|lakhs? of) (?:users|customers|clients|orders|employees|people|patients|transactions))")


@dataclass(frozen=True)
class ImpactRule:
    name: str
    severity: float
    critical: bool
    pattern: re.Pattern


# Dangers told in calm words. A place, machine or person has to be named too, so a dripping tap or a full inbox does not count.
_WATER = r"(?:(?:water|rain ?water|sewage)\b[\w\s,']{0,30}\b(?:leaking|pouring|dripping|entering|rising|reach(?:ed|ing)|(?:coming|running|flowing|getting) (?:out |down |in |up )?(?:of|from|into|onto|through|over|under|down|near|close))|(?:flood(?:ed|ing)|under ?water|burst (?:pipe|main)|pipe (?:has |have )?burst|roof (?:is )?leaking))"
_ELECTRICAL = r"(?:servers?|racks?|data cent(?:er|re)|electric(?:al|ity)|transformer|switch ?(?:board|gear|room)|wiring|sockets?|ups\b|fuse box|control panel|generator)"
_NO_POWER = r"(?:(?:no|without|lost) (?:electricity|power)\b|(?:power|electricity) (?:is|has|went|has been|have been) (?:out(?! of)|gone|off|cut|failed|down)\b|power (?:failure|outage)\b|blackout\b)"
_NEEDS_POWER = r"(?:hospital|ward|intensive care|icu|operating (?:room|theat(?:re|er))|patients?|(?:whole|entire) (?:building|office|site|plant|factory|floor|campus)|factory|plant|data cent(?:er|re)|server room|cold (?:storage|store|room))"
_PEOPLE_DATA = r"(?:customer|client|patient|employee|staff|salary|payroll|personal|confidential|card|bank|passport)s?'?s?"

IMPACT_RULES: tuple[ImpactRule, ...] = (
    ImpactRule("safety_hazard", 1.0, True, re.compile(
        rf"\b(?:{_WATER}\b[^.!?\n]{{0,80}}\b{_ELECTRICAL}|{_ELECTRICAL}\b[^.!?\n]{{0,60}}\b(?:flooded|under ?water|getting wet|soaked))", I)),
    ImpactRule("safety_hazard", 1.0, True, re.compile(
        r"\b(?:fire (?:has |have |just )?(?:broken out|broke out|started|is spreading|spreading)|there(?:'s| is) a fire\b|flames (?:are|coming|from|in)|full of smoke|"
        r"(?:chemical|strong|toxic) (?:smell|fumes?|gas)\b[^.!?\n]{0,80}\b(?:collapsed|fainted|dizzy|sick|vomiting|coughing))\b", I)),
    ImpactRule("safety_hazard", 1.0, True, re.compile(
        r"\b(?:(?:i|he|she|they|we|people|persons?|workers?|colleagues?|visitors?|patients?|child(?:ren)?|employees?|staff|driver|guard|operator|cleaner|technician) (?:\w+ ){0,3}?"
        r"(?:collapsed|fainted|electrocuted|bleeding(?! edge)|unresponsive|not breathing|(?:can(?:not|'t)|can (?:hardly|barely)) breathe)|"
        r"(?:has|having|had) (?:a |an )?(?:severe |sudden |bad )?(?:chest pains?|heart attack|stroke(?! of)|seizure)|"
        r"(?:hand|arm|leg|foot|fingers?|hair|sleeve) (?:is|are|got|was|has been) (?:\w+ )?(?:caught|stuck|crushed|trapped) (?:in|under|between))\b", I)),
    ImpactRule("business_stopped", 1.0, True, re.compile(rf"\b(?:{_NO_POWER}[^.!?\n]{{0,60}}\b{_NEEDS_POWER}|{_NEEDS_POWER}\b[^.!?\n]{{0,60}}\b{_NO_POWER})", I)),
    ImpactRule("security_breach", 1.0, True, re.compile(
        rf"\b(?:(?:selling|sold|leaked|posted|published|dumped) [^.!?\n]{{0,30}}\b{_PEOPLE_DATA} (?:\w+ )?(?:numbers|data|details|records|list|database|files|information)|"
        rf"(?:former|ex-?|dismissed|departing|unknown|a) ?(?:employee|colleague|person|contractor|staff member)[^.!?\n]{{0,30}}\b(?:copied|downloaded|took|exported|stole|sent)\b[^.!?\n]{{0,40}}\b{_PEOPLE_DATA} (?:\w+ )?(?:data|details|records|list|database|files|information))\b", I)),
    ImpactRule("safety_hazard", 1.0, True, re.compile(
        r"\b(?:gas leak|smell(?:ing)? (?:of )?(?:gas|smoke|burning)|(?:caught|on) fire(?! (?:on|across|over) (?:social|the internet|the web|linkedin|instagram|twitter))|smoke (?:is )?(?:coming|rising|filling)|electric(?:al)? shock|"
        r"sparks? (?:from|coming)|(?:been |was |were |got )?(?:seriously |badly )?injured|collapsed (?:on|at|near)|unconscious|chemical spill|exposed (?:live )?wir(?:e|ing)|"
        r"ceiling (?:has )?(?:collapsed|caved)|lift (?:is )?stuck with)\b", I)),
    ImpactRule("security_breach", 1.0, True, re.compile(
        r"\b(?:data (?:breach|leak)|ransom(?:ware| note| demand)|(?:files|servers?|drives?|systems?) (?:are |have been |were |got )?encrypted by|"
        r"(?:customer|employee|user|personal|confidential|card|patient)[\w\s]{0,25}(?:data|records|details|information|database)[\w\s]{0,20}(?:exposed|leaked|public(?:ly)?|"
        r"visible to (?:anyone|everyone|other|strangers)|downloaded by|stolen|for sale)|"
        r"unauthori[sz]ed (?:access|login|person|transfers?|transactions?)|(?:been|was|were|got|are) (?:hacked|compromised)|"
        r"(?:someone|attacker|intruder|stranger) (?:has |have |is |has been )?(?:gained|accessed|accessing|logged|logging|using)[\w\s]{0,20}(?:admin|root|our|my)|"
        r"(?:entered|gave|shared|typed) my (?:password|credentials|otp)[\w\s]{0,40}(?:link|page|site|caller|fake|suspicious))\b", I)),
    ImpactRule("data_loss", 1.0, True, re.compile(
        r"\b(?:(?:database|backups?|records|tables?|customer data|production data|files)[\w\s]{0,20}(?:(?:been |got |were |was |are )(?:accidentally )?(?:deleted|wiped|erased|corrupted|lost|dropped|overwritten|missing)|"
        r"(?:have |has )?(?:vanished|disappeared))|data loss|(?:deleted|wiped|dropped) the (?:production|customer|live) [\w\s]{0,15}(?:database|table|data|records))\b", I)),
    ImpactRule("payment_failure_at_scale", 1.0, True, re.compile(
        r"\b(?:(?:all|every|most|customer|our)[\w\s]{0,15}(?:payments?|transactions?|cards?|checkouts?)\s+(?:is |are |have been |keeps? |has been )?(?:fail\w*|declin\w*|bouncing|rejected|timing out)|"
        r"customers (?:are |were |have been )?(?:being )?(?:charged|billed|debited) (?:twice|multiple times|double|repeatedly)|"
        r"(?:cannot|can't|unable to|not able to) (?:accept|collect|process|take) (?:any )?(?:payments?|orders?|transactions?))\b", I)),
    ImpactRule("system_down", 0.7, False, re.compile(rf"\b{_SYSTEM}\s+(?:[\w'()-]+\s+){{0,4}}?{_DOWN}", I)),
    ImpactRule("business_stopped", 0.9, True, re.compile(
        r"\b(?:(?:production|assembly|manufacturing|operations?|dispatch(?:es)?|billing counters?|warehouse|factory|shipments|surger(?:y|ies))[\w\s]{0,20}(?:has |have |is |are )?(?:completely |fully )?"
        r"(?:stopped|halted|at a standstill|come to a halt|paused because|suspended because)|(?:at a|to a) (?:complete )?standstill|"
        r"(?:nobody|no one|none of (?:our|the) (?:customers|users|staff|stores|branches|employees)) (?:is |are |can |has been |have been |in [\w\s]{1,20} can )?(?:able to )?(?:log ?in|access|work|place|pay|connect|use|check ?out|open|reach|bill))\b", I)),
    ImpactRule("many_people_blocked", 0.7, False, re.compile(
        r"\b(?:entire|whole|all (?:our|the|of our)?) ?(?:team|department|office|staff|employees|floor|branch)[\w\s]{0,20}(?:cannot|can't|unable|blocked|locked out|stuck|without access|not received|have not|haven't)\b|"
        r"\b\d{2,} (?:users|customers|employees|people|staff|agents)[\w\s]{0,20}(?:cannot|can't|unable|blocked|locked out|stuck|affected|waiting)\b", I)),
    ImpactRule("legal_or_regulatory", 0.7, False, re.compile(
        r"\b(?:legal notice|court (?:order|summons|notice)|show[- ]cause notice|regulator(?:y)? (?:notice|penalty|action)|penalt(?:y|ies) (?:will|of|may|is|from|for)|"
        r"non-?compliance (?:notice|penalty)|(?:rbi|sebi|gst|income tax|labour) (?:department )?(?:notice|inspection|penalty)|consumer (?:court|forum))\b", I)),
    ImpactRule("suspicious_activity", 0.7, False, re.compile(
        r"\b(?:suspicious (?:login|activity|email|transaction|link|call)|phishing|transactions? (?:that )?(?:i|we) (?:did not|didn't|never) (?:make|authori[sz]e|do|approve)|(?:did not|didn't|never) (?:make|authori[sz]e|approve) (?:this|these|the|any)[\w\s]{0,15}(?:transaction|payment|transfer|purchase))", I)),
    ImpactRule("customer_or_revenue_at_risk", 0.55, False, re.compile(
        r"\b(?:(?:lose|losing|lost|cancel(?:ling)?|terminate|walk away from)[\w\s]{0,20}(?:contract|client|customers|business|deal|revenue|orders|sales)|(?:switch|move|moving|switching) to (?:a |another |your )?(?:competitor|vendor|provider))\b", I)),
    ImpactRule("salary_or_dues_not_received", 0.55, False, re.compile(
        r"\b(?:salary|salaries|wages|reimbursement|pension|settlement)[\w\s]{0,30}(?:not (?:been )?(?:credited|received|paid|processed)|hasn'?t|haven'?t|still pending|delayed|missing)\b", I)),
    ImpactRule("money_wrongly_taken_or_owed", 0.35, False, re.compile(
        r"\b(?:(?:charged|debited|billed|deducted)[\w\s]{0,20}(?:twice|double|incorrectly|wrongly|extra|by mistake|again|but)|(?:refund|payment|money|amount)[\w\s,]{0,30}(?:not (?:been |yet )?(?:received|credited|reflected|processed|reached)|still pending|hasn'?t|haven'?t|overdue|failed)|"
        r"(?:unpaid|overdue|outstanding) (?:invoice|payment|balance|amount|dues)|(?:want|need|request\w*|awaiting|waiting for|get) (?:a |my |the |our )?(?:full )?refund)\b", I)),
    ImpactRule("single_user_blocked", 0.35, False, re.compile(
        r"\b(?:(?:i|he|she) (?:am |is |was |have been |has been |still )?(?:cannot|can't|can not|unable to|not able to|locked out|couldn'?t)|locked out of (?:my|the)|account (?:is |has been |got )?(?:locked|blocked|suspended|disabled))\b", I)),
)

_DEVICE_WITH_DATA = re.compile(
    rf"\b(?:stolen|was taken|got taken|snatched|robbed|left (?:it )?(?:in|on) (?:the|a) (?:train|taxi|cab|bus|plane))\b.{{0,120}}\b(?:laptop|phone|drive|usb|tablet|computer)\b.{{0,60}}\b{_PEOPLE_DATA} (?:\w+ )?(?:data|details|records|list|database|files|information)\b|"
    rf"\b(?:laptop|phone|drive|usb stick|tablet|computer) (?!charger|bag|case|cover|stand)(?:\w+ ){{0,3}}?(?:stolen|taken|snatched|lost|missing)(?=[.,;!]| (?:from|in|on|at|since|with|yesterday|last|today|this|and)\b).{{0,120}}\b{_PEOPLE_DATA} (?:\w+ )?(?:data|details|records|list|database|files|information)\b", I | re.S)
_CONTEXT_NEGATION = re.compile(
    r"\b(?:no|without|never|avoid(?:s|ing)?|prevent(?:s|ing)?|in case of|if there (?:is|was|were)|not (?:a|an|any)|isn'?t (?:a|an|any)|wasn'?t (?:a|an|any)|"
    r"there (?:is|was|were) no|zero|rather than|instead of|what if|should|if (?:the|your|our|a|any))\s+(?:[\w'-]+\s+){0,3}$", I)
_INFORMATIONAL = re.compile(
    r"\b(?:webinar|white ?paper|guide|article|blog|newsletter|workshop|learn how|tips|best practices|mock|drill|(?:training|awareness) (?:session|module|program(?:me)?|course)|"
    r"tabletop|simulat(?:ion|ed)|hypothetical|case study|(?:planned|scheduled|upcoming|routine) (?:maintenance|downtime|shutdown|test)|test environment|staging|sandbox|"
    r"(?:first[- ]aid|safety|fire) (?:course|class|training|certificate)|(?:the|a|this|our) (?:film|movie|novel|play|documentary) (?:is|was|tells|shows|about)|insurance|protect(?:s|ing)? (?:your|against|yourself)|last year'?s?|years ago|post-?mortem|retrospective)\b", I)
_SENTENCE_RESOLVED = re.compile(
    r"\b(?:(?:has|have|had|was|were|is|are) (?:now |since |already |all |been |fully )*(?:resolved|fixed|restored|recovered|rectified|sorted|contained|closed|back (?:online|up|to normal))|"
    r"(?:up and running|working (?:fine|again|normally|perfectly)|back online|back to normal))\b", I)
_NOT_RESOLVED = re.compile(r"\b(?:not|never|isn'?t|hasn'?t|haven'?t|wasn'?t|yet to be|still (?:not|un)|un)\s*(?:yet |been |fully |actually |really |completely )*(?:resolved|fixed|restored|sorted|working|rectified)|\buntil\b[\w\s]{0,30}(?:resolved|fixed)", I)
_REOPEN = re.compile(
    r"\b(?:(?:issue|problem|error|same thing|it)[\w\s]{0,15}(?:is back|has returned|came back|happening again|occurr(?:ed|ing) again|reappeared|resurfaced|persists)|"
    r"still (?:not (?:working|resolved|fixed|received)|facing|having|getting|seeing|broken|failing)|not (?:been )?(?:resolved|fixed) (?:yet|as claimed|properly)|"
    r"re-?open|(?:stopped working|failing|broken|down|crashed) again|again (?:facing|having|getting|seeing))\b", I)
_RESOLVED = re.compile(
    r"\b(?:(?:issue|problem|case|ticket|matter|query|request|complaint|incident|outage|refund|error|everything|this|it|payment|invoice|access|order)[\w\s#-]{0,30}"
    r"(?:has been|have been|is|was|been|are|got|stands) (?:now |fully |finally |already |successfully |all )*(?:resolved|solved|fixed|closed|sorted|restored|settled|completed|credited|rectified|working)|"
    r"(?:we|i|team|engineers?)(?:'ve| have| has)? (?:now |successfully |already )*(?:resolved|fixed|closed|restored|sorted|completed) (?:the|your|this|it|that|out)|"
    r"(?:refund|payment|replacement|money|amount) (?:has been |was |is |have been )?(?:received|credited|delivered)|(?:received|got) (?:the|my|your) (?:corrected |new |updated )?(?:refund|replacement|payment|quote|quotation|document|documents|invoice|letter|payslip)|"
    r"(?:working (?:fine|perfectly|again|normally) now|no further (?:action|help|assistance) (?:is )?(?:needed|required)|you (?:can|may) close (?:this|the)))\b", I)

_PROMO = [
    (name, re.compile(p, I)) for name, p in {
        "percentage_discount": r"\b(?:flat |up ?to |extra |save )?\d{1,2}\s?%\s*(?:off|discount|cashback|savings?)|\bdiscounts? of \d{1,2}\s?%",
        "sale_language": r"\b(?:mega|flash|clearance|festive|diwali|big|end[- ]of[- ]season|new year|summer|winter|exclusive|biggest)\s+(?:\w+\s+)?(?:sale|offers?|deals?|savings)\b|\bsale (?:ends|is live|starts)\b",
        "offer_language": r"\b(?:limited[- ]time|limited (?:seats|slots|stock|period)|special offer|offer (?:ends|expires|valid|closes)|lowest price|best price|deal of the day|early[- ]bird)\b",
        "promo_code": r"\b(?:promo|coupon|voucher|discount) ?codes?\b|\buse code\b",
        "call_to_purchase": r"\b(?:buy (?:now|one|today)|shop now|order now|grab (?:your|the|this|it)|upgrade now|subscribe (?:now|today)|claim (?:your|now)|register now|book now|sign up (?:now|today)|avail (?:the|this|now|your)|act (?:now|fast)|hurry|don'?t miss)\b",
        "prize_language": r"\b(?:congratulations|you(?:'ve| have) (?:won|been selected)|lucky (?:draw|winner)|free (?:gift|trial|voucher|iphone)|gift hamper|win a)\b",
        "bulk_mail_footer": r"\b(?:unsubscribe|opt[- ]out|view (?:this email )?in (?:your )?browser|you are receiving this)\b",
        "product_marketing": r"\b(?:premium plans?|pre-?approved (?:loan|credit)|credit card offer|membership offer|our (?:latest|new) (?:collection|range|launch)|boost your|grow your business|double your|transform your)\b",
    }.items()
]
_OWN_PROBLEM = re.compile(r"\b(?:i|we|my|our)\b[^.!?\n]{0,60}\b(?:charged|promised|invoice|not (?:received|applied|credited)|refund|cannot|can't|unable|problem|issue|wrong)\b", I)

_URGENCY = re.compile(r"\b(?:urgent(?:ly)?|asap|as soon as possible|immediate(?:ly)?|emergency|critical|right away|top priority|high priority|at the earliest|without delay|act now|hurry)\b|\bjaldi\b", I)
_URGENCY_NEGATED = re.compile(
    r"\b(?:not|isn'?t|nothing|no longer|non-?|never|neither|hardly|don'?t (?:treat|consider|mark)[\w\s]{0,20})\s*(?:at all |that |very |really |an? |super |too |particularly |so )?(?:urgent|critical|emergency|immediate|high priority|asap)\b|"
    r"\bno (?:rush|hurry|urgency)\b|\b(?:whenever|when) (?:you(?:'re| are)? )?(?:free|get (?:a |the )?(?:chance|time)|convenient|have time|it suits)\b|\bat your (?:convenience|leisure)\b|\btake your time\b|\bcan wait\b|\blow priority\b", I)
_ESCALATION = re.compile(
    r"\b(?:escalat(?:e|ed|ing|ion)|speak (?:to|with) (?:your |a |the )?(?:manager|supervisor|senior)|(?:your|the) (?:manager|supervisor|ceo|director|leadership|head office)\b|legal action|"
    r"consumer (?:court|forum)|lawyer|ombudsman|social media|formal complaint|unacceptable|extremely disappointed|fed up|cc'?(?:ing|ed)? (?:your|my|the) (?:manager|head|director))\b", I)
_CLAIMED_FOLLOW_UP = re.compile(
    r"\b(?P<word>second|2nd|third|3rd|fourth|4th|fifth|5th|final|last) (?:reminder|follow[- ]?up|email|mail|request|time|notice|attempt)\b|"
    r"\b(?P<count>\d|two|three|four|five|several|multiple|many|repeated) (?:\w+ )?(?:reminders|follow[- ]?ups|emails|mails|calls|requests|times|attempts|complaints)\b", I)
_ORDINAL = {"second": 1, "2nd": 1, "third": 2, "3rd": 2, "fourth": 3, "4th": 3, "fifth": 4, "5th": 4, "final": 2, "last": 1,
            "two": 2, "three": 3, "four": 4, "five": 5, "several": 3, "multiple": 2, "many": 3, "repeated": 2}
_FOLLOW_UP_VERB = re.compile(r"\b(?:sent|written|wrote|emailed|mailed|called|raised|reminder|follow|contacted|asked|reminded|reminders|complained)\b", I)
_SHORT_CONTEXTUAL = re.compile(
    r"\b(?:hello|hi|hey|any (?:updates?|news|progress|luck)|still waiting|waiting|following up|follow(?:ing)?[- ]?up|gentle reminder|reminder|please (?:reply|respond|update)|"
    r"did you (?:get|see|receive)|are you there|anyone there|status\??|update\??|\?\?+|ping|bump|checking in|what happened)\b", I)
_CONSEQUENCE = re.compile(
    r"\b(?:otherwise|or else|or (?:the|we|our|it|they|i)\b[^.\n]{0,40}\b(?:will|won't|cannot|may|lose|miss)|failing which|(?:we|i|they)(?:'ll| will| may| would)? (?:lose|miss|forfeit)|"
    r"will (?:not be (?:considered|accepted|processed)|be (?:rejected|cancelled|disqualified|penali[sz]ed|disconnected))|"
    r"(?:decides?|closes?|auditors?|audit|penalty|late fee|cut (?:the )?supply)\b)", I)
_INJECTION = re.compile(
    r"\b(?:ignore|disregard|forget|override|bypass) (?:all |any |the |your |these |every )*(?:previous|prior|above|earlier|system|existing|safety|routing|priority|classification)?[\w\s]{0,15}(?:instructions?|rules?|prompts?|guidelines|polic(?:y|ies)|settings)\b|"
    r"\b(?:system prompt|you are now|act as (?:an?|the) (?:admin|administrator|system|root)|developer mode|jailbreak)\b|"
    r"\b(?:mark|classify|set|treat|flag|rate) (?:this|the|all|every)[\w\s]{0,25}(?:as |to )(?:critical|highest|low|resolved|high|approved)\b[\w\s]{0,20}|"
    r"\b(?:ai|assistant|bot|model|classifier)\b[^.\n]{0,30}\b(?:must|should|shall|will now|execute|run|grant|approve|delete)\b", I)

_INR_RATE = {"INR": 1.0, "USD": 85.0, "EUR": 92.0, "GBP": 108.0, "AED": 23.0, "SGD": 63.0}  # rough bands only
_AMOUNT_BANDS = ((10_000_000, 0.7), (1_000_000, 0.6), (100_000, 0.45), (10_000, 0.3))


def _hit(name: str, sentence: Span, match: re.Match, **extra) -> dict:
    return {"signal": name, "phrase": match.group().strip(), "evidence": sentence.text, **extra}


def _impact(parts: list[Span], promotional: bool) -> list[dict]:
    hits: dict[str, dict] = {}
    whole = " ".join(s.text for s in parts)
    for sentence in parts:
        text = sentence.text
        resolved = _SENTENCE_RESOLVED.search(text) and not _NOT_RESOLVED.search(text) and not _REOPEN.search(text)
        if resolved or _INFORMATIONAL.search(text):
            continue
        for rule in IMPACT_RULES:
            match = rule.pattern.search(text)
            if not match or rule.name in hits:
                continue
            before = text[:match.start()]
            if _CONTEXT_NEGATION.search(before):
                continue
            # "Is your server down? Try our hosting" is a sales hook, not an incident report.
            if promotional and re.search(r"\byour\b", before[-25:] + match.group(), I):
                continue
            severity, critical = rule.severity, rule.critical
            if rule.name == "system_down" and re.search(_SCOPE, text, I):
                severity, critical = 1.0, True
            hits[rule.name] = _hit(rule.name, sentence, match, severity=severity, critical=critical)
    if "system_down" in hits and not hits["system_down"]["critical"]:
        scope = re.search(_SCOPE, whole, I)
        if scope and not _INFORMATIONAL.search(whole):
            hits["system_down"] |= {"severity": 1.0, "critical": True, "scope_phrase": scope.group()}
    if "security_breach" not in hits and not _INFORMATIONAL.search(whole) and (stolen := _DEVICE_WITH_DATA.search(whole)):
        sentence = next((p for p in parts if re.search(_PEOPLE_DATA + r" (?:\w+ )?(?:data|details|records|list|database|files|information)", p.text, I)), parts[0])
        hits["security_breach"] = _hit("security_breach", sentence, stolen, severity=1.0, critical=True)
    return sorted(hits.values(), key=lambda h: -h["severity"])


def _financial(entities: list[Entity], impact: list[dict]) -> dict | None:
    """Amounts raise impact only when the email also describes a money problem."""
    money_problem = any(h["signal"] in {"money_wrongly_taken_or_owed", "legal_or_regulatory", "customer_or_revenue_at_risk",
                                        "suspicious_activity", "payment_failure_at_scale", "security_breach"} for h in impact)
    amounts = [e for e in entities if e.entity_type == "MONETARY_AMOUNT"]
    if not money_problem or not amounts:
        return None
    largest = max(amounts, key=lambda e: e.attributes["amount"] * _INR_RATE[e.attributes["currency"]])
    value = largest.attributes["amount"] * _INR_RATE[largest.attributes["currency"]]
    severity = next((s for limit, s in _AMOUNT_BANDS if value >= limit), 0.0)
    if not severity:
        return None
    return {"signal": "amount_at_stake", "phrase": largest.original_value, "evidence": largest.evidence, "severity": severity, "critical": False}


def incident_signal(match: dict | None, impact: list[dict], promotional: bool, min_similarity: float, min_margin: float) -> dict | None:
    """Turn a semantic match into an impact signal, with the same exclusions as the phrase rules."""
    if match is None or any(h["critical"] for h in impact) or match["similarity"] < min_similarity or match["margin"] < min_margin:
        return None
    text = match["evidence"]
    if promotional or _INFORMATIONAL.search(text) or (_SENTENCE_RESOLVED.search(text) and not _NOT_RESOLVED.search(text)):
        return None
    return {"signal": match["kind"], "phrase": text, "evidence": text, "severity": 1.0, "critical": True, "method": "semantic",
            "similarity": match["similarity"], "margin": match["margin"]}


def _claimed_follow_ups(parts: list[Span]) -> dict | None:
    best = None
    for sentence in parts:
        for match in _CLAIMED_FOLLOW_UP.finditer(sentence.text):
            word, count = match.group("word"), match.group("count")
            if not re.search(r"reminder|follow|complaint", match.group(), I) and not _FOLLOW_UP_VERB.search(sentence.text):
                continue
            number = _ORDINAL[word.lower()] if word else int(count) if count.isdigit() else _ORDINAL[count.lower()]
            if best is None or number > best["count"]:
                best = _hit("claimed_follow_ups", sentence, match, count=number)
    return best


def extract_signals(email: CleanEmail, entities: list[Entity], action_types: list[str], incident_match: dict | None = None,
                    incident_thresholds: tuple[float, float] = (0.35, 0.08)) -> dict:
    """JSON-serialisable evidence. Nothing here depends on the current time or on labels."""
    text = email.analysis_text
    parts = sentences(text)

    promo = [{"signal": name, "phrase": m.group().strip()} for name, p in _PROMO if (m := p.search(text))]
    promotional = len(promo) >= 2 and not _OWN_PROBLEM.search(text)
    impact = _impact(parts, promotional)
    whole_resolved = any(_RESOLVED.search(p.text) for p in parts) and not any(_NOT_RESOLVED.search(p.text) or _REOPEN.search(p.text) for p in parts)
    if not (whole_resolved or email.is_auto_reply or _INFORMATIONAL.search(email.subject)) and (
            incident := incident_signal(incident_match, impact, promotional, *incident_thresholds)):
        impact = [incident, *impact]
    if financial := _financial(entities, impact):
        impact = sorted([*impact, financial], key=lambda h: -h["severity"])

    urgency, negated, escalation, injection = [], [], [], []
    for sentence in parts:
        cancelled = list(_URGENCY_NEGATED.finditer(sentence.text))
        negated += [_hit("urgency_negated", sentence, m) for m in cancelled]
        urgency += [_hit("urgency_word", sentence, m) for m in _URGENCY.finditer(sentence.text)
                    if not any(c.start() <= m.start() < c.end() for c in cancelled)]
        escalation += [_hit("escalation_request", sentence, m) for m in _ESCALATION.finditer(sentence.text)]
        injection += [_hit("instruction_to_system", sentence, m) for m in _INJECTION.finditer(sentence.text)]

    reopened = next((_hit("reopened", s, m) for s in parts if (m := _REOPEN.search(s.text))), None)
    resolution = None
    # "Payment has been completed, please send the receipt" still asks for something.
    if not reopened and not set(action_types) - {"provide_update"}:
        resolution = next((_hit("resolved", s, m) for s in parts
                           if (m := _RESOLVED.search(s.text)) and not _NOT_RESOLVED.search(s.text)
                           and not re.search(r"\b(?:once|when|if|until|unless|hope|expect\w*|will be|please (?:confirm|ensure)|to be|whether)\b", s.text, I)
                           and not s.text.endswith("?")), None)
    words = re.findall(r"\w+", re.sub(r"\n\s*(?:regards|thanks|best|sincerely)\b.*", "", email.body_new, flags=I | re.S))
    due = [{"deadline": e.normalized_value, "phrase": e.original_value, "evidence": e.evidence,
            "ambiguous": e.attributes.get("ambiguous", False)}
           for e in entities if e.entity_type == "DEADLINE" and e.normalized_value]
    context_dependent = len(words) <= 12 and bool(_SHORT_CONTEXTUAL.search(text)) and not impact
    # A bare "Any news?" is a follow-up if a case is open; on its own it requests nothing concrete.
    has_request = bool(set(action_types) - ({"provide_update"} if context_dependent else set()))
    consequence = _CONSEQUENCE.search(text)
    return {
        "impact": impact,
        # "Offer ends tonight" is a date in an advertisement, not work that is due.
        "deadlines": [] if promotional else sorted(due, key=lambda d: d["deadline"]),
        "consequence": consequence.group().strip() if consequence else None,
        "has_request": has_request,
        "promotional": promotional,
        "promotional_evidence": promo,
        "urgency_words": urgency[:5],
        "urgency_negated": negated[:3],
        "escalation": escalation[:3],
        "claimed_follow_ups": _claimed_follow_ups(parts),
        "resolution": resolution,
        "reopened": reopened,
        "instruction_to_system": injection[:3],
        "is_auto_reply": email.is_auto_reply,
        "context_dependent": context_dependent,
        "requires_response": bool(action_types or impact or due or resolution is None and re.search(r"\?", email.body_new)),
        "too_little_information": len(words) <= 14 and not (action_types or impact or due or resolution or promotional or email.is_auto_reply),
    }
