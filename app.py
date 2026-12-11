import os
from io import BytesIO
import streamlit as st
from dotenv import load_dotenv
from groq import Groq
from pypdf import PdfReader

load_dotenv()

st.set_page_config(
    page_title="Tester Quizz Generator",
    page_icon="📝",
    layout="wide",
)


def extract_text_from_upload(uploaded_file) -> str:
    """Extract text from uploaded PDF, TXT, or MD files."""
    filename = uploaded_file.name.lower()
    raw_bytes = uploaded_file.getvalue()

    if filename.endswith(".pdf"):
        reader = PdfReader(BytesIO(raw_bytes))
        pages_text = []
        for idx, page in enumerate(reader.pages, start=1):
            text = page.extract_text() or ""
            if text.strip():
                pages_text.append(f"--- Page {idx} ---\n{text.strip()}")
        return "\n\n".join(pages_text)

    return raw_bytes.decode("utf-8", errors="replace").strip()


def build_quiz_prompt(
    source_text: str,
    topic_focus: str,
    difficulty: str,
    num_questions: int,
    question_types: list[str],
    include_answer_key: bool,
) -> str:
    """Construct a structured prompt for generating teacher-ready quizzes."""
    types_str = ", ".join(question_types) if question_types else "Multiple Choice"
    topic_line = (
        f"Specific Topic Focus: {topic_focus.strip()}"
        if topic_focus.strip()
        else "Specific Topic Focus: Cover the key concepts across the provided material."
    )
    key_instruction = (
        "At the end, include a clearly separated '## Answer Key & Explanations' section "
        "with concise explanations grounded in the source text."
        if include_answer_key
        else "Do NOT include an answer key."
    )

    # Cap context length to stay safely within token limits
    trimmed_text = source_text[:35000]

    return f"""You are an experienced educator creating a classroom quiz for teachers.
Generate a clear, accurate, and well-formatted quiz strictly grounded in the provided study material.

Quiz Parameters:
- {topic_line}
- Difficulty Level: {difficulty}
- Number of Questions: {num_questions}
- Question Types: {types_str}
- Output Format: Clean Markdown with numbered questions, clear options (A, B, C, D) for multiple choice, and blank answer lines for short answers.
- Avoid trick wording unless appropriate for {difficulty} level; ensure every question is directly supported by the text.
- {key_instruction}

Source Material:
\"\"\"
{trimmed_text}
\"\"\"
"""


def generate_quiz(
    api_key: str,
    model_name: str,
    prompt: str,
    temperature: float = 0.3,
) -> str:
    """Call Groq Chat Completions API to generate the quiz."""
    client = Groq(api_key=api_key)
    completion = client.chat.completions.create(
        model=model_name,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are Tester Quizz Generator, a reliable assessment assistant for teachers. "
                    "Produce accurate, syllabus-aligned quizzes with clean Markdown formatting."
                ),
            },
            {
                "role": "user",
                "content": prompt,
            },
        ],
        temperature=temperature,
        max_completion_tokens=4096,
    )
    return completion.choices[0].message.content or ""


def main():
    st.title("📝 Tester Quizz Generator")
    st.caption(
        "Upload a PDF or topic file, choose your quiz settings, and generate a ready-to-use classroom quiz."
    )

    env_key = os.getenv("GROQ_API_KEY", "")

    with st.sidebar:
        st.header("API & Model Settings")
        api_key = st.text_input(
            "Groq API Key",
            value=env_key,
            type="password",
            help="Enter your Groq API key or set GROQ_API_KEY in a .env file.",
        )
        model_name = st.selectbox(
            "Groq Model",
            options=["openai/gpt-oss-120b", "openai/gpt-oss-20b"],
            index=0,
            help="openai/gpt-oss-120b for higher reasoning depth; openai/gpt-oss-20b for faster generation.",
        )

        st.header("Quiz Configuration")
        topic_focus = st.text_input(
            "Specific Topic / Subtopic (Optional)",
            placeholder="e.g., Photosynthesis, TCP Handshake, Chapter 3",
        )
        difficulty = st.select_slider(
            "Difficulty Level",
            options=["Easy", "Medium", "Hard"],
            value="Medium",
        )
        num_questions = st.slider(
            "Number of Questions",
            min_value=3,
            max_value=25,
            value=10,
            step=1,
        )
        question_types = st.multiselect(
            "Question Types",
            options=["Multiple Choice", "True / False", "Short Answer", "Fill in the Blank"],
            default=["Multiple Choice", "True / False"],
        )
        include_answer_key = st.checkbox("Include Answer Key & Explanations", value=True)

    uploaded_file = st.file_uploader(
        "Upload Topic File or PDF",
        type=["pdf", "txt", "md"],
        help="Supported formats: PDF, TXT, Markdown.",
    )

    extracted_text = ""
    if uploaded_file is not None:
        with st.spinner("Extracting text from uploaded file..."):
            extracted_text = extract_text_from_upload(uploaded_file)

        if not extracted_text:
            st.error(
                "No readable text was found in this file. If it is a scanned image PDF, convert it to text/OCR first."
            )
        else:
            with st.expander("Preview Extracted Source Text", expanded=False):
                st.text_area(
                    "Extracted Content",
                    value=extracted_text[:10000],
                    height=220,
                    disabled=True,
                )
                st.caption(f"Total extracted characters: {len(extracted_text):,}")

    col_btn, _ = st.columns([1, 3])
    with col_btn:
        generate_clicked = st.button("Generate Quiz", type="primary", use_container_width=True)

    if generate_clicked:
        if not api_key:
            st.warning("Please enter your Groq API key in the sidebar.")
            return
        if not uploaded_file or not extracted_text:
            st.warning("Please upload a valid PDF, TXT, or MD file with readable text first.")
            return

        prompt = build_quiz_prompt(
            source_text=extracted_text,
            topic_focus=topic_focus,
            difficulty=difficulty,
            num_questions=num_questions,
            question_types=question_types,
            include_answer_key=include_answer_key,
        )

        with st.spinner("Generating quiz with Groq..."):
            try:
                quiz_output = generate_quiz(
                    api_key=api_key,
                    model_name=model_name,
                    prompt=prompt,
                )
                st.session_state["generated_quiz"] = quiz_output
            except Exception as exc:
                st.error(f"Error generating quiz: {exc}")
                return

    if "generated_quiz" in st.session_state and st.session_state["generated_quiz"]:
        st.divider()
        st.subheader("Generated Quiz")
        st.markdown(st.session_state["generated_quiz"])

        st.download_button(
            label="Download Quiz (.md)",
            data=st.session_state["generated_quiz"],
            file_name="tester_quizz_generator_quiz.md",
            mime="text/markdown",
        )


if __name__ == "__main__":
    main()