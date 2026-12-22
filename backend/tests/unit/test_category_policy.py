"""The policy that combines the trained classifier with category descriptions."""
import pytest

LEAVE = "i would like to apply for leave"  # an example phrase of Human Resources


@pytest.fixture
def decide(container, session):
    classifier = container.pipeline.classifier

    def _decide(text, **probabilities):
        full = {label: 0.0 for label in container.registry.get("classifier").labels} | {k.replace("_", " "): v for k, v in probabilities.items()}
        return classifier.decide(session, text, full, container.embeddings.encode([text])[0])

    container.settings.classifier_min_probability, container.settings.classifier_min_margin = 0.4, 0.0
    return _decide


def test_confident_classifier_is_kept(decide):
    result = decide(LEAVE, Technical_Support=0.9, Human_Resources=0.1)
    assert (result.category.name, result.engine, result.review_reasons) == ("Technical Support", "trained_classifier", [])


def test_unsure_classifier_yields_to_a_clear_match(decide):
    result = decide(LEAVE, Technical_Support=0.3, Human_Resources=0.2)
    assert (result.category.name, result.engine) == ("Human Resources", "semantic_category")
    assert result.alternatives == [{"category": "Technical Support", "probability": 0.3}] and result.probability is None


def test_unsure_classifier_without_a_clear_match_is_flagged(decide):
    result = decide("qwerty zxcvb asdfg", Technical_Support=0.3, Human_Resources=0.2)
    assert result.category.name == "Technical Support" and result.review_reasons


def test_agreement_of_both_methods_removes_the_flag(decide):
    result = decide(LEAVE, Human_Resources=0.3, Technical_Support=0.2)
    assert (result.category.name, result.engine, result.review_reasons) == ("Human Resources", "trained_classifier", [])
