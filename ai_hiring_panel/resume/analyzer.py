"""Resume analyzer — uses the LLM to extract structured information from resume text."""
import json
import re
from llm.groq_client import chat_completion

ANALYSIS_PROMPT = """You are an expert resume parser. Extract ALL information from the resume text below and return it as a valid JSON object with EXACTLY these keys. Do not skip any field — use empty string or empty list if not found.

{{
  "name": "full name of the candidate",
  "email": "email address or empty string",
  "phone": "phone number or empty string",
  "linkedin": "linkedin profile URL or username or empty string",
  "github": "github profile URL or username or empty string",
  "location": "city and country or empty string",
  "job_role": "most recent or target job role / designation",
  "experience_years": <total years of work experience as a float, 0.0 if fresher>,
  "education": [
    {{
      "degree": "degree name e.g. B.Tech in Computer Science",
      "institution": "college or university name",
      "year": "graduation year or duration e.g. 2023-2027",
      "grade": "CGPA or percentage or empty string"
    }}
  ],
  "skills": {{
    "languages": ["Python", "Java", ...],
    "frameworks": ["FastAPI", "React", ...],
    "databases": ["MySQL", "MongoDB", ...],
    "tools": ["Git", "Docker", ...],
    "other": ["any other skills not covered above"]
  }},
  "projects": [
    {{
      "name": "project name",
      "description": "1-2 sentence description of what it does",
      "tech_stack": ["tech1", "tech2"],
      "link": "github or live link or empty string"
    }}
  ],
  "experience": [
    {{
      "company": "company name",
      "role": "job title",
      "duration": "e.g. Jun 2023 - Aug 2023",
      "description": "brief description of responsibilities"
    }}
  ],
  "achievements": ["achievement1", "achievement2"],
  "certifications": ["certification1", "certification2"],
  "summary": "3-4 sentence professional summary covering background, skills, projects and goals"
}}

Resume text:
---
{resume_text}
---

IMPORTANT: Respond ONLY with the raw JSON object. No explanation, no markdown fences, no extra text."""


def analyze_resume(resume_text: str) -> dict:
    """
    Call the LLM to extract fully structured candidate info from raw resume text.

    Returns:
        A rich dict with all candidate sections parsed category-wise.
    """
    prompt = ANALYSIS_PROMPT.format(resume_text=resume_text[:8000])
    response = chat_completion(
        messages=[{"role": "user", "content": prompt}],
        temperature=0.1,
        max_tokens=2000,
    )

    # Strip any accidental markdown fences
    cleaned = re.sub(r"```(?:json)?|```", "", response).strip()

    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        # Return raw response in summary so we can debug
        data = _fallback(resume_text)
        data["summary"] = f"[PARSE ERROR] Raw LLM response: {cleaned[:500]}"

    # Normalise types
    data["experience_years"] = float(data.get("experience_years") or 0)

    # Flatten skills to a list for backward compatibility with agents/DB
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
