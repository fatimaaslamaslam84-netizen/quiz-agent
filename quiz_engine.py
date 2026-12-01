"""Builds the prompt, calls the LLM, validates the quiz, and grades answers."""
import json
import re
from difflib import SequenceMatcher

from llm import call_llm

MAX_CHARS = 14000  # keep prompts small enough for free tiers

SYSTEM = (
    "You are an expert teacher who writes accurate, clear exam questions. "
    "Respond with VALID JSON only. No markdown fences, no extra commentary."
)

TYPE_LABELS = {
    "mcq": "Multiple choice (4 options)",
    "tf": "True / False",
    "short": "Short answer",
    "fill": "Fill in the blank",
}


def _build_prompt(source, topic, n, types, difficulty, language):
    type_list = ", ".join(types)
    return f"""Create a quiz with exactly {n} questions.
Allowed question types: {type_list}. Spread them roughly evenly.
Difficulty: {difficulty}.
Language of questions: {language}.
{"Topic: " + topic if topic else ""}
{"Base the questions ONLY on this material:\n\"\"\"\n" + source + "\n\"\"\"" if source else "Use your own accurate knowledge of the topic."}

Return JSON in exactly this shape:
{{
  "title": "short quiz title",
  "questions": [
    {{
      "type": "mcq",
      "question": "...",
      "options": ["option 1", "option 2", "option 3", "option 4"],
      "answer": "must be exactly one of the options",
      "explanation": "1-2 simple sentences why",
      "topic": "sub-topic name"
    }},
    {{"type": "tf", "question": "statement", "answer": "True", "explanation": "...", "topic": "..."}},
    {{"type": "short", "question": "...", "answer": "model answer, 1-2 sentences", "keywords": ["key","words"], "explanation": "...", "topic": "..."}},
    {{"type": "fill", "question": "Sentence with ____ blank", "answer": "missing word", "keywords": ["missing word"], "explanation": "...", "topic": "..."}}
  ]
}}
Rules: only use the allowed types, exactly one correct answer for mcq/tf, no duplicate questions."""


def _parse_json(text: str) -> dict:
    text = text.strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.MULTILINE).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, re.DOTALL)
        if m:
            return json.loads(m.group(0))
        raise ValueError("AI ka jawab valid JSON nahi tha. Dobara try karein.")


def _validate(quiz: dict, types: list) -> dict:
    good = []
    for q in quiz.get("questions", []):
        t = q.get("type")
        if t not in types or not q.get("question") or not q.get("answer"):
            continue
        if t == "mcq":
            opts = q.get("options") or []
            if len(opts) < 2:
                continue
            if q["answer"] not in opts:
                # try to rescue answers like "B" or "B. text"
                letter = str(q["answer"]).strip()[:1].upper()
                idx = "ABCD".find(letter)
                if 0 <= idx < len(opts):
                    q["answer"] = opts[idx]
                else:
                    continue
        if t == "tf":
            q["options"] = ["True", "False"]
            q["answer"] = "True" if str(q["answer"]).lower().startswith("t") else "False"
        q.setdefault("explanation", "")
        q.setdefault("topic", "General")
        q.setdefault("keywords", [])
        good.append(q)
    if not good:
        raise ValueError("Koi valid question nahi bana. Material ya settings change karke dobara try karein.")
    quiz["questions"] = good
    quiz.setdefault("title", "Quiz")
    return quiz


def generate_quiz(source, topic, n, types, difficulty, language, provider, api_key, model):
    source = (source or "")[:MAX_CHARS]
    prompt = _build_prompt(source, topic, n, types, difficulty, language)
    raw = call_llm(prompt, SYSTEM, provider, api_key, model)
    return _validate(_parse_json(raw), types)


def _norm(s):
    return re.sub(r"[^a-z0-9 ]", "", str(s).lower()).strip()


def grade_answer(q: dict, user_answer: str) -> bool:
    ua = _norm(user_answer)
    if not ua:
        return False
    if q["type"] in ("mcq", "tf"):
        return _norm(user_answer) == _norm(q["answer"])
    if q["type"] == "fill":
        return SequenceMatcher(None, ua, _norm(q["answer"])).ratio() >= 0.8
    # short answer: keyword coverage, fallback to similarity
    kws = [_norm(k) for k in q.get("keywords", []) if k]
    if kws:
        hit = sum(1 for k in kws if k in ua)
        return hit / len(kws) >= 0.5
    return SequenceMatcher(None, ua, _norm(q["answer"])).ratio() >= 0.6


def grade_quiz(quiz: dict, answers: dict) -> dict:
    results, weak = [], {}
    score = 0
    for i, q in enumerate(quiz["questions"]):
        ua = answers.get(i, "")
        ok = grade_answer(q, ua)
        score += ok
        if not ok:
            weak[q.get("topic", "General")] = weak.get(q.get("topic", "General"), 0) + 1
        results.append({"correct": ok, "user_answer": ua})
    total = len(quiz["questions"])
    return {
        "score": score,
        "total": total,
        "percent": round(100 * score / total) if total else 0,
        "details": results,
        "weak_topics": sorted(weak, key=weak.get, reverse=True),
    }
