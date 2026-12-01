import json
import os
import random
import time

import streamlit as st
from dotenv import load_dotenv

import storage
from exporter import quiz_to_docx
from extractors import extract_text
from llm import DEFAULT_MODELS, LLMError
from pdf_exporter import quiz_to_pdf, result_to_pdf
from quiz_engine import TYPE_LABELS, generate_quiz, grade_quiz

load_dotenv()
st.set_page_config(page_title="Quiz Generator Agent", page_icon="🧠", layout="wide")
st.title("🧠 Quiz Generator Agent")

S = st.session_state
for k, v in {"quiz": None, "result": None, "started": False, "start_ts": 0.0,
             "end_ts": 0.0, "time_limit": 0, "answers": {}, "time_taken": 0}.items():
    S.setdefault(k, v)


def submit_quiz():
    quiz = S.quiz
    S.answers = {i: (S.get(f"a{i}") or "") for i in range(len(quiz["questions"]))}
    S.result = grade_quiz(quiz, S.answers)
    S.time_taken = int(time.time() - S.start_ts)
    S.started = False
    storage.save_entry(quiz, S.result)


def reset_attempt():
    if S.quiz:
        for i in range(len(S.quiz["questions"])):
            S.pop(f"a{i}", None)
    S.result, S.started = None, False


@st.fragment(run_every=1)
def timer_box():
    left = int(S.end_ts - time.time())
    if left <= 0:
        st.rerun()  # full rerun -> auto submit below
    st.markdown(f"### ⏱️ Time left: {max(left, 0) // 60:02d}:{max(left, 0) % 60:02d}")


# ---------------- Sidebar ----------------
with st.sidebar:
    st.header("⚙️ AI Settings")
    provider = st.selectbox("Provider", list(DEFAULT_MODELS))
    env_key = os.getenv("ANTHROPIC_API_KEY" if provider.startswith("Anthropic") else "GEMINI_API_KEY", "")
    api_key = st.text_input("API key", value=env_key, type="password")
    model = st.text_input("Model", value=DEFAULT_MODELS[provider])
    st.caption("Your key is only used on your own computer.")

tab_gen, tab_take, tab_hist = st.tabs(["1️⃣ Generate Quiz", "2️⃣ Take Quiz", "3️⃣ History"])

# ---------------- Tab 1: Generate ----------------
with tab_gen:
    c1, c2 = st.columns(2)
    with c1:
        up = st.file_uploader("Upload notes (PDF / DOCX / PPTX / TXT)",
                              type=["pdf", "docx", "pptx", "txt", "md"])
        pasted = st.text_area("Or paste your text", height=150)
        topic = st.text_input("Topic (optional, if you are not giving any material)")
    with c2:
        n = st.slider("Number of questions", 3, 30, 10)
        types = st.multiselect("Question types", list(TYPE_LABELS),
                               default=["mcq", "tf"], format_func=TYPE_LABELS.get)
        difficulty = st.select_slider("Difficulty level", ["Easy", "Medium", "Hard"], value="Medium")
        timer_choice = st.selectbox("Timer", ["No timer", "5 minutes", "10 minutes", "15 minutes"])
        language = st.selectbox("Question language", ["English", "Urdu", "Roman Urdu"])
        shuffle = st.checkbox("Shuffle options", value=True)

    if st.button("✨ Generate Quiz", type="primary"):
        source = pasted.strip()
        if up is not None:
            try:
                source = extract_text(up) + "\n" + source
            except Exception as e:
                st.error(f"Could not read the file: {e}")
                st.stop()
        if not source.strip() and not topic.strip():
            st.warning("Please upload material, paste text, or enter a topic.")
        elif not types:
            st.warning("Please select at least one question type.")
        else:
            with st.spinner("Generating your quiz..."):
                try:
                    quiz = generate_quiz(source, topic, n, types, difficulty, language,
                                         provider, api_key, model)
                    if shuffle:
                        for q in quiz["questions"]:
                            if q["type"] == "mcq":
                                random.shuffle(q["options"])
                    quiz["time_limit_min"] = 0 if timer_choice == "No timer" else int(timer_choice.split()[0])
                    quiz["difficulty"] = difficulty
                    reset_attempt()
                    S.quiz = quiz
                    storage.save_entry(quiz)
                    st.success(f"✅ {len(quiz['questions'])} questions generated! Open the 'Take Quiz' tab.")
                except (LLMError, ValueError) as e:
                    st.error(str(e))

    if S.quiz:
        st.subheader("📥 Download Quiz")
        d1, d2, d3, d4 = st.columns(4)
        d1.download_button("PDF (student copy)", quiz_to_pdf(S.quiz, False), "quiz.pdf")
        d2.download_button("PDF (with answers)", quiz_to_pdf(S.quiz, True), "quiz_with_answers.pdf")
        d3.download_button("Word (.docx)", quiz_to_docx(S.quiz, True), "quiz.docx")
        d4.download_button("JSON", json.dumps(S.quiz, ensure_ascii=False, indent=2), "quiz.json")

# ---------------- Tab 2: Take quiz ----------------
with tab_take:
    quiz = S.quiz
    if S.started and S.time_limit and time.time() >= S.end_ts:
        submit_quiz()  # time is up -> auto submit

    if not quiz:
        st.info("Generate a quiz first, or load one from History.")

    elif S.result is None and not S.started:
        st.subheader(quiz["title"])
        tl = quiz.get("time_limit_min", 0)
        st.write(f"**Questions:** {len(quiz['questions'])}  |  "
                 f"**Difficulty:** {quiz.get('difficulty', '-')}  |  "
                 f"**Timer:** {str(tl) + ' minutes' if tl else 'No timer'}")
        if st.button("▶️ Start Quiz", type="primary"):
            reset_attempt()
            S.started, S.start_ts = True, time.time()
            S.time_limit = tl * 60
            S.end_ts = S.start_ts + S.time_limit
            st.rerun()

    elif S.started:
        st.subheader(quiz["title"])
        if S.time_limit:
            timer_box()
        for i, q in enumerate(quiz["questions"]):
            st.markdown(f"**Q{i+1}. {q['question']}**")
            if q["type"] in ("mcq", "tf"):
                st.radio("Select an answer", q["options"], index=None,
                         key=f"a{i}", label_visibility="collapsed")
            else:
                st.text_input("Your answer", key=f"a{i}", label_visibility="collapsed")
            st.divider()
        if st.button("✅ Submit Quiz", type="primary"):
            submit_quiz()
            st.rerun()

    else:
        r = S.result
        if S.time_limit and S.time_taken >= S.time_limit:
            st.warning("⏰ Time was up, so your quiz was submitted automatically.")
        correct = r["score"]
        unanswered = sum(1 for d in r["details"] if not d["user_answer"])
        wrong = r["total"] - correct - unanswered

        st.subheader("🏆 Result Card")
        m1, m2, m3, m4, m5 = st.columns(5)
        m1.metric("Score", f"{correct} / {r['total']}")
        m2.metric("Percentage", f"{r['percent']}%")
        m3.metric("Correct", correct)
        m4.metric("Wrong", wrong)
        m5.metric("Unanswered", unanswered)
        st.write(f"⏱️ Time taken: {S.time_taken // 60}m {S.time_taken % 60}s")
        st.progress(r["percent"] / 100)
        if r["percent"] >= 80:
            st.success("Excellent work!")
        elif r["percent"] >= 50:
            st.info("Good effort. Keep practicing!")
        else:
            st.error("Needs more revision. You can do it!")
        if r["weak_topics"]:
            st.warning("📌 Topics to revise: " + ", ".join(r["weak_topics"]))

        show_correct = st.checkbox("Show correct answers", value=True)
        for i, (q, d) in enumerate(zip(quiz["questions"], r["details"])):
            icon = "✅" if d["correct"] else "❌"
            with st.expander(f"{icon} Q{i+1}. {q['question']}"):
                st.write(f"**Your answer:** {d['user_answer'] or '(blank)'}")
                if show_correct:
                    st.write(f"**Correct answer:** {q['answer']}")
                    if q.get("explanation"):
                        st.info(q["explanation"])

        b1, b2, b3 = st.columns(3)
        b1.download_button("📄 Download Result (PDF)",
                           result_to_pdf(quiz, r, S.answers, show_correct), "result.pdf")
        b2.download_button("📄 Download Quiz (PDF)", quiz_to_pdf(quiz, show_correct), "quiz.pdf")
        if b3.button("🔁 Retake Quiz"):
            reset_attempt()
            st.rerun()

# ---------------- Tab 3: History ----------------
with tab_hist:
    hist = storage.load()
    if not hist:
        st.info("No history yet.")
    for idx, h in enumerate(hist):
        cols = st.columns([4, 2, 2])
        cols[0].write(f"**{h['quiz'].get('title', 'Quiz')}**  \n{h['time']}")
        cols[1].write("Not attempted" if h["score"] is None else f"{h['score']} ({h['percent']}%)")
        if cols[2].button("Load", key=f"load{idx}"):
            reset_attempt()
            S.quiz = h["quiz"]
            st.success("Quiz loaded. Open the 'Take Quiz' tab.")
    if hist and st.button("🗑️ Clear history"):
        storage.clear()
        st.rerun()
