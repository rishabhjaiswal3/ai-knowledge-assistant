"""Build the classifier's training embeddings and report its accuracy.

Run from backend/ (needs Bedrock access):  uv run python -m scripts.train_classifier

1. Embeds every TRAINING and TEST question with Titan V2 (same model as retrieval).
2. Saves them to app/ai/data/question_embeddings.npz (commit this file).
3. Reports 5-fold cross-validation on TRAINING and accuracy on the held-out TEST set.
"""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.model_selection import StratifiedKFold, cross_val_score

from app.ai.classifier import DATA_FILE, fit, training_fingerprint
from app.ai.question_types import TEST, TRAINING, QuestionType
from app.core.embeddings import embed_query


def embed_all(texts: list[str]) -> np.ndarray:
    with ThreadPoolExecutor(max_workers=4) as pool:
        return np.asarray(list(pool.map(embed_query, texts)), dtype=np.float32)


def main() -> None:
    train_texts, train_labels = zip(*TRAINING)
    test_texts, test_labels = zip(*TEST)
    print(f"Training: {len(train_texts)} questions {dict(Counter(str(t) for t in train_labels))}")
    print(f"Test:     {len(test_texts)} held-out questions\n")

    x_train, x_test = embed_all(list(train_texts)), embed_all(list(test_texts))
    y_train = np.asarray([str(label) for label in train_labels])
    y_test = np.asarray([str(label) for label in test_labels])

    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        DATA_FILE,
        x_train=x_train,
        y_train=y_train,
        x_test=x_test,
        y_test=y_test,
        fingerprint=np.asarray(training_fingerprint()),
    )
    print(f"Saved {DATA_FILE.relative_to(DATA_FILE.parents[3])}\n")

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    scores = cross_val_score(fit(x_train, y_train), x_train, y_train, cv=cv)
    print(f"5-fold cross-validation accuracy: {scores.mean():.1%} (±{scores.std():.1%})")

    model = fit(x_train, y_train)
    predicted = model.predict(x_test)
    print(f"Held-out test accuracy:           {np.mean(predicted == y_test):.1%}\n")

    labels = [str(t) for t in QuestionType]
    print(classification_report(y_test, predicted, labels=labels, zero_division=0))
    print("Confusion matrix (rows = expected, cols = predicted):")
    print("            " + " ".join(f"{label[:6]:>7}" for label in labels))
    for label, row in zip(labels, confusion_matrix(y_test, predicted, labels=labels)):
        print(f"{label[:11]:>11} " + " ".join(f"{n:>7}" for n in row))

    wrong = [(t, e, p) for t, e, p in zip(test_texts, y_test, predicted) if e != p]
    print(f"\nMisclassified ({len(wrong)}):")
    for text, expected, got in wrong:
        print(f"  expected {expected:<12} got {got:<12} {text}")


if __name__ == "__main__":
    main()
