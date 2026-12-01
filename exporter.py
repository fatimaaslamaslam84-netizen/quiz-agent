"""Export a quiz to a Word document (questions + answer key)."""
import io
from docx import Document
from docx.shared import Pt


def quiz_to_docx(quiz: dict, include_answers: bool = True) -> bytes:
    doc = Document()
    doc.styles["Normal"].font.name = "Calibri"
    doc.styles["Normal"].font.size = Pt(11)
    doc.add_heading(quiz.get("title", "Quiz"), 0)
    doc.add_paragraph("Name: ____________________    Date: ______________    Score: ______ / %d"
                      % len(quiz["questions"]))

    for i, q in enumerate(quiz["questions"], 1):
        p = doc.add_paragraph()
        p.add_run(f"Q{i}. {q['question']}").bold = True
        if q["type"] in ("mcq", "tf"):
            for j, opt in enumerate(q["options"]):
                doc.add_paragraph(f"{'ABCD'[j]}. {opt}", style="List Bullet")
        elif q["type"] == "short":
            doc.add_paragraph("Answer: ______________________________________________")
        doc.add_paragraph()

    if include_answers:
        doc.add_page_break()
        doc.add_heading("Answer Key", 1)
        for i, q in enumerate(quiz["questions"], 1):
            p = doc.add_paragraph()
            p.add_run(f"Q{i}: ").bold = True
            p.add_run(str(q["answer"]))
            if q.get("explanation"):
                doc.add_paragraph(f"Explanation: {q['explanation']}")

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
