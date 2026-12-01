"""Saves quiz history (generated quizzes + attempts) in a local JSON file."""
import json
import os
from datetime import datetime

PATH = os.path.join(os.path.dirname(__file__), "data", "history.json")


def load():
    if not os.path.exists(PATH):
        return []
    try:
        with open(PATH, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def save_entry(quiz, result=None):
    hist = load()
    hist.insert(0, {
        "time": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "quiz": quiz,
        "score": result["score"] if result else None,
        "percent": result["percent"] if result else None,
        "weak_topics": result["weak_topics"] if result else [],
    })
    os.makedirs(os.path.dirname(PATH), exist_ok=True)
    with open(PATH, "w", encoding="utf-8") as f:
        json.dump(hist[:50], f, ensure_ascii=False, indent=2)


def clear():
    if os.path.exists(PATH):
        os.remove(PATH)
