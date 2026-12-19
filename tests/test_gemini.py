"""Tests de l'analyse IA Gemini (API simulée, aucun appel réel).

Lancer : pytest tests/test_gemini.py
"""

import io
import json
import sys
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import app as web_app
import gemini_analyse
from gemini_analyse import GeminiError, analyse_ia

client = web_app.app.test_client()

ANALYSE = {
    "resume": "Bon profil data, il manque Power BI.",
    "points_forts": ["Python et SQL solides"],
    "ecarts": ["Power BI absent"],
    "conseils": ["Apprendre Power BI", "Reformuler le CV",
                 "Préparer des exemples concrets"],
    "competences_implicites": ["Visualisation de données"],
}


def _fake_response(payload):
    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return json.dumps(payload).encode("utf-8")

    return FakeResponse()


def _payload(texte):
    return {"candidates": [{"content": {"parts": [{"text": texte}]}}]}


def test_analyse_ia_succes(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "cle-de-test")
    captured = {}

    def fake_urlopen(request, timeout=None):
        captured["url"] = request.full_url
        captured["key"] = request.headers.get("X-goog-api-key")
        captured["timeout"] = timeout
        return _fake_response(_payload("```json\n"
                                       + json.dumps(ANALYSE) + "\n```"))

    monkeypatch.setattr(gemini_analyse.urllib.request, "urlopen",
                        fake_urlopen)
    result = analyse_ia("CV Python SQL", "Offre Power BI",
                        score_info={"score": 50, "matched": ["Python"],
                                    "missing": ["Power BI"]})
    assert result == ANALYSE
    assert "gemini-3.5-flash-lite:generateContent" in captured["url"]
    assert captured["key"] == "cle-de-test"
    assert captured["timeout"] == 15


def test_analyse_ia_reponse_en_plusieurs_parties(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "cle-de-test")
    texte = json.dumps(ANALYSE)
    payload = {"candidates": [{"content": {"parts": [
        {"text": texte[:20]}, {"text": texte[20:]}]}}]}
    monkeypatch.setattr(
        gemini_analyse.urllib.request, "urlopen",
        lambda request, timeout=None: _fake_response(payload))
    assert analyse_ia("CV", "Offre") == ANALYSE


def test_analyse_ia_sans_cle(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    try:
        analyse_ia("CV", "Offre")
    except GeminiError as exc:
        assert "non configurée" in str(exc)
    else:
        raise AssertionError("GeminiError attendue sans clé")


def test_analyse_ia_quota_429(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "cle-de-test")

    def fake_urlopen(request, timeout=None):
        raise urllib.error.HTTPError(request.full_url, 429, "quota",
                                     hdrs=None, fp=io.BytesIO(b"secret"))

    monkeypatch.setattr(gemini_analyse.urllib.request, "urlopen",
                        fake_urlopen)
    try:
        analyse_ia("CV", "Offre")
    except GeminiError as exc:
        assert "Quota" in str(exc)
        assert "cle-de-test" not in str(exc) and "secret" not in str(exc)
    else:
        raise AssertionError("GeminiError attendue sur 429")


def test_analyse_ia_reponse_illisible(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "cle-de-test")
    monkeypatch.setattr(
        gemini_analyse.urllib.request, "urlopen",
        lambda request, timeout=None: _fake_response(
            _payload("pas du json du tout")))
    try:
        analyse_ia("CV", "Offre")
    except GeminiError as exc:
        assert "exploitable" in str(exc)
    else:
        raise AssertionError("GeminiError attendue sur réponse illisible")


def test_case_decochee_aucun_appel(monkeypatch):
    def interdit(*args, **kwargs):
        raise AssertionError("Gemini ne doit pas être appelé")

    monkeypatch.setattr(web_app, "analyse_ia", interdit)
    response = client.post("/analyser", data={
        "cv_text": "Python, SQL, Excel, français",
        "offer_text": "Assistant data : Python, SQL, Power BI, Excel.",
    })
    body = response.get_data(as_text=True)
    assert response.status_code == 200 and "Power BI" in body
    assert "Analyse approfondie par IA (Gemini)</h2>" not in body


def test_case_cochee_affiche_bloc_ia(monkeypatch):
    monkeypatch.setattr(web_app, "analyse_ia",
                        lambda cv, offre, score_info=None: ANALYSE)
    response = client.post("/analyser", data={
        "cv_text": "Python, SQL, Excel, français",
        "offer_text": "Assistant data : Python, SQL, Power BI, Excel.",
        "use_ai": "on",
    })
    body = response.get_data(as_text=True)
    assert "Bon profil data" in body
    assert "Visualisation de données" in body
    assert "checked" in body  # case conservée après envoi


def test_echec_ia_garde_resultat_catalogue(monkeypatch):
    def echoue(cv, offre, score_info=None):
        raise GeminiError("Quota gratuit de l'IA atteint pour le moment.")

    monkeypatch.setattr(web_app, "analyse_ia", echoue)
    response = client.post("/analyser", data={
        "cv_text": "Python, SQL, Excel, français",
        "offer_text": "Assistant data : Python, SQL, Power BI, Excel.",
        "use_ai": "on",
    })
    body = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "Quota gratuit" in body          # message IA affiché
    assert "Score de compatibilité" in body  # résultat catalogue intact
    assert "Power BI" in body


def test_modele_404_repli_sur_autre_modele(monkeypatch):
    """404 sur le modèle par défaut -> essai du modèle suivant."""
    import io
    import json as _json
    import urllib.error

    monkeypatch.setenv("GEMINI_API_KEY", "cle-test")
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    appels = []

    def fake_urlopen(request, timeout=None):
        appels.append(request.full_url)
        if len(appels) == 1:
            raise urllib.error.HTTPError(request.full_url, 404, "nf",
                                         None, io.BytesIO(b"{}"))
        payload = {"candidates": [{"content": {"parts": [{"text":
                   _json.dumps({"resume": "Ok", "points_forts": [],
                                "ecarts": [], "conseils": [],
                                "competences_implicites": []})}]}}]}
        return io.BytesIO(_json.dumps(payload).encode())

    monkeypatch.setattr(gemini_analyse.urllib.request, "urlopen",
                        fake_urlopen)
    assert gemini_analyse.analyse_ia("cv", "offre")["resume"] == "Ok"
    assert len(appels) == 2


def test_ia_sans_competence_catalogue(monkeypatch):
    """Offre sans compétence du catalogue + IA cochée -> IA quand même."""
    monkeypatch.setattr(web_app, "analyse_ia", lambda cv, offre,
                        score_info=None: {
        "resume": "Analyse libre", "points_forts": [], "ecarts": [],
        "conseils": [], "competences_implicites": []})
    resp = client.post("/analyser", data={
        "cv_text": "Expérience en accueil et service",
        "offer_text": "Nous cherchons une personne motivée et ponctuelle",
        "use_ai": "on"})
    assert resp.status_code == 200
    assert "Analyse libre" in resp.get_data(as_text=True)


def test_limite_ia_5_par_minute(monkeypatch):
    """La 6e analyse IA dans la minute est refusée, catalogue intact."""
    appels = []
    monkeypatch.setattr(web_app, "analyse_ia",
                        lambda cv, offre, score_info=None: appels.append(1)
                        or {"resume": "Ok", "points_forts": [],
                            "ecarts": [], "conseils": [],
                            "competences_implicites": []})
    web_app._ai_rate_limit_hits.clear()
    web_app._rate_limit_hits.clear()
    data = {"cv_text": "Python, SQL",
            "offer_text": "Python, SQL, Power BI", "use_ai": "on"}
    for _ in range(5):
        assert "Ok" in client.post(
            "/analyser", data=data).get_data(as_text=True)
    resp = client.post("/analyser", data=data)
    assert "analyses IA atteinte" in resp.get_data(as_text=True)
    assert len(appels) == 5
    web_app._ai_rate_limit_hits.clear()
    web_app._rate_limit_hits.clear()
