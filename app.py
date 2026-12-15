"""AI Job Matcher + Skill Gap — version web (Flask).

Lancer en local :  pip install -r requirements.txt
                    python3 app.py        # http://127.0.0.1:5000

Déployée sur Vercel (toujours en ligne, sans mise en veille).
Le CV déposé est lu en mémoire pendant la requête : rien n'est
enregistré sur le serveur ni envoyé à un service externe.
La version Streamlit reste disponible dans streamlit_app.py.
"""

import io

from flask import Flask, render_template, request

from matcher import analyse_offer, extract_skills, skill_label
from offer_fetch import OfferFetchError, fetch_offer_text

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 4 * 1024 * 1024  # CV PDF : 4 Mo max


def read_cv_pdf(uploaded) -> str:
    """Extraire le texte d'un CV PDF déposé (en mémoire uniquement)."""
    data = uploaded.read()
    if not data.startswith(b"%PDF"):
        raise ValueError("Ce fichier n'est pas un PDF valide.")
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


@app.route("/")
def index():
    return render_template("index.html", result=None, error=None,
                           cv_text="", offer_text="", offer_url="", cv_skills=[])


@app.route("/analyser", methods=["POST"])
def analyser():
    cv_text = request.form.get("cv_text", "").strip()
    offer_text = request.form.get("offer_text", "").strip()
    offer_url = request.form.get("offer_url", "").strip()
    error = None

    if offer_url and not offer_text:
        try:
            offer_text = fetch_offer_text(offer_url)
        except OfferFetchError as exc:
            error = str(exc)

    uploaded = request.files.get("cv_pdf")
    if uploaded and uploaded.filename:
        try:
            pdf_text = read_cv_pdf(uploaded)
            if pdf_text.strip():
                cv_text = (pdf_text + "\n" + cv_text).strip()
            else:
                error = ("Aucun texte extractible dans ce PDF (scan ?). "
                         "Colle le texte de ton CV dans la zone prévue.")
        except Exception:
            error = ("Impossible de lire ce PDF. "
                     "Colle le texte de ton CV dans la zone prévue.")

    result = None
    if not error:
        if not cv_text:
            error = "Ajoute d'abord ton CV (PDF ou texte collé)."
        elif not offer_text:
            error = "Colle d'abord le texte de l'offre d'emploi."
        else:
            result = analyse_offer(cv_text, offer_text)
            if not result["required"]:
                error = ("Aucune compétence du catalogue détectée dans cette offre. "
                         "Vérifie que le texte collé contient bien les compétences "
                         "demandées (profil recherché, prérequis…).")
                result = None

    cv_skills = [skill_label(k) for k in extract_skills(cv_text)] if cv_text else []
    return render_template("index.html", result=result, error=error,
                           cv_text=cv_text, offer_text=offer_text,
                           offer_url=offer_url,
                           cv_skills=cv_skills)


@app.errorhandler(413)
def too_large(_error):
    return render_template(
        "index.html", result=None,
        error="Fichier trop volumineux : le CV PDF doit faire moins de 4 Mo.",
        cv_text="", offer_text="", offer_url="", cv_skills=[]), 413


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
