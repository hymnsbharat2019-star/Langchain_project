import json
import ast
import re
import pandas as pd
import streamlit as st
import traceback
from io import BytesIO

from src.mcqgenator.MCQGenator import full_chain
from src.mcqgenator.utils import read_file, get_table_data

def extract_json_from_text(text: str) -> dict:
    """
    Extracts JSON from text that might contain markdown code blocks or extra text.
    """
    # Remove markdown code blocks if present
    text = re.sub(r'```json\s*', '', text)
    text = re.sub(r'```\s*', '', text)
    
    # Try to find JSON object boundaries
    # Look for first { and last }
    start_idx = text.find('{')
    end_idx = text.rfind('}')
    
    if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
        json_str = text[start_idx:end_idx + 1]
    else:
        json_str = text.strip()
    
    # Try parsing as JSON
    try:
        return json.loads(json_str)
    except json.JSONDecodeError:
        # Try with ast.literal_eval as fallback
        try:
            return ast.literal_eval(json_str)
        except (ValueError, SyntaxError):
            # Last resort: try to fix common JSON issues
            # Remove trailing commas before }
            json_str = re.sub(r',\s*}', '}', json_str)
            json_str = re.sub(r',\s*]', ']', json_str)
            try:
                return json.loads(json_str)
            except json.JSONDecodeError:
                raise ValueError(f"Could not parse JSON from output: {text[:500]}")

# --------------------------------------------------
# Session State
# --------------------------------------------------
if "quiz_dict" not in st.session_state:
    st.session_state.quiz_dict = None
if "quiz_mode" not in st.session_state:
    st.session_state.quiz_mode = "quiz"  # Always quiz mode
if "quiz_answers" not in st.session_state:
    st.session_state.quiz_answers = {}
if "quiz_submitted" not in st.session_state:
    st.session_state.quiz_submitted = False
if "review_mode" not in st.session_state:
    st.session_state.review_mode = False
if "corrected_answers" not in st.session_state:
    st.session_state.corrected_answers = {}
if "incorrect_answers_list" not in st.session_state:
    st.session_state.incorrect_answers_list = []

# --------------------------------------------------
# Load response format
# --------------------------------------------------
with open("response.json") as f:
    RESPONSE_JSON = json.load(f)

# --------------------------------------------------
# Streamlit Setup
# --------------------------------------------------
st.set_page_config(page_title="MCQ Generator", layout="wide")
st.title("📘 MCQ Generator using LangChain")

# --------------------------------------------------
# User Input Form
# --------------------------------------------------
with st.form("mcq_form"):
    uploaded_file = st.file_uploader("Upload PDF or TXT", type=["pdf", "txt"])
    number = st.number_input("Number of MCQs", 1, 50, 5)
    subject = st.text_input("Subject (e.g., History, Python, Geography)")
    tone = st.selectbox("Difficulty Level", ["simple", "formal", "humorous", "advanced"])
    submit = st.form_submit_button("Generate MCQs")

# --------------------------------------------------
# Run MCQ Generator
# --------------------------------------------------
if submit and uploaded_file and subject.strip():
    try:
        st.session_state.quiz_dict = None

        # Read text
        text = read_file(uploaded_file)

        st.subheader("📄 Text Preview")
        st.text(text[:500] + ("..." if len(text) > 500 else ""))

        # 🔥 INVOKE CHAIN (NO CALLBACK)
        response = full_chain.invoke({
            "text": text,
            "number": number,
            "subject": subject,
            "tone": tone,
            "response_json": RESPONSE_JSON
        })

        raw_output = response.content if hasattr(response, "content") else str(response)

        # --------------------------------------------------
        # SAFE JSON PARSING
        # --------------------------------------------------
        try:
            quiz_dict = extract_json_from_text(raw_output)
        except (json.JSONDecodeError, ValueError, SyntaxError) as e:
            st.error(f"❌ Failed to parse JSON from LLM output")
            st.text("Raw output:")
            st.text(raw_output[:2000])  # Show first 2000 chars
            st.text(f"\nError: {str(e)}")
            st.stop()

        st.session_state.quiz_dict = quiz_dict
        quiz_json = json.dumps(quiz_dict, indent=4)

        table = get_table_data(quiz_json)

        if not table:
            st.error("❌ Failed to parse MCQs")
            st.text(raw_output)
            st.stop()

        df = pd.DataFrame(table)
        df.index += 1
        
        # Rename columns for easier access
        df = df.rename(columns={
            'Option A': 'A',
            'Option B': 'B',
            'Option C': 'C',
            'Option D': 'D'
        })

        st.success("✅ MCQs Generated Successfully")
        
        # Reset quiz state when new MCQs are generated
        st.session_state.quiz_answers = {}
        st.session_state.quiz_submitted = False
        st.session_state.review_mode = False
        st.session_state.corrected_answers = {}
        st.session_state.incorrect_answers_list = []
        st.session_state.quiz_mode = "quiz"  # Always set to quiz mode

        # --------------------------------------------------
        # Downloads
        # --------------------------------------------------
        st.subheader("⬇️ Download MCQs")

        st.download_button(
            "Download CSV",
            df.to_csv(index=False).encode("utf-8"),
            file_name=f"MCQs_{subject}.csv",
            mime="text/csv"
        )

        excel_buffer = BytesIO()
        df.to_excel(excel_buffer, index=False)
        st.download_button(
            "Download Excel",
            excel_buffer,
            file_name=f"MCQs_{subject}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )

        st.download_button(
            "Download JSON",
            quiz_json,
            file_name=f"MCQs_{subject}.json",
            mime="application/json"
        )

    except Exception:
        st.error("❌ Full Error Below")
        st.text(traceback.format_exc())

elif submit and not subject.strip():
    st.error("⚠️ Please enter a subject")

# --------------------------------------------------
# Quiz/Exam Mode - Show whenever quiz_dict exists
# --------------------------------------------------
if st.session_state.quiz_dict:
    st.markdown("---")
    st.subheader("🧠 Quiz/Exam Mode")
    st.info("📝 Answer all questions below. Click 'Submit Quiz' when you're done to see your results.")
    st.markdown("---")
    
    # Initialize answers if not present
    if not st.session_state.quiz_answers:
        for q_no in st.session_state.quiz_dict.keys():
            st.session_state.quiz_answers[q_no] = None
    
    # Display questions
    for q_no, q in st.session_state.quiz_dict.items():
        st.markdown(f"### Q{q_no}. {q['question']}")
        
        # Get user answer
        options_list = list(q["options"].keys())
        saved_answer = st.session_state.quiz_answers.get(q_no)
        
        # Determine index for radio button
        if saved_answer and saved_answer in options_list:
            default_index = options_list.index(saved_answer)
        else:
            default_index = None
        
        user_ans = st.radio(
            "Select your answer:",
            options=options_list,
            format_func=lambda x: f"{x}. {q['options'][x]}",
            key=f"quiz_q_{q_no}",
            index=default_index
        )
        
        # Store answer in session state immediately
        if user_ans:
            st.session_state.quiz_answers[q_no] = user_ans
        
        # Show feedback only after submission
        if st.session_state.quiz_submitted:
            correct_answer = q["answer"]
            submitted_answer = st.session_state.quiz_answers.get(q_no)
            if submitted_answer == correct_answer:
                st.success(f"✅ Correct! Answer: {correct_answer}")
            else:
                st.error(f"❌ Incorrect. Your answer: {submitted_answer} | Correct answer: {correct_answer}")
            st.info(f"📘 Explanation: {q.get('explanation', 'No explanation provided.')}")
        
        st.divider()
    
    # Submit button
    if not st.session_state.quiz_submitted:
        col1, col2, col3 = st.columns([1, 1, 1])
        with col2:
            if st.button("📤 Submit Quiz", type="primary", use_container_width=True, key="submit_quiz_btn"):
                # Check if all questions are answered
                unanswered = [q_no for q_no in st.session_state.quiz_dict.keys() 
                             if st.session_state.quiz_answers.get(q_no) is None]
                
                if unanswered:
                    st.warning(f"⚠️ Please answer all questions. {len(unanswered)} question(s) remaining.")
                else:
                    st.session_state.quiz_submitted = True
                    st.rerun()
    
    # Show results after submission
    if st.session_state.quiz_submitted:
        st.markdown("---")
        st.subheader("📊 Quiz Results")
        
        # Calculate score
        score = 0
        total = len(st.session_state.quiz_dict)
        correct_answers = []
        incorrect_answers = []
        
        for q_no, q in st.session_state.quiz_dict.items():
            user_ans = st.session_state.quiz_answers.get(q_no)
            correct_ans = q["answer"]
            
            if user_ans == correct_ans:
                score += 1
                correct_answers.append(q_no)
            else:
                incorrect_answers.append(q_no)
        
        # Store incorrect answers in session state for review mode
        st.session_state.incorrect_answers_list = incorrect_answers
        
        # Display score
        percentage = (score / total) * 100
        
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Score", f"{score}/{total}")
        with col2:
            st.metric("Percentage", f"{percentage:.1f}%")
        with col3:
            # Grade based on percentage
            if percentage >= 90:
                grade = "A+"
                grade_color = "🟢"
            elif percentage >= 80:
                grade = "A"
                grade_color = "🟢"
            elif percentage >= 70:
                grade = "B"
                grade_color = "🟡"
            elif percentage >= 60:
                grade = "C"
                grade_color = "🟡"
            else:
                grade = "F"
                grade_color = "🔴"
            st.metric("Grade", f"{grade_color} {grade}")
        
        # Progress bar
        st.progress(score / total)
        
        # Summary
        st.markdown("### 📈 Summary")
        if correct_answers:
            st.success(f"✅ Correct Answers: {len(correct_answers)} questions ({', '.join(correct_answers)})")
        if incorrect_answers:
            st.error(f"❌ Incorrect Answers: {len(incorrect_answers)} questions ({', '.join(incorrect_answers)})")
        
        # Performance message
        st.markdown("---")
        if percentage >= 90:
            st.balloons()
            st.success("🎉 Excellent work! You have a strong understanding of the material!")
        elif percentage >= 70:
            st.success("👍 Good job! You're on the right track!")
        else:
            st.warning("💪 Keep practicing! Review the explanations and try again.")
        
        # Action buttons
        col1, col2, col3 = st.columns(3)
        with col1:
            if st.button("🔄 Retake Quiz", use_container_width=True, key="retake_quiz_btn"):
                st.session_state.quiz_answers = {}
                st.session_state.quiz_submitted = False
                st.session_state.review_mode = False
                st.session_state.corrected_answers = {}
                st.session_state.incorrect_answers_list = []
                st.rerun()
        
        with col2:
            if incorrect_answers and st.button("📚 Review Wrong Answers", use_container_width=True, type="primary", key="review_wrong_btn"):
                st.session_state.review_mode = True
                st.rerun()
        
        with col3:
            if st.button("🏠 Back to Quiz", use_container_width=True, key="back_to_quiz_btn"):
                st.session_state.review_mode = False
                st.rerun()
        
        # Review Mode - Show only wrong answers for correction
        if st.session_state.review_mode and incorrect_answers:
            st.markdown("---")
            st.subheader("📚 Review Wrong Answers")
            st.info("🔍 Review the questions you got wrong. See the correct answers and explanations to improve your understanding.")
            st.markdown("---")
            
            for q_no in incorrect_answers:
                q = st.session_state.quiz_dict[q_no]
                user_ans = st.session_state.quiz_answers.get(q_no)
                correct_ans = q["answer"]
                
                st.markdown(f"### Q{q_no}. {q['question']}")
                
                # Show all options
                st.write("**Options:**")
                for opt_key, opt_value in q["options"].items():
                    if opt_key == correct_ans:
                        st.success(f"✅ {opt_key}. {opt_value} (Correct Answer)")
                    elif opt_key == user_ans:
                        st.error(f"❌ {opt_key}. {opt_value} (Your Answer)")
                    else:
                        st.write(f"{opt_key}. {opt_value}")
                
                # Show explanation
                st.markdown("---")
                st.info(f"📘 **Explanation:** {q.get('explanation', 'No explanation provided.')}")
                
                # Mark as reviewed/corrected
                if q_no not in st.session_state.corrected_answers:
                    st.session_state.corrected_answers[q_no] = {
                        "original_answer": user_ans,
                        "correct_answer": correct_ans,
                        "reviewed": True
                    }
                
                st.divider()
            
            # Summary of review
            st.markdown("---")
            st.subheader("✅ Review Complete")
            st.success(f"You have reviewed {len(incorrect_answers)} incorrect answer(s). Make sure to understand the explanations!")
            
            col1, col2 = st.columns(2)
            with col1:
                if st.button("🔙 Back to Results", use_container_width=True, key="back_to_results_btn"):
                    st.session_state.review_mode = False
                    st.rerun()
            with col2:
                if st.button("🔄 Retake Quiz", use_container_width=True, key="retake_from_review_btn"):
                    st.session_state.quiz_answers = {}
                    st.session_state.quiz_submitted = False
                    st.session_state.review_mode = False
                    st.session_state.corrected_answers = {}
                    st.session_state.incorrect_answers_list = []
                    st.rerun()
