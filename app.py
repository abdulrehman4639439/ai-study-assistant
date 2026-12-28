import io
import json
from google import genai
from google.genai import types
from pptx import Presentation
from pydantic import BaseModel
import pymupdf
import streamlit as st

st.set_page_config(page_title="AI Study & Exam Assistant", layout="wide")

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
    "Apni slides ya CamScanner PDF upload karein aur neeche diye gaye 5 boxes"
    " par click karke tayari shuru karein."
)

MODEL_NAME = "gemini-3.5-flash-lite"


class MCQ(BaseModel):
  question: str
  options: list[str]
  correct_answer: str


class StudyMaterial(BaseModel):
  extracted_summary: str
  mcqs: list[MCQ]
  short_questions: list[str]
  long_questions: list[str]


def extract_pptx_text(file_bytes):
  prs = Presentation(io.BytesIO(file_bytes))
  text = ""
  for slide_num, slide in enumerate(prs.slides, 1):
    text += f"--- Slide {slide_num} ---\n"
    for shape in slide.shapes:
      if hasattr(shape, "text"):
        text += shape.text + "\n"
    text += "\n"
  return text


def build_payload(prompt_text):
  if st.session_state["file_type"] == "pdf":
    pdf_part = types.Part.from_bytes(
        data=st.session_state["file_bytes"], mime_type="application/pdf"
    )
    return [pdf_part, prompt_text]
  return f"Notes:\n{st.session_state['raw_text'][:25000]}\n\n{prompt_text}"


if "active_box" not in st.session_state:
  st.session_state["active_box"] = "quiz"

with st.sidebar:
  st.header("⚙️ Setup & Upload")
  api_key = st.text_input("1. Gemini API Key dalein:", type="password")
  uploaded_file = st.file_uploader(
      "2. Slides ya Notes upload karein (PDF / PPTX)", type=["pdf", "pptx"]
  )

  if uploaded_file and api_key:
    if st.button("🚀 Generate Study Material", use_container_width=True):
      with st.spinner("AI aapki file parh kar paper bana raha hai..."):
        try:
          client = genai.Client(api_key=api_key.strip())
          file_bytes = uploaded_file.getvalue()
          st.session_state["file_name"] = uploaded_file.name
          st.session_state["file_bytes"] = file_bytes
          st.session_state["file_type"] = uploaded_file.name.split(".")[-1].lower()

          prompt = (
              "Diye gaye study material ko ghaur se parhein aur students ke"
              " exam ki tayari ke liye: 1. 'extracted_summary': Is file mein"
              " likhe gaye tamam ahem topics ka saaf suthra text/summary"
              " likhein. 2. 'mcqs': 5 MCQs banayein (har MCQ ke 4 options hon"
              " aur 'correct_answer' un 4 options mein se ek se exact match"
              " kare). 3. 'short_questions': 5 Important Short Questions"
              " banayein. 4. 'long_questions': 3 Important Long Questions"
              " banayein."
          )

          if st.session_state["file_type"] == "pdf":
            doc = pymupdf.open(stream=file_bytes, filetype="pdf")
            st.session_state["raw_text"] = "\n".join(
                [page.get_text() for page in doc]
            )
          else:
            st.session_state["raw_text"] = extract_pptx_text(file_bytes)

          response = client.models.generate_content(
              model=MODEL_NAME,
              contents=build_payload(prompt),
              config=types.GenerateContentConfig(
                  response_mime_type="application/json",
                  response_schema=StudyMaterial,
              ),
          )
          parsed_data = json.loads(response.text)
          st.session_state["study_data"] = parsed_data
          if not st.session_state["raw_text"].strip():
            st.session_state["raw_text"] = parsed_data.get(
                "extracted_summary", ""
            )

          st.session_state["chat_history"] = []
          st.session_state["active_box"] = "quiz"
          st.success("✅ Tayyar hai! Ab kisi bhi box par click karein.")
        except Exception as e:
          st.error(f"Error details: {str(e)}")

if "study_data" in st.session_state:
  data = st.session_state["study_data"]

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

  if st.session_state["active_box"] == "quiz":
    st.header("📝 Interactive MCQ Quiz")
    user_answers = {}
    for i, mcq in enumerate(data["mcqs"]):
      st.markdown(f"**Q{i+1}: {mcq['question']}**")
      user_answers[i] = st.radio(
          "Jawab chunein:", mcq["options"], key=f"mcq_{i}", index=None
      )
      st.write("")

    if st.button("✅ Quiz Submit Karein"):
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
              f"Q{i+1}: Galat! Aapka jawab: '{selected}' | Sahi jawab:"
              f" '{correct}'"
          )
      st.info(
          f"### 🏆 Result: {score} / {total} (Sahi: {score} | Galat:"
          f" {total - score})"
      )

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
          client = genai.Client(api_key=api_key.strip())
          eval_prompt = (
              f"Sawal: {selected_sq}\nStudent Jawab: {sq_ans}\nIs jawab ko 5"
              " mein se marks dein aur aasan alfaz mein batayein kya sahi hai"
              " aur kya kami hai."
          )
          eval_res = client.models.generate_content(
              model=MODEL_NAME, contents=build_payload(eval_prompt)
          )
          st.markdown(eval_res.text)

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
          client = genai.Client(api_key=api_key.strip())
          eval_prompt = (
              f"Sawal: {selected_lq}\nStudent Jawab: {lq_ans}\nIs jawab ko 10"
              " mein se marks dein aur batayein kya behtari ho sakti hai."
          )
          eval_res = client.models.generate_content(
              model=MODEL_NAME, contents=build_payload(eval_prompt)
          )
          st.markdown(eval_res.text)

  elif st.session_state["active_box"] == "chat":
    st.header("💬 AI Study Chatbot")
    st.caption(
        "Upload ki gayi slides ke baray mein koi bhi sawal Roman Urdu ya English"
        " mein poochein."
    )
    for msg in st.session_state.get("chat_history", []):
      with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

    if user_q := st.chat_input("Apna sawal yahan likhein..."):
      st.session_state["chat_history"].append({"role": "user", "content": user_q})
      with st.chat_message("user"):
        st.markdown(user_q)

      with st.chat_message("assistant"):
        with st.spinner("Jawab dhoonda ja raha hai..."):
          client = genai.Client(api_key=api_key.strip())
          chat_prompt = (
              "Tum ek helpful AI tutor ho. Diye gaye notes/PDF ki bunyad par"
              " student ke sawal ka aasan jawab do. Agar student Roman Urdu"
              f" mein pooche toh Roman Urdu mein jawab do.\nSawal: {user_q}"
          )
          ans = client.models.generate_content(
              model=MODEL_NAME, contents=build_payload(chat_prompt)
          )
          st.markdown(ans.text)
          st.session_state["chat_history"].append(
              {"role": "assistant", "content": ans.text}
          )

  elif st.session_state["active_box"] == "slides":
    st.header(f"📄 Uploaded File: {st.session_state.get('file_name', 'Notes')}")
    st.text_area(
        "Slides ka mukammal text / summary:",
        st.session_state["raw_text"],
        height=450,
    )

else:
  st.info(
      "👈 Shuru karne ke liye left sidebar mein apni **Gemini API Key** dalein"
      " aur **PDF ya PPTX** slides upload karein."
  )
  cols = st.columns(5)
  labels = [
      "📝\nMCQ Quiz",
      "📌\nShort Questions",
      "📑\nLong Questions",
      "💬\nAI Chatbot",
      "📄\nUploaded Slides",
      for col, label in zip(cols, labels):
        col.button(f"{label}\n(Upload first)", disabled=True, use_container_width=True)


