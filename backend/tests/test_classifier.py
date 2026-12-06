"""Offline classifier checks — use the stored embeddings, no Bedrock call needed.

Run from backend/:  uv run pytest tests/test_classifier.py -q
"""
import numpy as np
import pytest

from app.ai import classifier
from app.ai.question_types import QuestionType


@pytest.fixture(scope="module")
def data():
    return np.load(classifier.DATA_FILE, allow_pickle=False)


def test_embeddings_match_training_set(data):
    # Fails if someone edits TRAINING without re-running scripts.train_classifier.
    assert str(data["fingerprint"]) == classifier.training_fingerprint()


def test_held_out_accuracy(data):
    model = classifier.fit(data["x_train"], data["y_train"])
    accuracy = np.mean(model.predict(data["x_test"]) == data["y_test"])
    assert accuracy >= 0.85


def test_decision_questions_always_routed_to_decision_pipeline(data):
    model = classifier.fit(data["x_train"], data["y_train"])
    is_decision = data["y_test"] == QuestionType.DECISION
    assert set(model.predict(data["x_test"][is_decision])) == {QuestionType.DECISION}


def test_classify_uses_given_vector_without_bedrock(data, monkeypatch):
    def fail(_):
        raise AssertionError("embed_query must not be called when a vector is passed")

    monkeypatch.setattr(classifier, "embed_query", fail)
    result = classifier.classify("ignored", vector=data["x_test"][0].tolist())
    assert result.question_type in set(QuestionType)
    assert 0 <= result.confidence <= 1
    assert abs(sum(result.probabilities.values()) - 1) < 0.01
