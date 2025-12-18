import os
import json
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain_core.prompts import PromptTemplate
from langchain_core.runnables import RunnableLambda
from src.mcqgenator.logger import logging

# --------------------------------------------------
# Load environment variables
# --------------------------------------------------
load_dotenv()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

# --------------------------------------------------
# Load response JSON template
# --------------------------------------------------
with open("response.json", "r") as f:
    RESPONSE_JSON = json.load(f)

# --------------------------------------------------
# Initialize LLM
# --------------------------------------------------
llm = ChatOpenAI(
    temperature=0,
    model="gpt-3.5-turbo"
)
logging.info("ChatOpenAI initialized successfully")

# -------------------------
# Quiz Generator Prompt
# -------------------------
quiz_template = """
Text:
{text}

You are an expert MCQ maker.
Create {number} MCQs for {subject} level students.
Each MCQ must have 4 options and one correct answer.
Tone: {tone}

Return ONLY valid JSON in this format:
{response_json}
"""

quiz_generator_prompt = PromptTemplate(
    input_variables=["text", "number", "subject", "tone", "response_json"],
    template=quiz_template
)
quiz_chain = quiz_generator_prompt | llm

# -------------------------
# Improve Quiz Prompt
# -------------------------
improve_template = """
You are an expert English writer and grammarian.

Improve the quality of the following MCQs without changing their meaning.
If too easy, increase complexity. Otherwise keep as is.

Quiz:
{quiz}

Return ONLY valid JSON in this format:
{response_json}
"""

improve_quiz_prompt = PromptTemplate(
    input_variables=["quiz", "response_json"],
    template=improve_template
)
improve_quiz_chain = improve_quiz_prompt | llm

# -------------------------
# Chain Adapter
# -------------------------
# Pass both quiz and RESPONSE_JSON to the next chain
to_quiz = RunnableLambda(lambda x: {"quiz": x.content, "response_json": RESPONSE_JSON})

# -------------------------
# Full Sequential Chain
# -------------------------
full_chain = quiz_chain | to_quiz | improve_quiz_chain
logging.info("MCQGenerator full_chain initialized successfully")
