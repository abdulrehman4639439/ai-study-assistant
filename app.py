import json
from google import genai
from google.genai import types
from pptx import Presentation
from pydantic import BaseModel
import pymupdf
import streamlit as st

# Page setup
st.set_page_config(page_title="AI Study & Exam Assistant", layout="wide")

# Custom CSS for clean 5-box card styling
st.markdown(
    """
<style>
div.stButton > button {
    height: 110px;
    font-size: 16px;
    font-weight: bold;
    border-radius: 12px;
    border: 2px solid #4F8BF9;
    background-color: #1E2129;
    color: white;
    transition: 0.3s;
}
div.stButton > button:hover {
    background-color: #4F8BF9;
    color: white;
    border-color: #ffffff;
}
</style>
""",
    unsafe_allow_html=True,
)

st.title("🎓 AI Study Assistant")
st.caption(
    "Apni slides upload karein aur neeche diye gaye 5 boxes par click karke tayari shuru karein."
)


# Data structure for AI response
class MCQ(BaseModel):
    question: str
    options: list[str]
    correct_answer: str


class StudyMaterial(BaseModel):
    mcqs: list[MCQ]
    short_questions: list[str]
    long_questions: list[str]


# Function to read PDF or PPTX slides
def extract_text(uploaded_file):
    text = ""
    if uploaded_file.name.endswith(".pdf"):
        doc = pymupdf.open(stream=uploaded_file.read(), filetype="pdf")
        for page_num, page in enumerate(doc, 1):
            text += f"--- Page {page_num} ---\n" + page.get_text() + "\n\n"
    elif uploaded_file.name.endswith(".pptx"):
        prs = Presentation(uploaded_file)
        for slide_num, slide in enumerate(prs.slides, 1):
            text += f"--- Slide {slide_num} ---\n"
            for shape in slide.shapes:
                if hasattr(shape, "text"):
                    text += shape.text + "\n"
            text += "\n"
    return text


# Track active box
if "active_box" not in st.session_state:
    st.session_state["active_box"] = "quiz"

# Sidebar: API Key & File Upload
with st.sidebar:
    st.header("⚙️ Setup & Upload")
    api_key = st.text_input("1. Gemini API Key dalein:", type="password")
    uploaded_file = st.file_uploader(
        "2. Slides ya Notes upload karein (PDF / PPTX)", type=["pdf", "pptx"]
    )

    if uploaded_file and api_key:
        if st.button("🚀 Generate Study Material", use_container_width=True):
            with st.spinner("AI aapki slides parh kar paper bana raha hai..."):
                raw_text = extract_text(uploaded_file)
                st.session_state["doc_text"] = raw_text
                st.session_state["file_name"] = uploaded_file.name

                client = genai.Client(api_key=api_key)
                prompt = f"""
                Neeche diye gaye study material ko parhein aur students ke exam ki tayari ke liye:
                1. 5 MCQs banayein (har MCQ ke 4 options hon aur 'correct_answer' bilkul un 4 options mein se ek se exact match kare).
                2. 5 Important Short Questions banayein.
                3. 3 Important Long Questions banayein.

                Study Material:
                {raw_text[:25000]}
                """

                response = client.models.generate_content(
                    model="gemini-2.5-flash",
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=StudyMaterial,
                    ),
                )
                st.session_state["study_data"] = json.loads(response.text)
                st.session_state["chat_history"] = []
                st.session_state["active_box"] = "quiz"
                st.success("✅ Tayyar hai! Ab kisi bhi box par click karein.")

# Main Dashboard with 5 Clickable Boxes
if "study_data" in st.session_state:
    data = st.session_state["study_data"]

    # 5 Boxes Row
    b1, b2, b3, b4, b5 = st.columns(5)
    with b1:
        if st.button("📝\nMCQ Quiz\n(Test & Score)", use_container_width=True):
            st.session_state["active_box"] = "quiz"
    with b2:
        if st.button("📌\nShort Questions\n(Important)", use_container_width=True):
            st.session_state["active_box"] = "short"
    with b3:
        if st.button("📑\nLong Questions\n(Detailed)", use_container_width=True):
            st.session_state["active_box"] = "long"
    with b4:
        if st.button("💬\nAI Chatbot\n(Ask Anything)", use_container_width=True):
            st.session_state["active_box"] = "chat"
    with b5:
        if st.button("📄\nUploaded Slides\n(Read Notes)", use_container_width=True):
            st.session_state["active_box"] = "slides"

    st.write("---")

    # --- BOX 1: MCQ QUIZ ---
    if st.session_state["active_box"] == "quiz":
        st.header("📝 Interactive MCQ Quiz")
        user_answers = {}

        for i, mcq in enumerate(data["mcqs"]):
            st.markdown(f"**Q{i+1}: {mcq['question']}**")
            user_answers[i] = st.radio(
                "Jawab chunein:", mcq["options"], key=f"mcq_{i}", index=None
            )
            st.write("")

        if st.button("✅ Quiz Submit Karein", use_container_width=False):
            score = 0
            total = len(data["mcqs"])

            for i, mcq in enumerate(data["mcqs"]):
                selected = user_answers[i]
                correct = mcq["correct_answer"]

                if selected == correct:
                    score += 1
                    st.success(f"Q{i+1}: Sahi Jawab! ({correct})")
                else:
                    st.error(
                        f"Q{i+1}: Galat! Aapka jawab: '{selected}' | Sahi jawab: '{correct}'"
                    )

            st.info(
                f"### 🏆 Result: {score} / {total} (Sahi: {score} | Galat: {total - score})"
            )

    # --- BOX 2: SHORT QUESTIONS ---
    elif st.session_state["active_box"] == "short":
        st.header("📌 Important Short Questions")
        for i, q in enumerate(data["short_questions"], 1):
            st.info(f"**Q{i}:** {q}")

        st.write("---")
        st.subheader("🤖 Apna Short Answer Check Karwayein")
        selected_sq = st.selectbox(
            "Sawal chunein:", data["short_questions"], key="sq_select"
        )
        sq_ans = st.text_area("Apna jawab likhein:", key="sq_ans")
        if st.button("📊 Short Answer Check Karein"):
            if sq_ans.strip():
                with st.spinner("AI check kar raha hai..."):
                    client = genai.Client(api_key=api_key)
                    eval_res = client.models.generate_content(
                        model="gemini-2.5-flash",
                        contents=f"Notes: {st.session_state['doc_text'][:20000]}\nSawal: {selected_sq}\nStudent Jawab: {sq_ans}\nIs jawab ko 5 mein se marks dein aur aasan alfaz mein batayein kya sahi hai aur kya kami hai.",
                    )
                    st.markdown(eval_res.text)

    # --- BOX 3: LONG QUESTIONS ---
    elif st.session_state["active_box"] == "long":
        st.header("📑 Important Long Questions")
        for i, q in enumerate(data["long_questions"], 1):
            st.warning(f"**Q{i}:** {q}")

        st.write("---")
        st.subheader("🤖 Apna Long Answer Check Karwayein")
        selected_lq = st.selectbox(
            "Sawal chunein:", data["long_questions"], key="lq_select"
        )
        lq_ans = st.text_area(
            "Apna tafseeli jawab likhein:", height=150, key="lq_ans"
        )
        if st.button("📊 Long Answer Check Karein"):
            if lq_ans.strip():
                with st.spinner("AI check kar raha hai..."):
                    client = genai.Client(api_key=api_key)
                    eval_res = client.models.generate_content(
                        model="gemini-2.5-flash",
                        contents=f"Notes: {st.session_state['doc_text'][:20000]}\nSawal: {selected_lq}\nStudent Jawab: {lq_ans}\nIs jawab ko 10 mein se marks dein aur batayein kya behtari ho sakti hai.",
                    )
                    st.markdown(eval_res.text)

    # --- BOX 4: AI CHATBOT ---
    elif st.session_state["active_box"] == "chat":
        st.header("💬 AI Study Chatbot")
        st.caption(
            "Upload ki gayi slides ke baray mein koi bhi sawal Roman Urdu ya English mein poochein."
        )

        for msg in st.session_state.get("chat_history", []):
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])

        if user_q := st.chat_input("Apna sawal yahan likhein..."):
            st.session_state["chat_history"].append(
                {"role": "user", "content": user_q}
            )
            with st.chat_message("user"):
                st.markdown(user_q)

            with st.chat_message("assistant"):
                with st.spinner("Jawab dhoonda ja raha hai..."):
                    client = genai.Client(api_key=api_key)
                    chat_prompt = f"""
                    Tum ek helpful AI tutor ho. Diye gaye notes ki bunyad par student ke sawal ka aasan jawab do. Agar student Roman Urdu mein pooche toh Roman Urdu mein jawab do.
                    Notes: {st.session_state['doc_text'][:25000]}
                    Sawal: {user_q}
                    """
                    ans = client.models.generate_content(
                        model="gemini-2.5-flash", contents=chat_prompt
                    )
                    st.markdown(ans.text)
                    st.session_state["chat_history"].append(
                        {"role": "assistant", "content": ans.text}
                    )

    # --- BOX 5: UPLOADED SLIDES VIEWER ---
    elif st.session_state["active_box"] == "slides":
        st.header(
            f"📄 Uploaded File: {st.session_state.get('file_name', 'Notes')}"
        )
        st.text_area(
            "Slides ka mukammal text:",
            st.session_state["doc_text"],
            height=450,
        )

else:
    # Preview of the 5 boxes before uploading
    st.info(
