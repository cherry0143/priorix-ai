"""Hybrid priority score: bounded factors + explicit, named rules. Pure and time-injectable."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from app.config import PriorityWeights

LEVELS = ("LOW", "MEDIUM", "HIGH", "CRITICAL")
LEVEL_FLOOR = {"LOW": 0.0, "MEDIUM": 25.0, "HIGH": 50.0, "CRITICAL": 75.0}
FACTORS = tuple(PriorityWeights.model_fields)

# Source labels map to an urgency value; the ML component is their probability-weighted mean.
SOURCE_URGENCY = {"low": 0.0, "medium": 0.5, "high": 1.0}
# (hours remaining, share of the deadline weight)
DEADLINE_BANDS = ((2, 1.0), (8, 0.85), (24, 0.7), (48, 0.5), (72, 0.35), (168, 0.2))
DISTANT_DEADLINE = 0.05
INHERITED_IMPACT_FACTOR = 0.8
EXTRA_IMPACT_BONUS = 0.1
FOLLOW_UPS_FOR_FULL_WEIGHT = 3
IMMINENT_HOURS = 24
WITHIN_LEVEL_SHARE = 0.249
IMMINENT_HOURS_WITH_CONSEQUENCE = 48


def level_for(score: float) -> str:
    return next(level for level in reversed(LEVELS) if score >= LEVEL_FLOOR[level])


@dataclass
class ConversationContext:
    """State of the conversation as of one moment, built only from earlier information."""

    follow_ups: int = 0
    unresolved_hours: float = 0.0
    status: str = "OPEN"  # OPEN | RESOLVED | REOPENED
    inherited_impact: list[dict] = field(default_factory=list)
    inherited_deadlines: list[dict] = field(default_factory=list)
    evidence: list[dict] = field(default_factory=list)


@dataclass
class PriorityResult:
    score: float
    level: str
    raw_score: float
    factors: dict[str, dict]
    rules: list[dict]
    review_reasons: list[str]
    as_of: str
    fake_urgency: bool
    hidden_critical: bool

    def as_dict(self) -> dict:
        return self.__dict__.copy()


class PriorityEngine:
    def __init__(self, weights: PriorityWeights):
        self.weights = weights.model_dump()

    def evaluate(
        self,
        signals: dict,
        ml_probabilities: dict[str, float] | None,
        context: ConversationContext,
        as_of: datetime,
        sla_hours: float,
        disabled: frozenset[str] = frozenset(),
    ) -> PriorityResult:
        resolved = context.status == "RESOLVED"
        promotional = signals["promotional"]
        severe = [h for h in signals["impact"] if h["severity"] >= 0.7]
        marketing_only = promotional and not severe
        rules: list[dict] = []
        review: list[str] = []
        shares: dict[str, tuple[float, str, list[dict]]] = {}

        # 1. ML urgency
        if ml_probabilities is None:
            shares["ml_urgency"] = (0.0, "No ML estimate (model unavailable or text has no known vocabulary)", [])
        else:
            urgency = sum(SOURCE_URGENCY.get(k, 0.5) * p for k, p in ml_probabilities.items())
            evidence = [{"type": "model", "probabilities": {k: round(v, 4) for k, v in ml_probabilities.items()}}]
            text = "Expected urgency = P(high) + 0.5 x P(medium)"
            if signals["urgency_negated"]:
                urgency *= 0.5
                text += ", halved because the sender says it is not urgent"
                rules.append({"rule": "explicit_non_urgency", "effect": "ML component halved", "depends_on": ["ml_urgency"],
                              "evidence": signals["urgency_negated"][0]["evidence"]})
            shares["ml_urgency"] = (urgency, text, evidence)

        # 2. Business impact, inherited from earlier open messages when this one is weaker
        own = self._impact(signals["impact"])
        inherited = 0.0 if resolved else INHERITED_IMPACT_FACTOR * self._impact(context.inherited_impact)
        if inherited > own:
            shares["business_impact"] = (inherited, f"Impact described earlier in this open conversation (x{INHERITED_IMPACT_FACTOR})",
                                         [{"type": "conversation", **h} for h in context.inherited_impact[:3]])
        else:
            shares["business_impact"] = (own, "Strongest impact signal, +0.1 for each further distinct signal" if own else "No impact signal found",
                                         [{"type": "rule", **h} for h in signals["impact"]])

        # 3. Deadline
        nearest, hours = self._earliest_deadline(signals["deadlines"]), None
        origin = "rule"
        if nearest is None and not resolved:
            nearest, origin = self._earliest_deadline(context.inherited_deadlines), "conversation"
        if nearest is None:
            shares["deadline"] = (0.0, "No requested deadline found", [])
        elif resolved:
            shares["deadline"] = (0.0, "Deadline ignored because the case is resolved", [])
        else:
            hours = (datetime.fromisoformat(nearest["deadline"]) - as_of).total_seconds() / 3600
            share = 1.0 if hours < 0 else next((s for limit, s in DEADLINE_BANDS if hours <= limit), DISTANT_DEADLINE)
            text = f"Deadline overdue by {-hours:.1f} h" if hours < 0 else f"Deadline in {hours:.1f} h"
            shares["deadline"] = (share, text, [{"type": origin, **nearest}])
            if nearest.get("ambiguous"):
                review.append("Deadline wording is ambiguous")

        # 4. Follow-ups: thread count, or the sender's own claim when it is higher
        claimed = signals["claimed_follow_ups"]
        count = 0 if resolved else max(context.follow_ups, claimed["count"] if claimed else 0)
        evidence = [] if resolved else [{"type": "conversation", **e} for e in context.evidence]
        if claimed and not resolved and claimed["count"] > context.follow_ups:
            evidence.append({"type": "rule", **claimed})
        shares["follow_ups"] = (min(count / FOLLOW_UPS_FOR_FULL_WEIGHT, 1.0), f"{count} unresolved follow-up(s)", evidence if count else [])

        # 5. Unresolved duration relative to the SLA
        waiting = signals["requires_response"] or context.follow_ups > 0 or signals["context_dependent"]
        open_hours = 0.0 if resolved or not waiting else context.unresolved_hours
        shares["unresolved_duration"] = (min(open_hours / sla_hours, 1.0), f"Open for {open_hours:.1f} h against an SLA of {sla_hours:g} h", [])

        # 6. Escalation. Urgency words count for at most half of it, and only with other support.
        supported = own > 0 or count > 0 or hours is not None or bool(signals["escalation"])
        words = signals["urgency_words"]
        unsupported_urgency = bool(words) and (marketing_only or not supported)
        if signals["escalation"] and not marketing_only:
            shares["escalation"] = (1.0, "Escalation language", [{"type": "rule", **h} for h in signals["escalation"]])
        elif words and not unsupported_urgency:
            shares["escalation"] = (0.5, "Urgency wording supported by other evidence", [{"type": "rule", **words[0]}])
        else:
            shares["escalation"] = (0.0, "Urgency wording ignored: nothing else supports it" if unsupported_urgency else "No escalation language", [])
        if unsupported_urgency:
            rules.append({"rule": "unsupported_urgency", "effect": "Urgency words add no points", "depends_on": [],
                          "evidence": words[0]["evidence"]})

        factors = {}
        for name in FACTORS:
            share, text, evidence = shares[name]
            enabled = name not in disabled
            share = min(max(share, 0.0), 1.0) if enabled else 0.0
            factors[name] = {"points": round(share * self.weights[name], 2), "max_points": self.weights[name],
                             "explanation": text if enabled else "Disabled for this what-if calculation", "evidence": evidence if enabled else [],
                             "enabled": enabled}
        raw = round(sum(f["points"] for f in factors.values()), 2)
        score = raw

        def adjust(rule: str, target: float, floor: bool, depends_on: list[str], why: str, proof: str | None) -> None:
            nonlocal score
            if set(depends_on) & disabled:
                return
            # A floor guarantees the level; the raw score still orders emails inside it. Adding less
            # than one 25-point band can never lift an email into the next level by itself.
            changed = round(max(score, target + raw * WITHIN_LEVEL_SHARE), 2) if floor else min(score, target)
            rules.append({"rule": rule, "effect": f"At least {level_for(target)}" if floor else f"At most {target:g}", "changed_score": changed != score,
                          "from": score, "to": changed, "reason": why, "depends_on": depends_on, "evidence": proof})
            score = changed

        critical = next((h for h in signals["impact"] if h["critical"]), None)
        confirmed_resolved = resolved or (signals["resolution"] and not signals["reopened"] and not own)
        if confirmed_resolved:
            proof = signals["resolution"]["evidence"] if signals["resolution"] else None
            adjust("resolved_case", 24, False, [], "The case is resolved and nothing indicates reopening", proof)
        elif signals["is_auto_reply"]:
            adjust("automatic_reply", 24, False, [], "Automatic replies need no action", None)
        elif marketing_only:
            adjust("promotional_email", 24, False, [], "Marketing content without an operational incident",
                   ", ".join(p["phrase"] for p in signals["promotional_evidence"]))
        else:
            if severe:
                adjust("major_impact", LEVEL_FLOOR["HIGH"], True, ["business_impact"], "Major impact signal", severe[0]["evidence"])
            if signals["has_request"] and not signals["urgency_negated"]:
                adjust("actionable_request", LEVEL_FLOOR["MEDIUM"], True, [], "The sender asks for an action", None)
            if signals["reopened"]:
                adjust("problem_returned", LEVEL_FLOOR["MEDIUM"], True, [], "The sender says the problem is back or still present", signals["reopened"]["evidence"])
            window = IMMINENT_HOURS_WITH_CONSEQUENCE if signals["consequence"] else IMMINENT_HOURS
            if hours is not None and hours <= window:
                adjust("imminent_or_overdue_deadline", LEVEL_FLOOR["HIGH"], True, ["deadline"],
                       f"Requested deadline is overdue or within {window} h"
                       + (f" and a consequence is stated ('{signals['consequence']}')" if signals["consequence"] else ""), nearest["evidence"])
            if count and not signals["urgency_negated"]:
                adjust("open_follow_up", LEVEL_FLOOR["MEDIUM"], True, ["follow_ups"], "Follow-up on a case that is still open", None)
            if count >= FOLLOW_UPS_FOR_FULL_WEIGHT:
                adjust("persistent_follow_ups", LEVEL_FLOOR["HIGH"], True, ["follow_ups"], f"{count} follow-ups without resolution", None)
            elif count >= 2 and open_hours >= sla_hours and not signals["urgency_negated"]:
                adjust("repeated_follow_up_past_sla", LEVEL_FLOOR["HIGH"], True, ["follow_ups", "unresolved_duration"],
                       f"{count} follow-ups and the case has been open longer than its SLA", None)
            if critical:
                adjust("severe_operational_risk", LEVEL_FLOOR["CRITICAL"], True, ["business_impact"],
                       f"Severe risk: {critical['signal'].replace('_', ' ')}" + (" (recognised by meaning)" if critical.get("method") == "semantic" else ""),
                       critical["evidence"])
                if "business_impact" not in disabled:
                    review.append("Severe operational risk: confirm immediately")

        score = round(min(max(score, 0.0), 100.0), 2)
        if signals["instruction_to_system"]:
            review.append("Email contains instructions aimed at automated systems; they were ignored")
        if promotional and severe:
            review.append("Promotional wording and a severe incident appear together")
        if signals["resolution"] and signals["impact"] and not resolved:
            review.append("Email mentions both a resolution and an open problem")
        if signals["too_little_information"] and not (resolved or context.follow_ups):
            review.append("Too little information to judge the request")
        if resolved and signals["context_dependent"]:
            review.append("Short follow-up on a resolved case: check whether it should be reopened")
        return PriorityResult(
            score=score, level=level_for(score), raw_score=raw, factors=factors, rules=rules, review_reasons=review,
            as_of=as_of.isoformat(), fake_urgency=unsupported_urgency,
            hidden_critical=bool(critical and not words and level_for(score) == "CRITICAL"),
        )

    @staticmethod
    def _impact(hits: list[dict]) -> float:
        if not hits:
            return 0.0
        return min(max(h["severity"] for h in hits) + EXTRA_IMPACT_BONUS * (len(hits) - 1), 1.0)

    @staticmethod
    def _earliest_deadline(items: list[dict]) -> dict | None:
        """The earliest requested deadline, which may already be overdue."""
        return min(items, key=lambda d: datetime.fromisoformat(d["deadline"]), default=None)
