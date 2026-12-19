"""AI Job Matcher + Skill Gap — V2 (Streamlit).

Lancer :  pip install -r requirements-streamlit.txt
           streamlit run streamlit_app.py

V2 : l'utilisateur dépose son CV (PDF) ou colle son texte, colle le texte
d'une offre d'emploi réelle, et obtient son score de compatibilité, les
compétences qu'il a déjà et celles qui lui manquent (avec une ressource
gratuite pour les apprendre). Le CV est traité en mémoire pendant la
session : rien n'est enregistré ni envoyé à un service externe.
"""

import io
import json
from pathlib import Path

import pandas as pd
import streamlit as st

from matcher import analyse_offer, extract_skills, load_jobs, match_jobs, skill_gap, skill_label

BASE = Path(__file__).parent
st.set_page_config(page_title="AI Job Matcher + Skill Gap", page_icon="🎯", layout="wide")
st.title("🎯 AI Job Matcher + Skill Gap")
st.caption("Dépose ton CV, colle une offre d'emploi, et découvre ton score de "
           "compatibilité et ce qu'il te manque pour décrocher le poste.")

tab_analyse, tab_exemples = st.tabs(["🔎 Analyser une offre réelle", "📋 Offres d'exemple"])

# ---------------------------------------------------------------------------
# Onglet 1 — V2 : CV + offre collée
# ---------------------------------------------------------------------------
with tab_analyse:
    col_cv, col_offre = st.columns(2)

    with col_cv:
        st.subheader("1️⃣ Ton CV")
        uploaded = st.file_uploader("Dépose ton CV (PDF)", type=["pdf"])
        cv_text = ""
        if uploaded is not None:
            try:
                from pypdf import PdfReader

                reader = PdfReader(io.BytesIO(uploaded.getvalue()))
                cv_text = "\n".join(page.extract_text() or "" for page in reader.pages)
                if cv_text.strip():
                    st.success(f"CV lu : {len(reader.pages)} page(s), "
                               f"{len(cv_text)} caractères.")
                else:
                    st.warning("Aucun texte extractible dans ce PDF (scan ?). "
                               "Colle le texte de ton CV ci-dessous.")
            except Exception:
                st.error("Impossible de lire ce PDF. Colle le texte de ton CV ci-dessous.")
        cv_pasted = st.text_area(
            "…ou colle le texte de ton CV / tes compétences",
            height=180,
            placeholder="Exemple : Licence en informatique de gestion, Python, SQL, "
                        "Excel, français, anglais…",
        )
        if cv_pasted.strip():
            cv_text = (cv_text + "\n" + cv_pasted).strip()
        if cv_text.strip():
            detected = [skill_label(k) for k in extract_skills(cv_text)]
            st.markdown("**Compétences détectées dans ton CV :** "
                        + (", ".join(detected) if detected else "aucune du catalogue"))

    with col_offre:
        st.subheader("2️⃣ L'offre d'emploi")
        offer_text = st.text_area(
            "Colle le texte complet de l'offre (Indeed, LinkedIn, Rekrute…)",
            height=260,
            placeholder="Exemple : Nous recherchons un assistant data maîtrisant "
                        "Python, SQL, Power BI et Excel. Anglais souhaité…",
        )

    if st.button("🎯 Calculer ma compatibilité", type="primary"):
        if not cv_text.strip():
            st.warning("Ajoute d'abord ton CV (PDF ou texte collé).")
        elif not offer_text.strip():
            st.warning("Colle d'abord le texte de l'offre.")
        else:
            result = analyse_offer(cv_text, offer_text)
            if not result["required"]:
                st.warning("Aucune compétence du catalogue détectée dans cette offre. "
                           "Vérifie que le texte collé contient bien les compétences "
                           "demandées (profil recherché, prérequis…).")
            else:
                st.metric("Score de compatibilité", f"{result['score']} %",
                          help="Part des compétences demandées que tu as déjà.")
                st.progress(result["score"] / 100)
                col_mand, col_des = st.columns(2)
                with col_mand:
                    st.markdown("**🎯 Obligatoires**")
                    st.markdown("✅ " + (", ".join(result["matched_mandatory"]) or "—"))
                    st.markdown("❌ " + (", ".join(result["missing_mandatory"]) or "—"))
                with col_des:
                    st.markdown("**⭐ Souhaitées**")
                    st.markdown("✅ " + (", ".join(result["matched_desired"]) or "—"))
                    st.markdown("➕ " + (", ".join(result["missing_desired"]) or "—"))
                if result["criteria"]:
                    st.markdown("**📌 Critères de l'offre**")
                    for critere in result["criteria"]:
                        icone = {"ok": "✅", "ko": "❌"}.get(critere["status"], "❔")
                        st.markdown(f"- {icone} {critere['label']} : "
                                    f"demandé {critere['required']}, "
                                    f"toi {critere['yours']}")
                if result["gap"]:
                    st.markdown("**📚 Pour combler l'écart (gratuit) :**")
                    for item in result["gap"]:
                        if item["resource"]:
                            name, url = item["resource"]
                            st.markdown(f"- **{item['skill']}** → [{name}]({url})")
                        else:
                            st.markdown(f"- **{item['skill']}**")
                st.caption("Analyse par catalogue de compétences et synonymes — "
                           "indicative, à croiser avec la lecture complète de l'offre. "
                           "Ton CV n'est ni enregistré ni envoyé à un service externe.")

# ---------------------------------------------------------------------------
# Onglet 2 — V1 : offres d'exemple classées
# ---------------------------------------------------------------------------
with tab_exemples:
    sample = json.loads((BASE / "data" / "sample_profile.json").read_text(encoding="utf-8"))
    st.info("Profil d'exemple fictif : remplace-le par tes vraies compétences.")
    skills_text = st.text_area(
        "Tes compétences (une par ligne)",
        value="\n".join(sample["skills"]),
        height=160,
    )
    min_score = st.slider("Score minimum à afficher", 0, 100, 30, step=10)

    skills = [s.strip() for s in skills_text.splitlines() if s.strip()]
    ranked = [j for j in match_jobs(skills, load_jobs()) if j["score"] >= min_score]

    if not ranked:
        st.warning("Aucune offre au-dessus du score minimum. "
                   "Ajoute des compétences ou baisse le seuil.")
    else:
        st.subheader(f"Top {len(ranked)} offres pour toi")
        table = pd.DataFrame([{
            "Offre": j["title"],
            "Entreprise": j["company"],
            "Lieu": j["location"],
            "Match": f"{j['score']} %",
            "Compétences manquantes": ", ".join(j["missing"]) or "Aucune 🎉",
        } for j in ranked])
        st.dataframe(table, width="stretch", hide_index=True)

        top = ranked[0]
        st.subheader(f"🔍 Skill Gap — {top['title']} ({top['score']} %)")
        col1, col2 = st.columns(2)
        with col1:
            st.markdown("**✅ Tu as déjà :** " + (", ".join(top["matched"]) or "—"))
        with col2:
            st.markdown("**❌ Il te manque :** "
                        + (", ".join(top["missing"]) or "Rien — postule !"))
        if top["missing"]:
            st.markdown("**📚 Pour combler l'écart :**")
            for item in skill_gap(top):
                if item["resource"]:
                    name, url = item["resource"]
                    st.markdown(f"- **{item['skill']}** → [{name}]({url})")
                else:
                    st.markdown(f"- **{item['skill']}**")

        st.download_button(
            "⬇️ Télécharger les résultats (CSV)",
            data=table.to_csv(index=False).encode("utf-8"),
            file_name="job_matches.csv",
            mime="text/csv",
        )
    st.caption("Offres d'exemple à but de démonstration — pour une offre réelle, "
               "utilise l'onglet « Analyser une offre réelle ».")
