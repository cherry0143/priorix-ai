from datetime import timedelta

import pytest
from pydantic import ValidationError

from app.config import PriorityWeights, Settings
from app.services.priority_engine import FACTORS, ConversationContext, PriorityEngine, level_for
from tests.conftest import MONDAY
from tests.unit.test_actions_signals import signals

ENGINE = PriorityEngine(PriorityWeights())
HIGH_ML = {"low": 0.0, "medium": 0.0, "high": 1.0}


def score(body, *, ml=None, context=None, hours=0, sla=48, disabled=(), subject=""):
    return ENGINE.evaluate(signals(body, subject), ml, context or ConversationContext(), MONDAY + timedelta(hours=hours), sla, frozenset(disabled))


@pytest.mark.parametrize("value,level", [(0, "LOW"), (24, "LOW"), (24.99, "LOW"), (25, "MEDIUM"), (49.99, "MEDIUM"), (50, "HIGH"), (74.99, "HIGH"), (75, "CRITICAL"), (100, "CRITICAL")])
def test_level_boundaries(value, level):
    assert level_for(value) == level


def test_weights_must_total_100():
    with pytest.raises(ValidationError):
        PriorityWeights(ml_urgency=50)


def test_every_factor_stays_within_its_weight():
    context = ConversationContext(follow_ups=50, unresolved_hours=10_000)
    result = score("Our production server is down, data breach, all payments failing. Escalate to your manager by today! It was due yesterday and is still pending.",
                   ml=HIGH_ML, context=context, hours=500)
    for name in FACTORS:
        assert 0 <= result.factors[name]["points"] <= result.factors[name]["max_points"]
    assert result.score <= 100 and result.level == "CRITICAL"


def test_ml_component_formula():
    assert score("Hello team", ml={"low": 0.2, "medium": 0.4, "high": 0.4}).factors["ml_urgency"]["points"] == pytest.approx(25 * 0.6)


def test_missing_ml_adds_nothing_and_says_so():
    factor = score("Hello team").factors["ml_urgency"]
    assert factor["points"] == 0 and "No ML estimate" in factor["explanation"]


@pytest.mark.parametrize("hours,points", [(-1, 20), (1, 20), (5, 17), (20, 14), (40, 10), (60, 7), (100, 4), (400, 1)])
def test_deadline_points_rise_as_time_passes(hours, points):
    evidence = signals("Nothing here.")
    evidence["deadlines"] = [{"deadline": (MONDAY + timedelta(hours=hours)).isoformat(), "phrase": "x", "evidence": "x", "ambiguous": False}]
    assert ENGINE.evaluate(evidence, None, ConversationContext(), MONDAY, 48).factors["deadline"]["points"] == points


def test_resolved_case_has_no_dynamic_points():
    result = score("Please reply by tomorrow.", context=ConversationContext(status="RESOLVED"), hours=200)
    assert result.level == "LOW"
    assert all(result.factors[f]["points"] == 0 for f in ("deadline", "follow_ups", "unresolved_duration"))


def test_claimed_and_counted_follow_ups_are_not_added_together():
    result = score("This is my third reminder.", context=ConversationContext(follow_ups=2))
    assert result.factors["follow_ups"]["points"] == 10


def test_urgency_words_alone_add_nothing():
    result = score("URGENT!!! Please pick a colour for the poster.")
    assert result.fake_urgency and result.factors["escalation"]["points"] == 0


def test_genuine_incident_is_not_suppressed_by_promotional_words():
    result = score("Our production server is down during the festive sale. Limited time offer page and coupon codes are failing for all customers.", ml=HIGH_ML)
    assert result.level == "CRITICAL"


def test_disabling_a_factor_also_disables_its_rules():
    body = "Our production server has stopped responding."
    assert score(body).level == "CRITICAL"
    changed = score(body, disabled=["business_impact"])
    assert changed.level == "LOW" and not changed.factors["business_impact"]["enabled"]


def test_wildcard_cors_is_rejected():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, cors_origins=["*"])


@pytest.mark.parametrize("follow_ups,hours,level", [(0, 0, "LOW"), (1, 10, "MEDIUM"), (2, 10, "MEDIUM"), (2, 48, "HIGH"), (3, 10, "HIGH")])
def test_unanswered_follow_ups_raise_the_level(follow_ups, hours, level):
    assert score("Any news?", context=ConversationContext(follow_ups=follow_ups, unresolved_hours=hours)).level == level


def test_a_plain_request_is_medium_unless_the_sender_says_it_can_wait():
    assert score("Please send the invoice.").level == "MEDIUM"
    assert score("Please send the invoice. No rush.").level == "LOW"


def test_floor_keeps_the_level_but_time_still_moves_the_score():
    body = "Please send the signed form by tomorrow, otherwise we lose the contract."
    results = [score(body, hours=h, context=ConversationContext(unresolved_hours=h)) for h in (0, 10, 30, 60)]
    values = [r.score for r in results]
    assert values == sorted(set(values)) and {r.level for r in results} == {"HIGH"}


def test_floor_never_reaches_the_next_level_and_is_monotonic():
    from app.services.priority_engine import WITHIN_LEVEL_SHARE

    for floor in (25, 50, 75):
        scores = [max(raw, floor + raw * WITHIN_LEVEL_SHARE) for raw in range(101)]
        assert scores == sorted(scores) and max(floor + raw * WITHIN_LEVEL_SHARE for raw in range(101)) < floor + 25
