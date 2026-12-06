"""System 1 question classifier: Titan embedding → logistic regression.

Not an LLM. A small, fast, deterministic model trained on the labeled questions in
question_types.py. It reuses the same 1024-d embedding that retrieval computes, so
classifying a question costs no extra model call.

The training embeddings are precomputed by `uv run python -m scripts.train_classifier`
and stored in app/ai/data/question_embeddings.npz (plain arrays, loaded without pickle).
The model is fitted from them in a few milliseconds on first use.
"""
import hashlib
import logging
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression

from app.ai.question_types import DECISION_TYPES, TRAINING, QuestionType
from app.core.embeddings import embed_query

logger = logging.getLogger(__name__)

DATA_FILE = Path(__file__).parent / "data" / "question_embeddings.npz"
LOW_CONFIDENCE = 0.45  # below this the label is returned but flagged as uncertain


@dataclass(frozen=True)
class Classification:
    question_type: QuestionType
    confidence: float  # probability of the chosen label, 0..1
    probabilities: dict[str, float]  # every label → probability

    @property
    def low_confidence(self) -> bool:
        return self.confidence < LOW_CONFIDENCE

    @property
    def route(self) -> str:
        """Where the ask pipeline sends the question."""
        if self.question_type == QuestionType.OUT_OF_SCOPE:
            return "out_of_scope"
        if self.question_type == QuestionType.SUMMARY:
            return "summary"
        return "decision_pipeline" if self.question_type in DECISION_TYPES else "answer"


def training_fingerprint() -> str:
    """Changes whenever the labeled training set changes → tells us the .npz is stale."""
    joined = "\n".join(f"{label}\t{text}" for text, label in TRAINING)
    return hashlib.sha256(joined.encode()).hexdigest()[:16]


def fit(x: np.ndarray, y: np.ndarray) -> LogisticRegression:
    model = LogisticRegression(C=8.0, max_iter=5000, class_weight="balanced")
    model.fit(x, y)
    return model


@lru_cache
def _model() -> LogisticRegression:
    if not DATA_FILE.exists():
        raise RuntimeError(
            f"{DATA_FILE.name} missing — run: uv run python -m scripts.train_classifier"
        )
    data = np.load(DATA_FILE, allow_pickle=False)
    if str(data["fingerprint"]) != training_fingerprint():
        logger.warning("Classifier embeddings are stale; re-run scripts.train_classifier")
    model = fit(data["x_train"], data["y_train"])
    logger.info("Question classifier ready (%d training examples)", len(data["y_train"]))
    return model


def classify(question: str, vector: list[float] | None = None) -> Classification:
    """Label a question. Pass the retrieval embedding as `vector` to avoid a second Bedrock call."""
    model = _model()
    x = np.asarray(vector if vector is not None else embed_query(question), dtype=np.float32)
    probs = model.predict_proba(x.reshape(1, -1))[0]
    best = int(np.argmax(probs))
    return Classification(
        question_type=QuestionType(model.classes_[best]),
        confidence=round(float(probs[best]), 3),
        probabilities={str(c): round(float(p), 3) for c, p in zip(model.classes_, probs)},
    )
