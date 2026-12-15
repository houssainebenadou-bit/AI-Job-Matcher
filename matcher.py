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


# ---------------------------------------------------------------------------
# V2 — analyse d'une offre réelle collée par l'utilisateur.
#
# Un catalogue de compétences fréquentes dans les offres marocaines
# (informatique, gestion, commerce, administratif, langues...). Chaque
# compétence a ses variantes d'écriture ; extract_skills() cherche ces
# variantes dans un texte libre (CV ou description d'offre) avec des
# frontières de mots, après normalisation des accents.
# ---------------------------------------------------------------------------

SKILL_CATALOG = {
    # Informatique / data
    "python": {"python"},
    "sql": {"sql", "mysql", "postgresql", "postgres", "sql server"},
    "javascript": {"javascript", "js"},
    "html/css": {"html", "css", "html/css"},
    "php": {"php", "laravel", "symfony", "wordpress"},
    "java": {"java"},
    "c": {"langage c", "programmation en c"},
    "c++": {"c++"},
    "react": {"react", "reactjs"},
    "node.js": {"node.js", "nodejs", "node"},
    "flask": {"flask"},
    "django": {"django"},
    "streamlit": {"streamlit"},
    "git": {"git", "github", "gitlab"},
    "api rest": {"api rest", "rest api", "api"},
    "tests": {"tests unitaires", "pytest", "testing"},
    "linux": {"linux", "ubuntu", "debian"},
    "windows": {"windows"},
    "reseaux": {"reseaux", "reseau informatique", "tcp/ip", "cisco"},
    "support technique": {"support technique", "assistance technique", "helpdesk", "hotline"},
    "maintenance informatique": {"maintenance informatique", "maintenance materiel"},
    "securite informatique": {"securite informatique", "cybersecurite"},
    "power bi": {"power bi", "powerbi"},
    "tableau": {"tableau software", "tableau desktop"},
    "pandas": {"pandas"},
    "machine learning": {"machine learning", "apprentissage automatique", "ml"},
    "analyse de donnees": {"analyse de donnees", "data analysis", "analyse des donnees"},
    # Bureautique / gestion
    "excel": {"excel", "tableur", "tableaux croises dynamiques", "tcd"},
    "word": {"word", "microsoft word"},
    "powerpoint": {"powerpoint"},
    "outlook": {"outlook"},
    "google sheets": {"google sheets"},
    "comptabilite": {"comptabilite", "comptable", "ecritures comptables"},
    "paie": {"paie", "bulletins de paie", "gestion de la paie"},
    "cnss": {"cnss", "declarations sociales", "damancom"},
    "sage": {"sage", "sage 100", "sage paie"},
    "facturation": {"facturation", "factures"},
    "gestion de stock": {"gestion de stock", "gestion des stocks", "inventaire"},
    "logistique": {"logistique", "supply chain", "approvisionnement"},
    "achats": {"achats", "gestion des achats"},
    "ressources humaines": {"ressources humaines", "rh", "gestion du personnel"},
    "recrutement": {"recrutement", "sourcing"},
    "gestion de projet": {"gestion de projet", "management de projet", "pilotage de projet"},
    "saisie de donnees": {"saisie de donnees", "saisie", "data entry"},
    "archivage": {"archivage", "classement"},
    "crm": {"crm", "salesforce", "hubspot"},
    "erp": {"erp", "sap", "odoo"},
    # Commerce / relation client
    "vente": {"vente", "ventes", "commercial", "techniques de vente"},
    "prospection": {"prospection", "prospection telephonique"},
    "negociation": {"negociation"},
    "relation client": {"relation client", "service client", "accueil", "accueil et conseil", "relation clientele"},
    "telemarketing": {"telemarketing", "televente", "teleconseiller", "centre d'appels", "call center"},
    "marketing digital": {"marketing digital", "marketing numerique", "webmarketing"},
    "reseaux sociaux": {"reseaux sociaux", "community management", "social media"},
    "seo": {"seo", "referencement"},
    "publicite en ligne": {"google ads", "facebook ads", "meta ads", "publicite en ligne"},
    "canva": {"canva"},
    "photoshop": {"photoshop"},
    "illustrator": {"illustrator"},
    "autocad": {"autocad"},
    "communication": {"communication", "aisance relationnelle", "sens du contact"},
    "travail en equipe": {"travail en equipe", "esprit d'equipe"},
    "organisation": {"organisation", "rigueur", "sens de l'organisation"},
    # Langues / divers
    "francais": {"francais", "french"},
    "anglais": {"anglais", "english"},
    "arabe": {"arabe", "arabic"},
    "darija": {"darija"},
    "espagnol": {"espagnol", "spanish"},
    "allemand": {"allemand", "german"},
    "permis b": {"permis b", "permis de conduire"},
    "hygiene": {"hygiene", "haccp"},
    "cuisine": {"cuisine", "cuisinier"},
}

# Affichage lisible des clés du catalogue.
SKILL_LABELS = {
    "api rest": "API REST", "html/css": "HTML/CSS", "power bi": "Power BI",
    "cnss": "CNSS", "crm": "CRM", "erp": "ERP", "seo": "SEO",
    "reseaux": "Réseaux", "reseaux sociaux": "Réseaux sociaux",
    "comptabilite": "Comptabilité", "negociation": "Négociation",
    "francais": "Français", "anglais": "Anglais", "arabe": "Arabe",
    "darija": "Darija", "espagnol": "Espagnol", "allemand": "Allemand",
    "permis b": "Permis B", "hygiene": "Hygiène",
    "analyse de donnees": "Analyse de données",
    "saisie de donnees": "Saisie de données",
    "securite informatique": "Sécurité informatique",
    "publicite en ligne": "Publicité en ligne",
    "machine learning": "Machine Learning",
    "node.js": "Node.js", "c": "C", "c++": "C++",
    "sql": "SQL", "php": "PHP", "java": "Java", "python": "Python",
    "javascript": "JavaScript", "react": "React", "flask": "Flask",
    "django": "Django", "streamlit": "Streamlit", "git": "Git",
    "linux": "Linux", "windows": "Windows", "tableau": "Tableau",
    "pandas": "Pandas", "excel": "Excel", "word": "Word",
    "powerpoint": "PowerPoint", "outlook": "Outlook",
    "google sheets": "Google Sheets", "sage": "Sage", "canva": "Canva",
    "photoshop": "Photoshop", "illustrator": "Illustrator",
    "autocad": "AutoCAD", "tests": "Tests", "telemarketing": "Télémarketing",
    "relation client": "Relation client", "vente": "Vente",
}


def skill_label(key: str) -> str:
    return SKILL_LABELS.get(key, key[:1].upper() + key[1:])


def extract_skills(text: str):
    """Détecter les compétences du catalogue présentes dans un texte libre.

    Retourne une liste de clés canoniques, dans l'ordre du catalogue.
    La recherche se fait sur le texte normalisé (minuscules, sans
    accents) avec frontières de mots, pour éviter par exemple de
    détecter « java » dans « javascript ».
    """
    if not text:
        return []
    norm_text = " " + normalise(text) + " "
    found = []
    for key, variants in SKILL_CATALOG.items():
        for variant in variants:
            pattern = r"(?<![a-z0-9+#])" + re.escape(normalise(variant)) + r"(?![a-z0-9+#])"
            if re.search(pattern, norm_text):
                found.append(key)
                break
    return found


def analyse_offer(cv_text: str, offer_text: str, extra_skills=None):
    """Comparer un CV (texte) à une offre (texte) collée par l'utilisateur.

    Retourne un dict : score (%), matched, missing (libellés lisibles),
    required (compétences détectées dans l'offre) et cv_skills.
    `extra_skills` permet d'ajouter des compétences saisies à la main.
    """
    cv_keys = set(extract_skills(cv_text))
    for skill in extra_skills or []:
        cv_keys.update(extract_skills(skill))
        cv_keys.add(canonical(skill))
    required_keys = extract_skills(offer_text)
    matched = [k for k in required_keys if k in cv_keys]
    missing = [k for k in required_keys if k not in cv_keys]
    score = round(100 * len(matched) / len(required_keys)) if required_keys else 0
    return {
        "score": score,
        "required": [skill_label(k) for k in required_keys],
        "matched": [skill_label(k) for k in matched],
        "missing": [skill_label(k) for k in missing],
        "cv_skills": [skill_label(k) for k in sorted(cv_keys)],
        "gap": [
            {"skill": skill_label(k), "resource": LEARNING_RESOURCES.get(k)}
            for k in missing
        ],
    }
