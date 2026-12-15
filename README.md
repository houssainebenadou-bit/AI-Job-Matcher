# AI Job Matcher + Skill Gap

Application qui classe des offres d'emploi selon les compétences d'un
candidat, et indique pour chaque offre les compétences manquantes et où
les apprendre gratuitement.

## ▶️ Démo en ligne

**https://ai-job-matcher-ma.vercel.app** — version web Flask, toujours en ligne : dépose ton CV (PDF), colle une offre, obtiens ton score, sans rien installer.

## Ce que fait la V2

- **Analyser une offre réelle** : dépose ton CV (PDF) ou colle son texte,
  colle le texte d'une offre (Indeed, LinkedIn, Rekrute…), et obtiens ton
  **score de compatibilité**, les compétences que tu as déjà et celles qui
  te manquent, avec une ressource gratuite pour chacune. Le CV est traité
  en mémoire pendant la session : rien n'est enregistré ni envoyé à un
  service externe.
- **Coller le lien de l'offre** : le site essaie de lire la page
  automatiquement (données structurées JobPosting ou texte visible) ;
  si le site bloque la lecture, coller le texte reste possible.
  Liens privés/locaux refusés (protection SSRF).
- **Critères au-delà des compétences** : niveaux de langues (B1, B2,
  courant…), années d'expérience et diplôme (Bac+3, Master…) détectés
  dans l'offre et comparés au CV. Score global = compétences 70 % +
  critères 30 % quand des critères sont détectés.
- **Catalogue de compétences** (`matcher.py`) : une soixantaine de
  compétences fréquentes dans les offres marocaines (informatique, gestion,
  commerce, administratif, langues), détectées dans le texte libre avec
  leurs variantes d'écriture (« MySQL » → SQL, « English » → Anglais),
  sans clé API.

## Ce que faisait la V1 (toujours incluse, onglet « Offres d'exemple »)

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

Version web (Flask + HTML/CSS/JavaScript, celle déployée sur Vercel) :

```bash
pip install -r requirements.txt
python3 app.py
# puis ouvrir http://127.0.0.1:5000
```

Version Streamlit :

```bash
pip install -r requirements.txt
streamlit run streamlit_app.py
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

1. ~~Extraction automatique des compétences depuis un CV (PDF).~~ ✅ V2
2. ~~Extraction des compétences des descriptions d'offres.~~ ✅ V2 (catalogue + synonymes)
3. ~~Démo publique en ligne.~~ ✅ https://ai-job-matcher-ma.vercel.app
4. Suivi des candidatures par offre.
5. Côté entreprises : publier une offre et classer les candidats reçus.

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
