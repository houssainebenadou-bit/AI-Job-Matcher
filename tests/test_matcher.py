"""Tests du moteur de matching (V1 + V2). Lancer : python3 -m pytest tests/ -q
ou simplement : python3 tests/test_matcher.py"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from matcher import (analyse_offer, classify_offer_skills,
                     extract_education, extract_experience_years,
                     extract_language_levels, extract_offer_info,
                     extract_skills, load_jobs, match_jobs, normalise)


def test_v1_sample_ranking():
    import json
    profile = json.loads(
        (Path(__file__).parent.parent / "data" / "sample_profile.json").read_text(encoding="utf-8")
    )
    ranked = match_jobs(profile["skills"], load_jobs())
    assert ranked[0]["score"] == 100
    assert ranked[2]["score"] == 75
    assert ranked[2]["missing"] == ["Power BI"]


def test_extract_word_boundaries():
    assert "javascript" in extract_skills("Développeur JavaScript confirmé")
    assert "java" not in extract_skills("Développeur JavaScript confirmé")
    assert "java" in extract_skills("Développeur Java / Spring")


def test_analyse_offer_data():
    cv = "Python, SQL, Excel, français, anglais, Git, HTML CSS JavaScript"
    offer = "Assistant data : Python, SQL, Power BI, Excel. Anglais souhaité."
    result = analyse_offer(cv, offer)
    # Anglais est « souhaité » : il pèse moitié moins que les obligatoires
    # (Python, SQL, Power BI, Excel), d'où 78 % et non 80 %.
    assert result["score"] == 78
    assert result["missing"] == ["Power BI"]
    assert result["gap"][0]["resource"] is not None


def test_analyse_offer_commerce():
    cv = "Vendeur, relation client, darija, français"
    offer = "Téléconseiller : relation client, français, darija, CRM"
    result = analyse_offer(cv, offer)
    assert result["score"] == 60
    assert set(result["missing"]) == {"CRM", "Télémarketing"}


def test_analyse_offer_empty():
    result = analyse_offer("", "")
    assert result["score"] == 0
    assert result["required"] == []




def test_criteria_languages_experience_diploma():
    cv = ("Licence en informatique de gestion. Python, SQL, Excel, français courant, "
          "anglais B1, Git, HTML CSS JavaScript. 1 an d'expérience en stage.")
    offer = ("Assistant data Bac+3, 2 ans d'expérience minimum. Python, SQL, Power BI, "
             "Excel. Français courant et anglais B2 exigés.")
    result = analyse_offer(cv, offer)
    assert result["skills_score"] == 83
    assert result["criteria_score"] == 50
    assert result["score"] == round(0.7 * 83 + 0.3 * 50)
    by_label = {c["label"]: c["status"] for c in result["criteria"]}
    assert by_label["Langue — Français"] == "ok"
    assert by_label["Langue — Anglais"] == "ko"
    assert by_label["Expérience"] == "ko"
    assert by_label["Diplôme"] == "ok"


def test_criteria_absent_keeps_skills_score():
    result = analyse_offer("Python, SQL", "Python, SQL, Power BI")
    assert result["criteria"] == []
    assert result["score"] == result["skills_score"] == 67


def test_apostrophe_typographique():
    assert extract_experience_years("3 ans d’expérience") == 3
    assert extract_experience_years("3 ans d‘expérience") == 3
    assert normalise("d’expérience") == "d'experience"


def test_normalise_accents():
    assert normalise("Hôpital, château, où, naïf, façade, Noël") == \
        "hopital, chateau, ou, naif, facade, noel"
    assert normalise("Français") == "francais"
    assert normalise("C++ et CI/CD, Node.js") == "c++ et ci/cd, node.js"


def test_maitrise_verbe_vs_diplome():
    assert extract_education("Il maîtrise Excel et Word") is None
    assert extract_education("Maîtrise en informatique") == (4, "Bac+4")
    assert extract_education("Diplôme de maîtrise, Bac+4") == (4, "Bac+4")


def test_diplome_minimum_offre():
    offer = "Bac+2 minimum, idéalement Master"
    assert extract_education(offer, for_offer=True) == (2, "Bac+2")
    # Pour un CV, on garde le plus haut diplôme.
    assert extract_education(offer)[0] == 5
    assert extract_education("Master souhaité", for_offer=True) is None


def test_faux_positifs_catalogue():
    generic = ("Nous avons une api interne, une bonne organisation et un "
               "accueil chaleureux. Poste commercial, ambiance sage.")
    found = extract_skills(generic)
    for key in ("api rest", "organisation", "relation client", "vente", "sage"):
        assert key not in found, key
    real = ("API REST, sens de l'organisation, accueil client, "
            "développement commercial, Sage 100, communication écrite")
    found = extract_skills(real)
    for key in ("api rest", "organisation", "relation client", "vente",
                "sage", "communication"):
        assert key in found, key


def test_niveau_langue_adjacent():
    # « avancé » qualifie Excel, pas l'anglais.
    assert extract_language_levels("Excel avancé, anglais") == {}
    assert extract_language_levels("anglais avancé") == {"Anglais": "C1"}
    assert extract_language_levels("français courant, anglais B1") == \
        {"Français": "C1", "Anglais": "B1"}
    assert extract_language_levels("bon niveau d'anglais") == {"Anglais": "B2"}
    assert extract_language_levels("niveau B2 en anglais") == {"Anglais": "B2"}


def test_nouvelles_competences_data_cloud():
    text = ("Docker, Kubernetes, AWS, Azure, GCP, Airflow, dbt, Spark, ETL, "
            "VBA, Bash, NumPy, scikit-learn, Power Query, MongoDB, "
            "PostgreSQL, CI/CD")
    found = extract_skills(text)
    for key in ("docker", "kubernetes", "aws", "azure", "gcp", "airflow",
                "dbt", "spark", "etl", "vba", "bash", "numpy",
                "scikit-learn", "power query", "mongodb", "postgresql",
                "ci/cd"):
        assert key in found, key
    # PostgreSQL est distinct de SQL générique.
    assert "sql" not in extract_skills("PostgreSQL uniquement")


def test_obligatoire_vs_souhaite():
    mandatory, desired = classify_offer_skills(
        "Python et SQL obligatoires. Docker souhaité, "
        "Kubernetes serait un plus.")
    assert mandatory == ["python", "sql"]
    assert desired == ["docker", "kubernetes"]
    result = analyse_offer(
        "Python, SQL",
        "Python et SQL obligatoires. Docker souhaité, "
        "Kubernetes serait un plus.")
    # Obligatoires : 2x2 points obtenus ; souhaitées : 0/2 -> 4/6 = 67 %.
    assert result["skills_score"] == 67
    assert result["missing_desired"] == ["Docker", "Kubernetes"]
    assert result["missing_mandatory"] == []
    # Une compétence citée des deux côtés reste obligatoire.
    mandatory, desired = classify_offer_skills(
        "Docker souhaité. Docker exigé pour le poste.")
    assert mandatory == ["docker"] and desired == []


def test_souhaite_contexte_liste_et_titre():
    # Titre seul puis liste à puces : tout est souhaité.
    mandatory, desired = classify_offer_skills(
        "Python, SQL requis. Un plus : • Docker • Kubernetes • Git")
    assert mandatory == ["python", "sql"]
    assert set(desired) == {"docker", "kubernetes", "git"}
    # Liste séparée par des points-virgules après le marqueur.
    mandatory, desired = classify_offer_skills(
        "Souhaitées : Docker ; Kubernetes ; Git. Python obligatoire.")
    assert mandatory == ["python"]
    assert set(desired) == {"docker", "kubernetes", "git"}
    # Mais pas de propagation après un point : nouvelle phrase =
    # contexte par défaut (obligatoire).
    mandatory, desired = classify_offer_skills(
        "Docker souhaité. Python et SQL au quotidien.")
    assert set(mandatory) == {"python", "sql"}
    assert desired == ["docker"]


def test_experience_fourchette_borne_basse():
    assert extract_experience_years(
        "2 à 3 ans d'expérience minimum") == 2
    assert extract_experience_years("2-3 ans d'expérience") == 2
    assert extract_experience_years("expérience de 2 à 3 ans") == 2
    # Une fourchette sans rapport avec l'expérience ne compte pas.
    assert extract_experience_years(
        "formation de 2 à 3 ans, débutant accepté") == 0
    # Le maximum reste retenu quand une autre mention est plus haute.
    assert extract_experience_years(
        "5 ans d'expérience, dont 1 à 2 ans en management") == 5


def test_verdict_selon_score():
    solide = analyse_offer("Python, SQL, Excel",
                           "Python, SQL, Excel obligatoires")
    assert solide["verdict"]["label"] == "Profil solide"
    ecart = analyse_offer("Vente, darija",
                          "Python, SQL, Power BI, Docker obligatoires")
    assert ecart["verdict"]["label"] == "Écart important"


def test_extract_offer_info():
    info = extract_offer_info(
        "CDI basé à Casablanca, salaire 8 000 à 10 000 MAD, "
        "télétravail partiel. Python, SQL.")
    assert info == ["CDI", "Casablanca", "8 000 – 10 000 MAD",
                    "Télétravail"]
    assert extract_offer_info("Assistant data, Python, SQL") == []
    assert extract_offer_info("Stage à Rabat, 3000 MAD") == \
        ["Stage", "Rabat", "3 000 MAD"]


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"✓ {name}")
    print("Tous les tests passent.")


def test_catalogue_embarque_synchronise():
    """skills_data.py (repli Vercel) == data/skills.json (source)."""
    import json
    from pathlib import Path

    from skills_data import SKILLS as embedded

    source = json.loads(
        (Path(__file__).parent.parent / "data" / "skills.json").read_text(
            encoding="utf-8"))["skills"]
    assert embedded == source
