"""PDF exports: the quiz itself (with/without answers) and the result card."""
import io
from xml.sax.saxutils import escape

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak

_ss = getSampleStyleSheet()
TITLE = _ss["Title"]
H2 = _ss["Heading2"]
BODY = ParagraphStyle("body", parent=_ss["BodyText"], fontSize=11, leading=15)
Q = ParagraphStyle("q", parent=BODY, fontName="Helvetica-Bold", spaceBefore=8)
OPT = ParagraphStyle("opt", parent=BODY, leftIndent=18)


def _p(text, style=BODY):
    return Paragraph(escape(str(text)), style)


def _build(story):
    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm,
                      topMargin=2 * cm, bottomMargin=2 * cm).build(story)
    return buf.getvalue()


def quiz_to_pdf(quiz: dict, include_answers: bool = False) -> bytes:
    story = [_p(quiz.get("title", "Quiz"), TITLE),
             _p(f"Name: ____________________   Date: ____________   "
                f"Score: ____ / {len(quiz['questions'])}"),
             Spacer(1, 12)]
    for i, q in enumerate(quiz["questions"], 1):
        story.append(_p(f"Q{i}. {q['question']}", Q))
        if q["type"] in ("mcq", "tf"):
            for j, opt in enumerate(q["options"]):
                story.append(_p(f"{'ABCD'[j]}. {opt}", OPT))
        elif q["type"] == "short":
            story.append(_p("Answer: " + "_" * 60, OPT))
        else:
            story.append(_p("Answer: " + "_" * 30, OPT))
    if include_answers:
        story += [PageBreak(), _p("Answer Key", H2)]
        for i, q in enumerate(quiz["questions"], 1):
            story.append(_p(f"Q{i}: {q['answer']}", Q))
            if q.get("explanation"):
                story.append(_p("Explanation: " + q["explanation"], OPT))
    return _build(story)


def result_to_pdf(quiz: dict, result: dict, answers: dict, show_correct: bool = True) -> bytes:
    story = [_p(quiz.get("title", "Quiz") + " - Result", TITLE),
             _p(f"Score: {result['score']} / {result['total']}  ({result['percent']}%)", H2)]
    if result.get("weak_topics"):
        story.append(_p("Topics to revise: " + ", ".join(result["weak_topics"])))
    story.append(Spacer(1, 10))
    for i, (q, d) in enumerate(zip(quiz["questions"], result["details"]), 1):
        mark = "Correct" if d["correct"] else "Wrong"
        story.append(_p(f"Q{i}. {q['question']}  [{mark}]", Q))
        story.append(_p("Your answer: " + (d["user_answer"] or "(blank)"), OPT))
        if show_correct:
            story.append(_p("Correct answer: " + str(q["answer"]), OPT))
            if q.get("explanation"):
                story.append(_p("Explanation: " + q["explanation"], OPT))
    return _build(story)
