# AI Job Matcher + Skill Gap

Application qui classe des offres d'emploi selon les compétences d'un
candidat, et indique pour chaque offre les compétences manquantes et où
les apprendre gratuitement.

## Ce que fait la V1

- **Matching** : le score est la part des compétences requises que le
  candidat possède déjà (`matcher.py`, Python pur, sans clé API).
  Une petite table de synonymes reconnaît par exemple « MySQL » comme
  « SQL » et « English » comme « Anglais ».
- **Skill Gap** : compétences manquantes de la meilleure offre, avec une
  ressource gratuite pour chacune (documentation Python, SQLBolt, MDN…).
- **8 offres d'exemple** (`data/jobs.json`) et un **profil d'exemple
  fictif** (`data/sample_profile.json`, aucune donnée personnelle),
  à remplacer par ses propres compétences.
- **Export CSV** des résultats et filtre par score minimum.

## Lancer le projet

Version complète (Streamlit) :

```bash
pip install -r requirements.txt
streamlit run app.py
```

Version légère, sans aucune installation (Python standard seul) :

```bash
python3 app_lite.py
# puis ouvrir http://127.0.0.1:8000
```

Test du moteur seul (sans Streamlit) :

```bash
python3 matcher.py
# Résultat attendu : Support Technique (Errachidia) et Téléconseiller
# (Meknès) à 100 %, puis Assistant Data / BI à 75 %
# (il ne manque que Power BI).
```

## Roadmap

1. Extraction automatique des compétences depuis un CV (PDF).
2. Flux d'offres réel au lieu des 8 exemples.
3. Extraction des compétences des descriptions d'offres (NLP).
4. Suivi des candidatures par offre.

## Structure

```
ai-job-matcher-v1/
├── app.py                  # Interface Streamlit
├── app_lite.py             # Interface web légère, Python standard seul
├── matcher.py              # Matching + skill gap (testable sans Streamlit)
├── requirements.txt        # streamlit, pandas (version Streamlit seulement)
└── data/
    ├── jobs.json           # 8 offres d'exemple
    └── sample_profile.json # Profil d'exemple fictif
```
