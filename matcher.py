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
    "tests": {"tests unitaires", "pytest", "tests automatises"},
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
    skills_score = round(100 * len(matched) / len(required_keys)) if required_keys else 0
    criteria = analyse_criteria(cv_text, offer_text)
    known = [c for c in criteria if c["status"] in ("ok", "ko")]
    if known:
        criteria_score = round(100 * sum(c["status"] == "ok" for c in known) / len(known))
        score = round(0.7 * skills_score + 0.3 * criteria_score)
    else:
        criteria_score = None
        score = skills_score
    return {
        "score": score,
        "skills_score": skills_score,
        "criteria_score": criteria_score,
        "criteria": criteria,
        "required": [skill_label(k) for k in required_keys],
        "matched": [skill_label(k) for k in matched],
        "missing": [skill_label(k) for k in missing],
        "cv_skills": [skill_label(k) for k in sorted(cv_keys)],
        "gap": [
            {"skill": skill_label(k), "resource": LEARNING_RESOURCES.get(k)}
            for k in missing
        ],
    }


# ---------------------------------------------------------------------------
# V2.1 — critères au-delà des compétences : niveaux de langues, expérience
# et diplôme. Chaque critère détecté dans l'offre est comparé au CV et
# affiché séparément ; le score global pondère les compétences à 70 % et
# ces critères à 30 % (100 % compétences si aucun critère n'est détecté).
# ---------------------------------------------------------------------------

CEFR_ORDER = {"A1": 1, "A2": 2, "B1": 3, "B2": 4, "C1": 5, "C2": 6}
LEVEL_WORDS = {
    "debutant": "A2", "elementaire": "A2", "intermediaire": "B1",
    "bon niveau": "B2", "avance": "C1", "courant": "C1",
    "bilingue": "C2", "langue maternelle": "C2", "parfaitement": "C1",
    "maitrise": "C1", "excellent": "C1", "fluent": "C1", "native": "C2",
}
LANGUAGES = {
    "francais": "Français", "anglais": "Anglais", "arabe": "Arabe",
    "darija": "Darija", "espagnol": "Espagnol", "allemand": "Allemand",
    "english": "Anglais", "french": "Français",
}


def extract_language_levels(text: str):
    """Niveaux de langues mentionnés : {'Français': 'C1', ...}.

    Cherche un niveau (B2, courant, bilingue…) près du nom de la langue,
    dans une fenêtre de quelques mots avant/après.
    """
    if not text:
        return {}
    norm = normalise(text)
    levels = {}
    for lang_key, label in LANGUAGES.items():
        for match in re.finditer(r"(?<![a-z])" + lang_key + r"(?![a-z])", norm):
            start = max(0, match.start() - 40)
            window = norm[start:match.end() + 40]
            lang_pos = match.start() - start
            # Le niveau retenu est celui le plus proche du nom de la langue,
            # pour ne pas attribuer le B2 de l'anglais au français voisin.
            candidates = []
            for cefr in re.finditer(r"\b([abc][12])\b", window):
                candidates.append((abs(cefr.start() - lang_pos),
                                   cefr.group(1).upper()))
            for word, level in LEVEL_WORDS.items():
                pos = window.find(word)
                if pos != -1:
                    candidates.append((abs(pos - lang_pos), level))
            found = min(candidates)[1] if candidates else None
            if found and (label not in levels
                          or CEFR_ORDER[found] > CEFR_ORDER[levels[label]]):
                levels[label] = found
    return levels


def extract_experience_years(text: str):
    """Années d'expérience mentionnées (le maximum trouvé), ou None."""
    if not text:
        return None
    norm = normalise(text)
    years = []
    for pattern in (r"(\d{1,2})\s*ans?\s+d'experience",
                    r"experience\s+(?:de\s+|d'au moins\s+|minimum\s+)?(\d{1,2})\s*ans?",
                    r"minimum\s+(\d{1,2})\s*ans?",
                    r"(\d{1,2})\s*years?\s+(?:of\s+)?experience"):
        years += [int(y) for y in re.findall(pattern, norm)]
    if years:
        return max(years)
    if "debutant accepte" in norm or "premiere experience" in norm \
            or "sans experience" in norm:
        return 0
    return None


EDUCATION_LEVELS = [
    (6, "Doctorat", [r"doctorat", r"\bphd\b"]),
    (5, "Master / Ingénieur (Bac+5)",
     [r"bac\s*\+\s*5", r"\bmaster\b", r"ingenieur", r"m2\b"]),
    (4, "Bac+4", [r"bac\s*\+\s*4", r"maitrise"]),
    (3, "Licence (Bac+3)", [r"bac\s*\+\s*3", r"\blicence\b", r"bachelor"]),
    (2, "Bac+2", [r"bac\s*\+\s*2", r"\bbts\b", r"\bdut\b", r"\bdeug\b",
                  r"technicien specialise"]),
    (1, "Bac", [r"\bbaccalaureat\b", r"niveau bac", r"\bbac\b"]),
]


def extract_education(text: str):
    """Plus haut diplôme mentionné : (rang, libellé) ou None."""
    if not text:
        return None
    norm = normalise(text)
    for rank, label, patterns in EDUCATION_LEVELS:
        if any(re.search(p, norm) for p in patterns):
            return rank, label
    return None


def analyse_criteria(cv_text: str, offer_text: str):
    """Comparer langues / expérience / diplôme entre CV et offre.

    Retourne une liste de critères détectés dans l'offre :
    {label, required, yours, status: ok | ko | unknown}.
    """
    criteria = []

    offer_langs = extract_language_levels(offer_text)
    cv_langs = extract_language_levels(cv_text)
    cv_lang_names = {skill_label(k) for k in extract_skills(cv_text)}
    for label, level in offer_langs.items():
        yours = cv_langs.get(label)
        if yours:
            status = "ok" if CEFR_ORDER[yours] >= CEFR_ORDER[level] else "ko"
            yours_label = yours
        elif label in cv_lang_names:
            status, yours_label = "unknown", "mentionné, niveau non précisé"
        else:
            status, yours_label = "ko", "non mentionné"
        criteria.append({"label": f"Langue — {label}", "required": level,
                         "yours": yours_label, "status": status})

    offer_exp = extract_experience_years(offer_text)
    if offer_exp is not None:
        cv_exp = extract_experience_years(cv_text)
        if offer_exp == 0:
            criteria.append({"label": "Expérience", "required": "débutant accepté",
                             "yours": "—", "status": "ok"})
        elif cv_exp is None:
            criteria.append({"label": "Expérience",
                             "required": f"{offer_exp} an(s) minimum",
                             "yours": "non précisée dans le CV",
                             "status": "unknown"})
        else:
            criteria.append({"label": "Expérience",
                             "required": f"{offer_exp} an(s) minimum",
                             "yours": f"{cv_exp} an(s)",
                             "status": "ok" if cv_exp >= offer_exp else "ko"})

    offer_edu = extract_education(offer_text)
    if offer_edu:
        cv_edu = extract_education(cv_text)
        if cv_edu is None:
            criteria.append({"label": "Diplôme", "required": offer_edu[1],
                             "yours": "non précisé dans le CV",
                             "status": "unknown"})
        else:
            criteria.append({"label": "Diplôme", "required": offer_edu[1],
                             "yours": cv_edu[1],
                             "status": "ok" if cv_edu[0] >= offer_edu[0] else "ko"})
    return criteria
