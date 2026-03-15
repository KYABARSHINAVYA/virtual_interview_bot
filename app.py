import streamlit as st
import requests
import pdfplumber
import docx

# ----------------------------------------
# Configuration
# ----------------------------------------
OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL_NAME = "llama3"

TOTAL_QUESTIONS = 15
TECH_QUESTIONS = 10
HR_QUESTIONS = 5

SYSTEM_PROMPT = """
You are a senior technical interviewer.

STRICT RULES:
- Use BOTH job description and resume.
- Ask ONE question at a time.
- First 10 questions must be technical (core + projects + scenarios).
- Last 5 must be HR/behavioral.
- Do NOT repeat questions.
- Keep questions concise and professional.
"""

# ----------------------------------------
# Ollama API Call
# ----------------------------------------
def ask_ollama(prompt, temperature=0.7):
    try:
        response = requests.post(
            OLLAMA_URL,
            json={
                "model": MODEL_NAME,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": temperature}
            }
        )
        response.raise_for_status()
        return response.json().get("response", "").strip()
    except Exception as e:
        return f"Error: {str(e)}"

# ----------------------------------------
# Resume Extraction
# ----------------------------------------
def extract_resume_text(uploaded_file):
    if uploaded_file.type == "application/pdf":
        text = ""
        with pdfplumber.open(uploaded_file) as pdf:
            for page in pdf.pages:
                if page.extract_text():
                    text += page.extract_text() + "\n"
        return text

    elif uploaded_file.type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
        doc = docx.Document(uploaded_file)
        return "\n".join([p.text for p in doc.paragraphs])

    return ""

# ----------------------------------------
# Streamlit Setup
# ----------------------------------------
st.set_page_config(page_title="AI Interview System")
st.title("AI Interview Chatbot (LLaMA 3)")

job_description = st.text_area("Enter Job Description")
resume_file = st.file_uploader("Upload Resume", type=["pdf", "docx"])

# ----------------------------------------
# Session State Initialization
# ----------------------------------------
if "started" not in st.session_state:
    st.session_state.started = False

if "conversation" not in st.session_state:
    st.session_state.conversation = ""

if "current_question" not in st.session_state:
    st.session_state.current_question = ""

if "question_count" not in st.session_state:
    st.session_state.question_count = 0

if "score" not in st.session_state:
    st.session_state.score = 0

# ----------------------------------------
# Start Interview
# ----------------------------------------
if st.button("Start Interview"):

    if not job_description or not resume_file:
        st.warning("Please provide JD and Resume.")
    else:
        resume_text = extract_resume_text(resume_file)

        st.session_state.conversation = (
            SYSTEM_PROMPT +
            "\n\nJob Description:\n" + job_description +
            "\n\nResume:\n" + resume_text
        )

        st.session_state.started = True
        st.session_state.score = 0
        st.session_state.question_count = 1

        with st.spinner("Generating first question..."):
            first_prompt = (
                st.session_state.conversation +
                "\n\nAsk Question 1 (Technical)."
            )
            st.session_state.current_question = ask_ollama(first_prompt)

        st.rerun()

# ----------------------------------------
# Interview Flow
# ----------------------------------------
if st.session_state.started:

    # Only display the question (NO NUMBER)
    st.write(st.session_state.current_question)

    with st.form("answer_form", clear_on_submit=True):

        user_answer = st.text_input("Your Answer")
        submitted = st.form_submit_button("Submit Answer")

    if submitted:

        if user_answer.strip() == "":
            st.warning("Please enter your answer.")
        else:

            # Evaluate Answer
            check_prompt = f"""
You are an expert interviewer.

Respond with ONLY one word:
Correct
OR
Wrong

Question:
{st.session_state.current_question}

Answer:
{user_answer}
"""

            with st.spinner("Evaluating answer..."):
                result = ask_ollama(check_prompt, temperature=0)

            if "Correct" in result:
                st.success("Correct ✅")
                st.session_state.score += 1
            else:
                st.error("Wrong ❌")

            # Save conversation
            st.session_state.conversation += (
                f"\nInterviewer: {st.session_state.current_question}"
                f"\nCandidate: {user_answer}"
            )

            # Stop interview if last question
            if st.session_state.question_count >= TOTAL_QUESTIONS:
                st.session_state.started = False
                st.rerun()

            # Decide question type
            if st.session_state.question_count < TECH_QUESTIONS:
                question_type = "Technical"
            else:
                question_type = "HR"

            st.session_state.question_count += 1

            # Generate next question
            with st.spinner("Generating next question..."):
                next_prompt = (
                    st.session_state.conversation +
                    f"\n\nAsk Question {st.session_state.question_count} ({question_type})."
                )
                st.session_state.current_question = ask_ollama(next_prompt)

            st.rerun()

# ----------------------------------------
# Final Results
# ----------------------------------------
if not st.session_state.started and st.session_state.question_count >= TOTAL_QUESTIONS:

    st.subheader("Interview Completed 🎉")

    total = TOTAL_QUESTIONS
    score = st.session_state.score
    percentage = (score / total) * 100

    st.write(f"### Final Score: {score} / {total}")
    st.write(f"### Percentage: {percentage:.1f}%")

    final_prompt = f"""
You are a senior technical interviewer.

Provide a concise 4-5 line professional performance summary.

Interview Transcript:
{st.session_state.conversation}

Score: {score}/{total}
"""

    with st.spinner("Generating Performance Summary..."):
        feedback = ask_ollama(final_prompt, temperature=0.5)

    st.write("### Overall Performance Feedback")
    st.write(feedback)

    if st.button("Restart Interview"):
        for key in list(st.session_state.keys()):
            del st.session_state[key]
        st.rerun()