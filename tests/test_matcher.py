"""Tests du moteur de matching (V1 + V2). Lancer : python3 -m pytest tests/ -q
ou simplement : python3 tests/test_matcher.py"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from matcher import analyse_offer, extract_skills, load_jobs, match_jobs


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
    assert result["score"] == 80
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

if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"✓ {name}")
    print("Tous les tests passent.")
