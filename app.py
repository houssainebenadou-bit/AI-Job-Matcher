"""AI Job Matcher + Skill Gap — V1 (Streamlit).

Lancer :  pip install -r requirements.txt
           streamlit run app.py
"""

import json
from pathlib import Path

import pandas as pd
import streamlit as st

from matcher import load_jobs, match_jobs, skill_gap

BASE = Path(__file__).parent
st.set_page_config(page_title="AI Job Matcher + Skill Gap", page_icon="🎯", layout="wide")
st.title("🎯 AI Job Matcher + Skill Gap")
st.caption("Colle tes compétences, découvre les offres qui te correspondent "
           "et ce qu'il te manque pour chacune.")

sample = json.loads((BASE / "data" / "sample_profile.json").read_text(encoding="utf-8"))

with st.sidebar:
    st.header("Ton profil")
    st.info("Profil d'exemple fictif : remplace-le par tes vraies compétences.")
    skills_text = st.text_area(
        "Tes compétences (une par ligne)",
        value="\n".join(sample["skills"]),
        height=200,
    )
    min_score = st.slider("Score minimum à afficher", 0, 100, 30, step=10)

skills = [s.strip() for s in skills_text.splitlines() if s.strip()]
jobs = load_jobs()
ranked = [j for j in match_jobs(skills, jobs) if j["score"] >= min_score]

if not ranked:
    st.warning("Aucune offre au-dessus du score minimum. Ajoute des compétences ou baisse le seuil.")
    st.stop()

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
    st.markdown("**❌ Il te manque :** " + (", ".join(top["missing"]) or "Rien — postule !"))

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
st.caption("Offres d'exemple à but de démonstration — "
           "à remplacer par un flux d'offres réel en V2.")
