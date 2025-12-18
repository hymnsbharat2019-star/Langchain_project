import json
import PyPDF2

def read_file(file):
    """
    Reads PDF or TXT file and returns text content.
    """
    if hasattr(file, "read"):
        filename = getattr(file, "name", "")
        if filename.lower().endswith(".pdf"):
            reader = PyPDF2.PdfReader(file)
            text = ""
            for page in reader.pages:
                text += page.extract_text() + "\n"
            return text
        else:
            return file.read().decode("utf-8")
    else:
        # fallback if file path is given
        with open(file, "r", encoding="utf-8") as f:
            return f.read()

def get_table_data(quiz_json: str):
    """
    Converts MCQ JSON into table-friendly format
    """
    try:
        quiz_dict = json.loads(quiz_json)
        table_data = []

        for q_no, q_data in quiz_dict.items():
            table_data.append({
                "Question No": q_no,
                "Question": q_data.get("question", ""),
                "Option A": q_data.get("options", {}).get("A", ""),
                "Option B": q_data.get("options", {}).get("B", ""),
                "Option C": q_data.get("options", {}).get("C", ""),
                "Option D": q_data.get("options", {}).get("D", ""),
                "Answer": q_data.get("answer", ""),
                "Explanation": q_data.get("explanation", "")
            })

        return table_data

    except Exception as e:
        print("Error parsing MCQs:", e)
        return None
