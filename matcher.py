"""AI Job Matcher — matching + skill-gap logic (pure Python, no API key).

V1 is deliberately simple and explainable: it normalises skills,
expands a small synonym map, then scores each job on the share of its
required skills the candidate already has. No external AI service or
API key is needed.
"""

import json
import re
from pathlib import Path

SYNONYMS = {
    "python": {"python", "py"},
    "sql": {"sql", "mysql", "postgresql", "postgres"},
    "streamlit": {"streamlit"},
    "git": {"git", "github", "gitlab"},
    "github": {"github", "git"},
    "excel": {"excel", "tableur", "excel avance", "excel avance (tableaux croises dynamiques, graphiques)"},
    "francais": {"français", "francais", "french"},
    "anglais": {"anglais", "english"},
    "communication": {"communication", "relation client", "accueil", "accueil et conseil", "service client", "relation clientele"},
    "api rest": {"api rest", "api", "rest"},
    "html/css": {"html/css", "html", "css"},
    "javascript": {"javascript", "js"},
    "power bi": {"power bi", "powerbi"},
    "crm": {"crm", "salesforce", "hubspot"},
    "tests": {"tests", "testing", "pytest"},
}

LEARNING_RESOURCES = {
    "python": ("Python — tutoriel officiel", "https://docs.python.org/3/tutorial/"),
    "sql": ("SQL — SQLBolt (gratuit, interactif)", "https://sqlbolt.com/"),
    "api rest": ("API REST — MDN Web Docs", "https://developer.mozilla.org/fr/docs/Web/HTTP"),
    "tests": ("Tests Python — pytest, guide officiel", "https://docs.pytest.org/"),
    "power bi": ("Power BI — Microsoft Learn", "https://learn.microsoft.com/power-bi/"),
    "javascript": ("JavaScript — MDN Web Docs", "https://developer.mozilla.org/fr/docs/Web/JavaScript"),
    "html/css": ("HTML / CSS — MDN Web Docs", "https://developer.mozilla.org/fr/docs/Web/HTML"),
    "crm": ("CRM — HubSpot Academy (gratuit)", "https://academy.hubspot.com/"),
    "streamlit": ("Streamlit — documentation officielle", "https://docs.streamlit.io/"),
    "git": ("Git — documentation officielle", "https://git-scm.com/doc"),
    "excel": ("Excel — Microsoft Support", "https://support.microsoft.com/excel"),
    "anglais": ("Anglais — British Council, LearnEnglish", "https://learnenglish.britishcouncil.org/"),
}


def normalise(skill: str) -> str:
    """Lower-case, strip accents, collapse spaces — 'Français' -> 'francais'."""
    skill = skill.strip().lower()
    replacements = {"é": "e", "è": "e", "ê": "e", "à": "a", "ç": "c", "î": "i"}
    for old, new in replacements.items():
        skill = skill.replace(old, new)
    return re.sub(r"\s+", " ", skill)


def canonical(skill: str) -> str:
    """Map a skill to its canonical key via the synonym map."""
    norm = normalise(skill)
    for key, variants in SYNONYMS.items():
        if norm == key or norm in {normalise(v) for v in variants}:
            return key
    return norm


def match_jobs(profile_skills, jobs):
    """Return jobs ranked by match %, each with matched / missing skills."""
    have = {canonical(s) for s in profile_skills}
    ranked = []
    for job in jobs:
        required = [canonical(s) for s in job["required_skills"]]
        matched = [s for s in job["required_skills"] if canonical(s) in have]
        missing = [s for s in job["required_skills"] if canonical(s) not in have]
        score = round(100 * len(matched) / len(required)) if required else 0
        ranked.append({**job, "score": score, "matched": matched, "missing": missing})
    return sorted(ranked, key=lambda j: (-j["score"], j["title"]))


def skill_gap(top_job):
    """For one job, return (missing skills, learning resources for each)."""
    gap = []
    for skill in top_job["missing"]:
        key = canonical(skill)
        resource = LEARNING_RESOURCES.get(key)
        gap.append({"skill": skill, "resource": resource})
    return gap


def load_jobs(path=None):
    path = Path(path or Path(__file__).parent / "data" / "jobs.json")
    return json.loads(path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    profile = json.loads(
        (Path(__file__).parent / "data" / "sample_profile.json").read_text(encoding="utf-8")
    )
    for job in match_jobs(profile["skills"], load_jobs())[:3]:
        print(f"{job['score']}% — {job['title']} ({job['company']}, {job['location']})")
        print(f"  ✓ {', '.join(job['matched']) or '—'}")
        print(f"  ✗ manquant: {', '.join(job['missing']) or 'aucun'}")
