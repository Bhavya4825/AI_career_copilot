
from google import genai
from dotenv import load_dotenv
import json
import os

# Load environment variables from .env
load_dotenv()

# Initialize Gemini client
client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY")
)


def analyze_resume(resume_text, user_goal):

    prompt = f"""
You are a senior software engineer and hiring manager.

Evaluate the resume based on the user's goal.

User goal: "{user_goal}"

STRICT RULES:
- Extract only relevant skills for this goal.
- REMOVE irrelevant tools (Excel for backend, etc.).
- Identify real skill gaps.
- Generate a detailed, actionable learning roadmap for EVERY missing skill.
- The roadmap MUST NOT be empty if missing_skills contains any items.
- Divide the roadmap into logical weeks.
- Include the skill to learn, topics to cover, practical tasks, and a small project or exercise.
- Make the roadmap specific to the user's target job role.
- If no skills are missing, return an empty roadmap.
- Make the output DIFFERENT based on the user's goal.
- Do not invent skills that are not present in the resume.
- Keep the roadmap practical and beginner-friendly.
- Generate relevant interview questions for the target role.

Return only valid JSON in this exact structure:
{{
    "skills": [],
    "missing_skills": [],
    "roadmap": [],
    "interview_questions": []
}}

Resume:
{resume_text}
"""

    try:
        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt,
            config={
                "temperature": 0.3,
                "response_mime_type": "application/json"
            }
        )

        content = response.text

        result = json.loads(content)

        return result

    except Exception as e:

        return {
            "skills": [],
            "missing_skills": [],
            "roadmap": [],
            "interview_questions": [],
            "error": str(e)
        }
