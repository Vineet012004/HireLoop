"""Resume analyzer — uses the LLM to extract structured information from resume text."""
import json
import re
from llm.groq_client import chat_completion

ANALYSIS_PROMPT = """You are an expert resume parser. Extract ALL information from the resume text below and return it as a valid JSON object with EXACTLY these keys. Do not skip any field — use empty string or empty list if not found.

Return this JSON structure:
{
  "name": "full name of the candidate",
  "email": "email address or empty string",
  "phone": "phone number or empty string",
  "linkedin": "linkedin profile URL or username or empty string",
  "github": "github profile URL or username or empty string",
  "location": "city and country or empty string",
  "job_role": "most recent or target job role",
  "experience_years": 0.0,
  "education": [
    {
      "degree": "degree name e.g. B.Tech in Computer Science",
      "institution": "college or university name",
      "year": "graduation year or duration",
      "grade": "CGPA or percentage or empty string"
    }
  ],
  "skills": {
    "languages": ["Python", "Java"],
    "frameworks": ["FastAPI", "React"],
    "databases": ["MySQL", "MongoDB"],
    "tools": ["Git", "Docker"],
    "other": []
  },
  "projects": [
    {
      "name": "project name",
      "description": "1-2 sentence description",
      "tech_stack": ["tech1", "tech2"],
      "link": "github or live link or empty string"
    }
  ],
  "experience": [
    {
      "company": "company name",
      "role": "job title",
      "duration": "e.g. Jun 2023 - Aug 2023",
      "description": "brief description"
    }
  ],
  "achievements": ["achievement1"],
  "certifications": ["certification1"],
  "summary": "3-4 sentence professional summary"
}

Resume text:
---
RESUME_TEXT_PLACEHOLDER
---

Respond ONLY with the raw JSON. No explanation, no markdown, no code fences."""


def analyze_resume(resume_text: str) -> dict:
    """
    Call the LLM to extract fully structured candidate info from raw resume text.
    """
    # Use placeholder replacement instead of .format() to avoid {{ }} escaping issues
    prompt = ANALYSIS_PROMPT.replace("RESUME_TEXT_PLACEHOLDER", resume_text[:8000])

    response = chat_completion(
        messages=[{"role": "user", "content": prompt}],
        temperature=0.1,
        max_tokens=2000,
    )

    # Strip markdown fences aggressively
    cleaned = response.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    cleaned = cleaned.strip()

    # Find the JSON object in the response (in case there's extra text)
    json_match = re.search(r'\{.*\}', cleaned, re.DOTALL)
    if json_match:
        cleaned = json_match.group(0)

    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        data = _fallback(resume_text)

    # Normalise types
    data["experience_years"] = float(data.get("experience_years") or 0)

    # Flatten skills to a list for DB and agent compatibility
    skills_raw = data.get("skills", {})
    if isinstance(skills_raw, dict):
        flat_skills = []
        for v in skills_raw.values():
            if isinstance(v, list):
                flat_skills.extend(v)
        data["skills_flat"] = flat_skills
    elif isinstance(skills_raw, list):
        data["skills_flat"] = skills_raw
        data["skills"] = {"other": skills_raw}
    else:
        data["skills_flat"] = []
        data["skills"] = {}

    data.setdefault("projects", [])
    data.setdefault("experience", [])
    data.setdefault("education", [])
    data.setdefault("achievements", [])
    data.setdefault("certifications", [])
    data.setdefault("phone", "")
    data.setdefault("linkedin", "")
    data.setdefault("github", "")
    data.setdefault("location", "")

    return data


def _fallback(resume_text: str) -> dict:
    return {
        "name": "Unknown",
        "email": "",
        "phone": "",
        "linkedin": "",
        "github": "",
        "location": "",
        "job_role": "Unknown",
        "experience_years": 0.0,
        "education": [],
        "skills": {},
        "skills_flat": [],
        "projects": [],
        "experience": [],
        "achievements": [],
        "certifications": [],
        "summary": resume_text[:300],
    }
