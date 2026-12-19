"""Scoring Agent — analyses full interview transcripts and produces a structured evaluation report."""
import json
import re
from llm.groq_client import chat_completion

# ---------------------------------------------------------------------------
# Weights for overall score calculation
# Technical interviews are more technical-heavy, HR more communication-heavy
# ---------------------------------------------------------------------------
WEIGHTS = {
    "hr":        {"technical": 0.20, "communication": 0.45, "cultural_fit": 0.35},
    "technical": {"technical": 0.55, "communication": 0.25, "cultural_fit": 0.20},
    "manager":   {"technical": 0.25, "communication": 0.35, "cultural_fit": 0.40},
}

# Score thresholds → recommendation
def _derive_recommendation(overall_score: float) -> str:
    if overall_score >= 8.5:
        return "strong_hire"
    elif overall_score >= 7.0:
        return "hire"
    elif overall_score >= 5.5:
        return "consider"
    elif overall_score >= 4.0:
        return "no_hire"
    else:
        return "strong_no_hire"


SCORING_PROMPT = """You are an expert hiring evaluator. You have just reviewed the full transcript of a {agent_type} interview with {candidate_name} for the role of {job_role}.

Interview transcript:
---
{transcript}
---

Candidate resume summary:
{resume_summary}

Based on the transcript, produce a JSON evaluation report with exactly these keys:

{{
  "communication_score": <float 0-10, evaluate clarity, articulation, confidence>,
  "technical_score": <float 0-10, evaluate depth of knowledge, problem-solving, accuracy>,
  "cultural_fit_score": <float 0-10, evaluate attitude, values, teamwork, motivation>,
  "strengths": ["strength1", "strength2", "strength3"],
  "weaknesses": ["weakness1", "weakness2"],
  "detailed_feedback": "3-5 sentences of honest, constructive feedback for the recruiter."
}}

Scoring rubric:
- 9-10: Exceptional
- 7-8: Strong
- 5-6: Average
- 3-4: Below expectations
- 0-2: Poor

Be honest and objective. Respond ONLY with the JSON object. No markdown fences."""


def score_interview(
    agent_type: str,
    candidate_name: str,
    job_role: str,
    transcript: list[dict],
    resume_summary: str,
) -> dict:
    """
    Score a completed interview session using LLM + weighted formula.

    Overall score = weighted average of technical, communication, cultural_fit
    Recommendation = derived from overall score thresholds (not LLM guess)
    """
    transcript_text = "\n".join(
        f"{m['role'].upper()}: {m['content']}" for m in transcript
    )

    prompt = SCORING_PROMPT.format(
        agent_type=agent_type,
        candidate_name=candidate_name,
        job_role=job_role,
        transcript=transcript_text[:5000],
        resume_summary=resume_summary[:500],
    )

    response = chat_completion(
        messages=[{"role": "user", "content": prompt}],
        temperature=0.1,
        max_tokens=900,
    )

    cleaned = re.sub(r"```(?:json)?|```", "", response).strip()
    json_match = re.search(r'\{.*\}', cleaned, re.DOTALL)
    if json_match:
        cleaned = json_match.group(0)

    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        data = _fallback_scores()

    # Clamp individual scores between 0 and 10
    for key in ("communication_score", "technical_score", "cultural_fit_score"):
        data[key] = max(0.0, min(10.0, float(data.get(key) or 0)))

    # Compute overall score using weighted formula
    w = WEIGHTS.get(agent_type, WEIGHTS["technical"])
    overall = (
        w["technical"]      * data["technical_score"] +
        w["communication"]  * data["communication_score"] +
        w["cultural_fit"]   * data["cultural_fit_score"]
    )
    overall = round(max(0.0, min(10.0, overall)), 2)
    data["overall_score"] = overall

    # Derive recommendation from score threshold — not LLM guess
    data["recommendation"] = _derive_recommendation(overall)

    data.setdefault("strengths", [])
    data.setdefault("weaknesses", [])
    data.setdefault("detailed_feedback", "No detailed feedback generated.")
    return data


def _fallback_scores() -> dict:
    return {
        "communication_score": 5.0,
        "technical_score": 5.0,
        "cultural_fit_score": 5.0,
        "strengths": ["Unable to parse strengths"],
        "weaknesses": ["Unable to parse weaknesses"],
        "detailed_feedback": "Scoring could not be fully parsed. Please review the transcript manually.",
    }
