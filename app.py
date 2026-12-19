"""AI Job Matcher + Skill Gap — version web (Flask).

Lancer en local :  pip install -r requirements.txt
                    python3 app.py        # http://127.0.0.1:5000
Mode debug local :  FLASK_DEBUG=1 python3 app.py

Déployée sur Vercel (toujours en ligne, sans mise en veille).
Le CV déposé est lu en mémoire pendant la requête : rien n'est
enregistré sur le serveur. Seule exception, si l'utilisateur coche
l'analyse IA : le CV et l'offre sont envoyés à Google (Gemini).
La version Streamlit reste disponible dans streamlit_app.py.
"""

import io
import os
import threading
import time
from collections import defaultdict, deque

from flask import Flask, render_template, request

from gemini_analyse import GeminiError, analyse_ia
from matcher import analyse_offer, extract_skills, skill_label
from offer_fetch import OfferFetchError, fetch_offer_text

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 4 * 1024 * 1024  # CV PDF : 4 Mo max
MAX_PDF_PAGES = 15

# Rate limit simple, en mémoire : 20 requêtes / minute / IP sur /analyser.
RATE_LIMIT_MAX = 20
AI_RATE_LIMIT_MAX = 5  # analyses IA / minute / IP (protège le quota)
RATE_LIMIT_WINDOW = 60  # secondes
_rate_limit_hits = defaultdict(deque)
_ai_rate_limit_hits = defaultdict(deque)
_rate_limit_lock = threading.Lock()


def _client_ip() -> str:
    """IP du client (premier maillon de X-Forwarded-For derrière Vercel)."""
    forwarded = request.headers.get("X-Forwarded-For", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.remote_addr or "inconnue"


def _rate_limited(ip: str, bucket=None, limit=RATE_LIMIT_MAX) -> bool:
    """True si l'IP a dépassé la limite sur la fenêtre glissante."""
    now = time.monotonic()
    bucket = bucket if bucket is not None else _rate_limit_hits
    with _rate_limit_lock:
        # Ménage occasionnel : sans lui, chaque IP vue une fois reste
        # dans le dict pour toujours (fuite mémoire lente).
        if len(bucket) > 512:
            expired = [key for key, old_hits in bucket.items()
                       if not old_hits
                       or old_hits[-1] <= now - RATE_LIMIT_WINDOW]
            for key in expired:
                del bucket[key]
        hits = bucket[ip]
        while hits and hits[0] <= now - RATE_LIMIT_WINDOW:
            hits.popleft()
        if len(hits) >= limit:
            return True
        hits.append(now)
        return False


def read_cv_pdf(uploaded) -> str:
    """Extraire le texte d'un CV PDF déposé (en mémoire uniquement).

    Au plus MAX_PDF_PAGES pages sont lues, pour borner le temps de
    traitement d'un PDF anormalement long.
    """
    data = uploaded.read()
    if not data.startswith(b"%PDF"):
        raise ValueError("Impossible de lire ce PDF : ce fichier n'est pas "
                         "un PDF valide. Colle le texte de ton CV dans la "
                         "zone prévue.")
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    if len(reader.pages) > MAX_PDF_PAGES:
        raise ValueError(
            f"Ce PDF fait {len(reader.pages)} pages : seuls les CV de "
            f"{MAX_PDF_PAGES} pages maximum sont acceptés. Colle le texte "
            "de ton CV dans la zone prévue.")
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def _render(result=None, error=None, cv_text="", offer_text="",
            offer_url="", cv_skills=None, ai_result=None, ai_error=None,
            use_ai=False, status=200):
    return render_template("index.html", result=result, error=error,
                           cv_text=cv_text, offer_text=offer_text,
                           offer_url=offer_url,
                           cv_skills=cv_skills or [],
                           ai_result=ai_result, ai_error=ai_error,
                           use_ai=use_ai), status


@app.route("/")
def index():
    return _render()


@app.route("/analyser", methods=["POST"])
def analyser():
    if _rate_limited(_client_ip()):
        return _render(
            error="Trop de requêtes : attends une minute avant de "
                  "relancer une analyse.", status=429)

    cv_text = request.form.get("cv_text", "").strip()
    offer_text = request.form.get("offer_text", "").strip()
    offer_url = request.form.get("offer_url", "").strip()
    use_ai = request.form.get("use_ai") == "on"
    errors = []

    if offer_url and not offer_text:
        try:
            offer_text = fetch_offer_text(offer_url)
        except OfferFetchError as exc:
            errors.append(str(exc))

    uploaded = request.files.get("cv_pdf")
    if uploaded and uploaded.filename:
        try:
            pdf_text = read_cv_pdf(uploaded)
            if pdf_text.strip():
                cv_text = (pdf_text + "\n" + cv_text).strip()
            else:
                errors.append(
                    "Aucun texte extractible dans ce PDF (scan ?). "
                    "Colle le texte de ton CV dans la zone prévue.")
        except ValueError as exc:
            errors.append(str(exc))
        except Exception:
            errors.append(
                "Impossible de lire ce PDF. "
                "Colle le texte de ton CV dans la zone prévue.")

    result = None
    if not errors:
        if not cv_text:
            errors.append("Ajoute d'abord ton CV (PDF ou texte collé).")
        elif not offer_text:
            errors.append("Colle d'abord le texte de l'offre d'emploi.")
        else:
            result = analyse_offer(cv_text, offer_text)
            if not result["required"]:
                # Aucune compétence du catalogue : pas de score, mais
                # l'IA (si demandée) peut quand même analyser l'offre.
                if not use_ai:
                    errors.append(
                        "Aucune compétence du catalogue détectée dans "
                        "cette offre. Vérifie que le texte collé "
                        "contient bien les compétences demandées "
                        "(profil recherché, prérequis…), ou coche "
                        "l'analyse IA pour une lecture libre de l'offre.")
                result = None

    # Analyse IA uniquement si demandée ; son échec ne masque jamais
    # le résultat par catalogue quand il existe.
    ai_result = ai_error = None
    if use_ai and cv_text and offer_text and not errors:
        if _rate_limited(_client_ip(), _ai_rate_limit_hits,
                         AI_RATE_LIMIT_MAX):
            ai_error = ("Limite d'analyses IA atteinte pour le moment "
                        "(5 par minute). Réessaie dans une minute ; "
                        "l'analyse par catalogue ci-dessus reste "
                        "valable.")
            return _render(result=result, error=None, cv_text=cv_text,
                           offer_text=offer_text, offer_url=offer_url,
                           cv_skills=([skill_label(k) for k in
                                       extract_skills(cv_text)]
                                      if cv_text else []),
                           ai_result=None, ai_error=ai_error,
                           use_ai=use_ai)
        try:
            ai_result = analyse_ia(
                cv_text, offer_text,
                score_info=({"score": result["score"],
                             "matched": result["matched"],
                             "missing": result["missing"]}
                            if result else None))
        except GeminiError as exc:
            ai_error = str(exc)

    cv_skills = ([skill_label(k) for k in extract_skills(cv_text)]
                 if cv_text else [])
    return _render(result=result, error=" ".join(errors) or None,
                   cv_text=cv_text, offer_text=offer_text,
                   offer_url=offer_url, cv_skills=cv_skills,
                   ai_result=ai_result, ai_error=ai_error, use_ai=use_ai)


@app.errorhandler(413)
def too_large(_error):
    return _render(
        error="Fichier trop volumineux : le CV PDF doit faire moins de 4 Mo.",
        status=413)


if __name__ == "__main__":
    debug = os.environ.get("FLASK_DEBUG", "").lower() in ("1", "true", "yes")
    app.run(host="127.0.0.1", port=5000, debug=debug)
