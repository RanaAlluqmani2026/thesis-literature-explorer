"""Train an exploratory lexical ranker on synthetic query–title pairs."""
import csv
import json
import random
from pathlib import Path

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score
from sklearn.model_selection import train_test_split

ROOT = Path(__file__).resolve().parents[1]
MODEL_PATH = ROOT / "server" / "ranker.joblib"
TOKEN_PATTERN = r"(?u)\b[a-zA-Z0-9][a-zA-Z0-9-]+\b"


def pair_features(vectorizer, query, titles):
    tokenize = vectorizer.build_analyzer()
    query_terms = set(tokenize(query))
    if not query_terms:
        return [[0, 0] for _ in titles]
    title_vectors = vectorizer.transform(titles)
    query_vector = vectorizer.transform([query])
    similarities = (title_vectors @ query_vector.T).toarray().ravel()
    return [
        [float(similarity), len(query_terms.intersection(tokenize(title))) / len(query_terms)]
        for similarity, title in zip(similarities, titles)
    ]


def make_pairs(records, vectorizer, rng):
    tokenize = vectorizer.build_analyzer()
    by_topic = {}
    for row in records:
        by_topic.setdefault(row["topic"], []).append(row)
    features, labels = [], []
    for row in records:
        terms = list(dict.fromkeys(tokenize(row["title"])))
        if len(terms) < 2:
            continue
        query = " ".join(rng.sample(terms, min(len(terms), rng.randint(2, 5))))
        same_topic = [item for item in by_topic[row["topic"]] if item["pmid"] != row["pmid"]]
        others = [item for item in records if item["topic"] != row["topic"]]
        candidates = [row, *rng.sample(same_topic, 2), rng.choice(others)]
        features.extend(pair_features(vectorizer, query, [item["title"] for item in candidates]))
        labels.extend([1, 0, 0, 0])
    return features, labels


def train():
    with (ROOT / "data" / "titles.csv").open(encoding="utf-8", newline="") as source:
        rows = list(csv.DictReader(source))
    training, testing = train_test_split(
        rows, test_size=0.25, random_state=42, stratify=[row["topic"] for row in rows]
    )
    vectorizer = TfidfVectorizer(stop_words="english", token_pattern=TOKEN_PATTERN)
    vectorizer.fit(row["title"] for row in training)

    training_features, training_labels = make_pairs(training, vectorizer, random.Random(42))
    test_features, test_labels = make_pairs(testing, vectorizer, random.Random(43))
    model = LogisticRegression(class_weight="balanced", random_state=42)
    model.fit(training_features, training_labels)
    report = {
        "training_titles": len(training),
        "test_titles": len(testing),
        "training_pairs": len(training_labels),
        "test_pairs": len(test_labels),
        "synthetic_test_average_precision": float(
            average_precision_score(test_labels, model.predict_proba(test_features)[:, 1])
        ),
    }
    joblib.dump({"vectorizer": vectorizer, "model": model}, MODEL_PATH)
    MODEL_PATH.with_name("evaluation.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    train()
