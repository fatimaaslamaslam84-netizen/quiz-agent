# Quiz Generator Agent

Notes (PDF/DOCX/PPTX/TXT), pasted text ya sirf topic se AI quiz banata hai.

## Features
- Upload notes / paste text / topic only
- Question types: MCQ, True/False, Short answer, Fill in the blank
- Difficulty (Easy/Medium/Hard), question count, language (English/Urdu/Roman Urdu)
- Timer (5/10/15 min, auto-submit), interactive quiz, result card, show correct answers
- Weak-topic detection
- Download: PDF (student copy / with answers), result PDF, Word, JSON
- Quiz history (local JSON)
- Providers: Claude (Anthropic) ya Google Gemini

## Setup
1. Python 3.10+ install karein
2. Terminal mein folder kholein:
   pip install -r requirements.txt
3. `.env.example` ko copy karke `.env` banayein, apni API key daalein
   (Gemini ki free key: aistudio.google.com/apikey)
4. Run:
   streamlit run app.py

## Files
- app.py - UI (Streamlit)
- llm.py - Claude/Gemini API calls
- quiz_engine.py - prompt, validation, grading
- extractors.py - file se text nikalna
- exporter.py - Word export
- pdf_exporter.py - PDF export
- storage.py - history
