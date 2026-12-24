import csv
from functools import lru_cache
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import CountVectorizer, TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score
from sklearn.pipeline import make_pipeline

from database import Experiment
from schemas import Method


def read_split(name: str):
    questions, labels = [], []
    path = Path(__file__).with_name("questions.csv")
    with path.open(encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            if row["split"] == name:
                questions.append(row["question"])
                labels.append(row["label"])
    return questions, labels


@lru_cache(maxsize=8)
def train(method: Method, c: float):
    questions, labels = read_split("train")
    # Оба варианта используют один и тот же словарь из обучающей выборки.
    pattern = r"(?u)\b\w+\b"
    words = CountVectorizer(token_pattern=pattern, max_features=4000, dtype=np.float32)
    if method == "TF-IDF":
        words.fit(questions)
        words = TfidfVectorizer(token_pattern=pattern, vocabulary=words.vocabulary_, dtype=np.float32)
    classifier = LogisticRegression(C=c, max_iter=500, random_state=42)
    model = make_pipeline(words, classifier)
    return model.fit(questions, labels)


def predict(question: str, experiment: Experiment):
    model = train(experiment.method, experiment.c)
    probabilities = model.predict_proba([question])[0]
    best = probabilities.argmax()
    return str(model.classes_[best]), round(float(probabilities[best]), 4)


def run_experiment(method: Method, c: float):
    model = train(method, c)
    questions, labels = read_split("validation")
    answers = model.predict(questions)
    return Experiment(
        method=method,
        c=c,
        macro_f1=round(f1_score(labels, answers, average="macro"), 4),
        accuracy=round(accuracy_score(labels, answers), 4),
        weighted_f1=round(f1_score(labels, answers, average="weighted"), 4),
    )
