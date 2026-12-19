"""AI Job Matcher — moteur de matching et d'analyse d'écart (Python pur).

Sans clé API ni service externe : le catalogue de compétences
(data/skills.json, source unique) est détecté dans les textes libres
(CV, offre) après normalisation, puis comparé.

- V1 : match_jobs() classe des offres d'exemple selon les compétences
  d'un profil.
- V2 : analyse_offer() compare un CV à une offre réelle collée par
  l'utilisateur : compétences obligatoires/souhaitées, niveaux de
  langues, expérience et diplôme. Score global = compétences 70 % +
  critères 30 % quand des critères sont détectés dans l'offre.
"""

import json
import re
import unicodedata
from pathlib import Path

BASE = Path(__file__).parent


def _load_catalogue():
    """Charger data/skills.json : libellés, variantes, alias, ressources.

    Sur Vercel, data/ n'est pas toujours dans le bundle de la fonction :
    on retombe alors sur la copie embarquée skills_data.py (même contenu,
    vérifié par test).
    """
    path = BASE / "data" / "skills.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))["skills"]
    from skills_data import SKILLS as embedded

    return embedded


# Source unique de vérité (anciennement SYNONYMS + SKILL_CATALOG +
# SKILL_LABELS + LEARNING_RESOURCES dupliqués dans ce fichier).
SKILLS = _load_catalogue()
SKILL_CATALOG = {key: set(entry["variants"]) for key, entry in SKILLS.items()}
SKILL_LABELS = {key: entry["label"] for key, entry in SKILLS.items()}
LEARNING_RESOURCES = {
    key: tuple(entry["resource"])
    for key, entry in SKILLS.items() if entry.get("resource")
}


def normalise(text: str) -> str:
    """Minuscules, sans accents, apostrophes unifiées, espaces réduits.

    'Français' -> 'francais', "d’expérience" -> "d'experience",
    'hôpital' -> 'hopital'. Les caractères utiles aux compétences
    (+, #, /, .) sont conservés : 'c++', 'ci/cd', 'node.js'.
    """
    text = (text or "").strip().lower()
    for apostrophe in ("’", "‘", "`", "´", "ʼ"):
        text = text.replace(apostrophe, "'")
    text = text.replace("œ", "oe").replace("æ", "ae")
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", text)


def canonical(skill: str) -> str:
    """Ramener une compétence saisie à sa clé canonique du catalogue.

    Correspondance exacte (après normalisation) avec la clé, une
    variante ou un alias — les alias servent ici uniquement, jamais
    pour l'extraction dans un texte libre (évite les faux positifs
    comme « api » ou « organisation » seuls dans une phrase).
    """
    norm = normalise(skill)
    for key, entry in SKILLS.items():
        names = {key, *entry["variants"], *entry.get("aliases", [])}
        if norm in {normalise(name) for name in names}:
            return key
    return norm


def skill_label(key: str) -> str:
    """Libellé lisible d'une clé du catalogue."""
    return SKILL_LABELS.get(key, key[:1].upper() + key[1:])


def _skill_pattern(variant: str) -> str:
    return (r"(?<![a-z0-9+#])" + re.escape(normalise(variant))
            + r"(?![a-z0-9+#])")


def extract_skills(text: str):
    """Détecter les compétences du catalogue présentes dans un texte libre.

    Retourne une liste de clés canoniques, dans l'ordre du catalogue.
    La recherche se fait sur le texte normalisé avec frontières de
    mots, pour éviter par exemple de détecter « java » dans
    « javascript ».
    """
    if not text:
        return []
    norm_text = " " + normalise(text) + " "
    found = []
    for key, variants in SKILL_CATALOG.items():
        if any(re.search(_skill_pattern(v), norm_text) for v in variants):
            found.append(key)
    return found


def match_jobs(profile_skills, jobs):
    """Classer des offres selon les compétences du profil (V1).

    Retourne les offres triées par score décroissant, chacune avec
    ses compétences matched / missing.
    """
    have = {canonical(s) for s in profile_skills}
    ranked = []
    for job in jobs:
        required = [canonical(s) for s in job["required_skills"]]
        matched = [s for s in job["required_skills"] if canonical(s) in have]
        missing = [s for s in job["required_skills"] if canonical(s) not in have]
        score = round(100 * len(matched) / len(required)) if required else 0
        ranked.append({**job, "score": score, "matched": matched,
                       "missing": missing})
    return sorted(ranked, key=lambda j: (-j["score"], j["title"]))


def skill_gap(top_job):
    """Compétences manquantes d'une offre et ressource gratuite pour chacune."""
    gap = []
    for skill in top_job["missing"]:
        gap.append({"skill": skill,
                    "resource": LEARNING_RESOURCES.get(canonical(skill))})
    return gap


def load_jobs(path=None):
    """Charger les offres d'exemple (data/jobs.json par défaut)."""
    path = Path(path or BASE / "data" / "jobs.json")
    return json.loads(path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Obligatoire vs souhaité dans le texte d'une offre.
# ---------------------------------------------------------------------------

DESIRED_MARKERS = (
    "souhaite", "souhaitable", "apprecie", "un plus", "idealement",
    "de preference", "serait un atout", "un atout", "atout", "bonus",
    "nice to have", "optionnel", "si possible", "connaissance de",
    "connaissances en",
)
MANDATORY_MARKERS = (
    "obligatoire", "exige", "indispensable", "requis", "imperatif",
    "must have", "maitrise de", "maitrise des", "maitrise du",
)


def _clauses(norm_text: str):
    """Découper un texte normalisé en clauses (positions conservées).

    Retourne des tuples (début, fin, texte, séparateur_avant) : le
    séparateur permet de distinguer une liste (« Docker ; Kubernetes »)
    d'une nouvelle phrase (« Docker souhaité. Python… »).
    """
    parts, start, separator = [], 0, ""
    for match in re.finditer(r"[.;\n•·|]", norm_text):
        parts.append((start, match.start(),
                      norm_text[start:match.start()], separator))
        separator = match.group()
        start = match.end()
    parts.append((start, len(norm_text), norm_text[start:], separator))
    return parts


def classify_offer_skills(offer_text: str):
    """Compétences de l'offre, séparées en obligatoires et souhaitées.

    Une compétence est « souhaitée » si un marqueur (souhaité, un plus,
    apprécié, idéalement…) apparaît dans sa clause sans marqueur
    d'obligation ; sinon elle est obligatoire (défaut). Le contexte
    « souhaité » se propage dans une liste : après un titre seul
    (« Un plus : • Docker • Kubernetes ») et entre éléments séparés
    par ; • · | (« Souhaitées : Docker ; Kubernetes »), mais pas après
    un point (« Docker souhaité. Python… » : Python reste obligatoire).
    Si une compétence apparaît dans les deux contextes, l'obligatoire
    gagne. Retourne (mandatory_keys, desired_keys), ordre du catalogue.
    """
    if not offer_text:
        return [], []
    norm_text = " " + normalise(offer_text) + " "
    clauses = _clauses(norm_text)

    # Positions de chaque compétence, pour savoir quelles clauses en
    # contiennent (un titre « souhaitées : » seul n'en contient pas).
    skill_positions = {}
    for key, variants in SKILL_CATALOG.items():
        positions = []
        for variant in variants:
            positions += [m.start() for m in
                          re.finditer(_skill_pattern(variant), norm_text)]
        if positions:
            skill_positions[key] = positions
    clause_has_skill = [
        any(begin <= pos < end
            for positions in skill_positions.values() for pos in positions)
        for begin, end, _text, _sep in clauses
    ]

    # Clause « souhaitée » effective, contexte de liste compris.
    clause_desired = []
    in_desired_list = False
    after_desired_heading = False
    for (_begin, _end, text, separator), has_skill in zip(
            clauses, clause_has_skill):
        has_desired = any(marker in text for marker in DESIRED_MARKERS)
        has_mandatory = any(marker in text for marker in MANDATORY_MARKERS)
        if has_mandatory:
            desired_clause = False
            in_desired_list = after_desired_heading = False
        elif has_desired:
            desired_clause = True
            in_desired_list = True
            after_desired_heading = not has_skill
        elif in_desired_list and (separator in ";•·|"
                                  or after_desired_heading):
            desired_clause = True
            after_desired_heading = False
        else:
            desired_clause = False
            in_desired_list = after_desired_heading = False
        clause_desired.append(desired_clause)

    mandatory, desired = [], []
    for key, positions in skill_positions.items():
        is_mandatory = False
        for pos in positions:
            index = next((i for i, (begin, end, _t, _s) in enumerate(clauses)
                          if begin <= pos < end), None)
            if index is None or not clause_desired[index]:
                is_mandatory = True
                break
        (mandatory if is_mandatory else desired).append(key)
    return mandatory, desired


def analyse_offer(cv_text: str, offer_text: str, extra_skills=None):
    """Comparer un CV (texte) à une offre (texte) collée par l'utilisateur.

    Retourne un dict : score global (%), skills_score, criteria_score,
    criteria, required/mandatory/desired, matched/missing (libellés),
    cv_skills et gap (ressources pour les compétences manquantes).
    Les compétences obligatoires pèsent double par rapport aux
    souhaitées dans le score de compétences. `extra_skills` permet
    d'ajouter des compétences saisies à la main.
    """
    cv_keys = set(extract_skills(cv_text))
    for skill in extra_skills or []:
        cv_keys.update(extract_skills(skill))
        cv_keys.add(canonical(skill))

    mandatory_keys, desired_keys = classify_offer_skills(offer_text)
    required_keys = [k for k in SKILL_CATALOG
                     if k in mandatory_keys or k in desired_keys]
    matched = [k for k in required_keys if k in cv_keys]
    missing = [k for k in required_keys if k not in cv_keys]

    def weighted(keys):
        return sum(2 if k in mandatory_keys else 1 for k in keys)

    total_weight = weighted(required_keys)
    skills_score = (round(100 * weighted(matched) / total_weight)
                    if total_weight else 0)

    criteria = analyse_criteria(cv_text, offer_text)
    known = [c for c in criteria if c["status"] in ("ok", "ko")]
    if known:
        criteria_score = round(
            100 * sum(c["status"] == "ok" for c in known) / len(known))
        score = round(0.7 * skills_score + 0.3 * criteria_score)
    else:
        criteria_score = None
        score = skills_score

    missing_mandatory = [k for k in mandatory_keys if k not in cv_keys]
    if score >= 75 and not missing_mandatory:
        verdict = {"label": "Profil solide",
                   "advice": "Tu couvres l'essentiel : postule, et mets "
                             "tes compétences obligatoires en avant "
                             "dans ton CV."}
    elif score >= 55:
        verdict = {"label": "À tenter",
                   "advice": "Le poste est à portée : comble d'abord "
                             "les écarts obligatoires ci-dessous, "
                             "puis postule."}
    else:
        verdict = {"label": "Écart important",
                   "advice": "Prépare-toi avant de postuler : commence "
                             "par les ressources gratuites ci-dessous."}

    return {
        "verdict": verdict,
        "offer_info": extract_offer_info(offer_text),
        "score": score,
        "skills_score": skills_score,
        "criteria_score": criteria_score,
        "criteria": criteria,
        "required": [skill_label(k) for k in required_keys],
        "mandatory": [skill_label(k) for k in mandatory_keys],
        "desired": [skill_label(k) for k in desired_keys],
        "matched": [skill_label(k) for k in matched],
        "missing": [skill_label(k) for k in missing],
        "matched_mandatory": [skill_label(k) for k in mandatory_keys
                              if k in cv_keys],
        "missing_mandatory": [skill_label(k) for k in mandatory_keys
                              if k not in cv_keys],
        "matched_desired": [skill_label(k) for k in desired_keys
                            if k in cv_keys],
        "missing_desired": [skill_label(k) for k in desired_keys
                            if k not in cv_keys],
        "cv_skills": [skill_label(k) for k in sorted(cv_keys)],
        "gap": [
            {"skill": skill_label(k),
             "resource": LEARNING_RESOURCES.get(k),
             "desired": k in desired_keys}
            for k in missing
        ],
    }


# ---------------------------------------------------------------------------
# Critères au-delà des compétences : niveaux de langues, expérience,
# diplôme. Chaque critère détecté dans l'offre est comparé au CV.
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
_LEVEL_ALTERNATION = "|".join(
    [r"[abc][12]"] + [re.escape(word) for word in
                       sorted(LEVEL_WORDS, key=len, reverse=True)])


def _level_value(token: str) -> str:
    token = token.strip()
    if re.fullmatch(r"[abc][12]", token):
        return token.upper()
    return LEVEL_WORDS[token]


def extract_language_levels(text: str):
    """Niveaux de langues mentionnés : {'Français': 'C1', ...}.

    Le mot de niveau doit être adjacent au nom de la langue
    (« anglais B2 », « anglais (courant) », « bon niveau d'anglais »,
    « niveau B2 en anglais ») pour ne pas attribuer à une langue le
    niveau d'un autre élément (« Excel avancé, anglais » ne donne
    aucun niveau à l'anglais).
    """
    if not text:
        return {}
    norm = normalise(text)
    levels = {}
    for lang_key, label in LANGUAGES.items():
        found_levels = []
        # Niveau juste après la langue : "anglais b2", "anglais : courant",
        # "anglais (b2)", "anglais - niveau b2".
        after = re.compile(
            r"(?<![a-z])" + lang_key +
            r"(?![a-z])\s*(?:\(|:|-|,)?\s*(?:niveau\s+)?("
            + _LEVEL_ALTERNATION + r")(?![a-z])")
        # Niveau juste avant : "bon niveau d'anglais", "niveau b2 en anglais",
        # "maitrise du francais", "courant en francais".
        before = re.compile(
            r"(?:niveau\s+)?(" + _LEVEL_ALTERNATION +
            r")\s+(?:niveau\s+)?(?:de\s+|du\s+|des\s+|en\s+|d')?"
            + lang_key + r"(?![a-z])")
        for pattern in (after, before):
            found_levels += [_level_value(m.group(1))
                             for m in pattern.finditer(norm)]
        if found_levels:
            best = max(found_levels, key=lambda level: CEFR_ORDER[level])
            if (label not in levels
                    or CEFR_ORDER[best] > CEFR_ORDER[levels[label]]):
                levels[label] = best
    return levels


def extract_experience_years(text: str):
    """Années d'expérience mentionnées (le maximum trouvé), ou None.

    Une fourchette (« 2 à 3 ans d'expérience », « 2-3 ans ») compte
    pour sa borne basse : c'est le minimum demandé par l'offre.
    """
    if not text:
        return None
    norm = normalise(text)
    years = []
    range_pattern = re.compile(
        r"(?:experience\s+(?:de\s+|d'au moins\s+|minimum\s+)?)?"
        r"(\d{1,2})\s*(?:a|-|–|—)\s*\d{1,2}\s*ans?"
        r"(?:\s+d'experience)?")
    for match in range_pattern.finditer(norm):
        # Ne retenir que les fourchettes liées à l'expérience, pas
        # « de 2020 à 2023 » (les années sont sur 4 chiffres, déjà
        # exclues) ni « 2 à 3 ans de formation ».
        context = norm[max(0, match.start() - 20):match.end() + 20]
        if "experience" in context:
            years.append(int(match.group(1)))
    # Retirer les fourchettes pour ne pas relire leur borne haute
    # comme un minimum (« 2 à 3 ans d'expérience » -> pas 3).
    norm = range_pattern.sub(" ", norm)
    for pattern in (r"(\d{1,2})\s*ans?\s+d'experience",
                    r"experience\s+(?:de\s+|d'au moins\s+|minimum\s+)?"
                    r"(\d{1,2})\s*ans?",
                    r"minimum\s+(\d{1,2})\s*ans?",
                    r"(\d{1,2})\s*years?\s+(?:of\s+)?experience"):
        years += [int(y) for y in re.findall(pattern, norm)]
    if years:
        return max(years)
    if ("debutant accepte" in norm or "premiere experience" in norm
            or "sans experience" in norm):
        return 0
    return None


EDUCATION_LEVELS = [
    (6, "Doctorat", [r"doctorat", r"\bphd\b"]),
    (5, "Master / Ingénieur (Bac+5)",
     [r"bac\s*\+\s*5", r"\bmaster\b", r"ingenieur", r"\bm2\b"]),
    # « maîtrise » seulement comme diplôme, pas le verbe « il maîtrise Excel ».
    (4, "Bac+4", [r"bac\s*\+\s*4", r"maitrise\s+(?:en|es|de|d')",
                   r"diplome de maitrise"]),
    (3, "Licence (Bac+3)", [r"bac\s*\+\s*3", r"\blicence\b", r"bachelor"]),
    (2, "Bac+2", [r"bac\s*\+\s*2", r"\bbts\b", r"\bdut\b", r"\bdeug\b",
                  r"technicien specialise"]),
    (1, "Bac", [r"\bbaccalaureat\b", r"niveau bac", r"\bbac\b"]),
]


def _education_in(norm_text: str):
    """Plus haut diplôme présent dans un texte déjà normalisé."""
    for rank, label, patterns in EDUCATION_LEVELS:
        if any(re.search(p, norm_text) for p in patterns):
            return rank, label
    return None


def extract_education(text: str, for_offer: bool = False):
    """Diplôme mentionné : (rang, libellé) ou None.

    Pour un CV (défaut) : le plus haut diplôme trouvé. Pour une offre
    (for_offer=True) : le diplôme minimum exigé — les clauses
    « idéalement / de préférence / souhaité / un plus » sont ignorées,
    donc « Bac+2 minimum, idéalement Master » donne Bac+2.
    """
    if not text:
        return None
    norm = normalise(text)
    if not for_offer:
        return _education_in(norm)
    kept_clauses = []
    for clause in re.split(r"[.;\n•·|,]", norm):
        if any(marker in clause for marker in DESIRED_MARKERS):
            continue
        kept_clauses.append(clause)
    return _education_in(" ".join(kept_clauses))


CITIES = (
    "Casablanca", "Rabat", "Marrakech", "Agadir", "Tanger", "Fès",
    "Meknès", "Oujda", "Kénitra", "Tétouan", "Mohammedia", "El Jadida",
    "Errachidia", "Laâyoune", "Dakhla", "Béni Mellal", "Khouribga",
    "Safi", "Nador", "Settat",
)
CONTRACTS = (
    ("CDI", r"\bcdi\b"), ("CDD", r"\bcdd\b"),
    ("Stage", r"\bstage\b"), ("Freelance", r"\bfreelance\b"),
    ("Alternance", r"\balternance\b"),
    ("Intérim", r"\binterim\b"),
)


def extract_offer_info(offer_text: str):
    """Infos pratiques de l'offre : contrat, ville, salaire si présents.

    Retourne une liste de libellés affichables, ex.
    ["CDI", "Casablanca", "8 000 – 10 000 MAD"].
    """
    if not offer_text:
        return []
    norm = normalise(offer_text)
    info = []
    for label, pattern in CONTRACTS:
        if re.search(pattern, norm):
            info.append(label)
            break
    for city in CITIES:
        if re.search(r"(?<![a-z])" + re.escape(normalise(city))
                     + r"(?![a-z])", norm):
            info.append(city)
            break
    salary = re.search(
        r"(\d[\d\s.]{2,})\s*(?:-|a|–|—)\s*(\d[\d\s.]{2,})\s*"
        r"(?:mad|dh|dirhams?)\b", norm)
    if salary:
        low = re.sub(r"\D", "", salary.group(1))
        high = re.sub(r"\D", "", salary.group(2))
        info.append(f"{int(low):,} – {int(high):,} MAD".replace(",", " "))
    else:
        salary = re.search(r"(\d[\d\s.]{2,})\s*(?:mad|dh|dirhams?)\b",
                           norm)
        if salary:
            amount = re.sub(r"\D", "", salary.group(1))
            if len(amount) >= 4:
                info.append(f"{int(amount):,} MAD".replace(",", " "))
    if "teletravail" in norm or "remote" in norm or "a distance" in norm:
        info.append("Télétravail")
    return info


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
            criteria.append({"label": "Expérience",
                             "required": "débutant accepté",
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

    offer_edu = extract_education(offer_text, for_offer=True)
    if offer_edu:
        cv_edu = extract_education(cv_text)
        if cv_edu is None:
            criteria.append({"label": "Diplôme", "required": offer_edu[1],
                             "yours": "non précisé dans le CV",
                             "status": "unknown"})
        else:
            criteria.append({"label": "Diplôme", "required": offer_edu[1],
                             "yours": cv_edu[1],
                             "status": "ok" if cv_edu[0] >= offer_edu[0]
                             else "ko"})
    return criteria


if __name__ == "__main__":
    profile = json.loads(
        (BASE / "data" / "sample_profile.json").read_text(encoding="utf-8"))
    for job in match_jobs(profile["skills"], load_jobs())[:3]:
        print(f"{job['score']}% — {job['title']} "
              f"({job['company']}, {job['location']})")
        print(f"  ✓ {', '.join(job['matched']) or '—'}")
        print(f"  ✗ manquant: {', '.join(job['missing']) or 'aucun'}")
