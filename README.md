# AI Job Matcher + Skill Gap

[![CI](https://github.com/houssainebenadou-bit/AI-Job-Matcher/actions/workflows/ci.yml/badge.svg)](https://github.com/houssainebenadou-bit/AI-Job-Matcher/actions/workflows/ci.yml)

Application qui compare le CV d'un candidat à une offre d'emploi :
score de compatibilité, compétences présentes et manquantes (avec une
ressource gratuite pour chacune), niveaux de langues, expérience et
diplôme. L'analyse de base ne demande aucune clé API : le CV est
traité en mémoire, rien n'est enregistré. Une analyse approfondie
par IA (Google Gemini) est proposée en option, uniquement si
l'utilisateur la coche (voir ci-dessous).

## ▶️ Démo en ligne

**https://ai-job-matcher-ma.vercel.app** — version web Flask,
toujours en ligne : dépose ton CV (PDF), colle une offre, obtiens ton
score, sans rien installer.

## Ce que fait la V2

- **Analyser une offre réelle** : dépose ton CV (PDF, 15 pages max) ou
  colle son texte, colle le texte d'une offre (Indeed, LinkedIn,
  Rekrute…) ou son lien, et obtiens ton **score de compatibilité**.
- **Coller le lien de l'offre** : le site essaie de lire la page
  automatiquement (données structurées JobPosting ou texte visible) ;
  si le site bloque la lecture, coller le texte reste possible.
  Protection SSRF : seuls les liens publics http/https (ports 80/443)
  sont lus, l'IP est vérifiée avant connexion (anti DNS rebinding).
- **Obligatoires vs souhaitées** : les compétences marquées
  « souhaité / un plus / apprécié » dans l'offre sont affichées à part
  et pèsent moitié moins que les obligatoires dans le score.
- **Critères au-delà des compétences** : niveaux de langues (B1, B2,
  courant…), années d'expérience et diplôme minimum exigé (Bac+3,
  Master…) détectés dans l'offre et comparés au CV.
  Score global = compétences 70 % + critères 30 % quand des critères
  sont détectés.
- **Analyse approfondie par IA (optionnelle)** : en cochant la case
  prévue, le CV et l'offre sont envoyés à Google Gemini, qui renvoie
  un résumé, les points forts, les écarts, 3 actions concrètes et les
  compétences implicites de l'offre. Sans la case, rien ne quitte le
  serveur. Configuration : variable d'environnement
  `GEMINI_API_KEY` (clé Google AI Studio, jamais dans le code) et
  `GEMINI_MODEL` optionnelle (défaut : `gemini-3.5-flash-lite`).
  Le niveau gratuit de Gemini a un quota limité : en cas de
  dépassement, un message l'indique et l'analyse par catalogue
  reste affichée.
- **Suivi de candidatures** : chaque offre analysée peut être
  enregistrée dans le navigateur (localStorage, rien côté serveur)
  avec son score, sa date et un statut (À postuler, Postulé,
  Entretien, Refusé, Accepté).
- **Catalogue de compétences** (`data/skills.json`, source unique) :
  une centaine de compétences fréquentes dans les offres marocaines
  (informatique, data/cloud, gestion, commerce, administratif,
  langues), détectées dans le texte libre avec leurs variantes
  d'écriture (« MySQL » → SQL, « English » → Anglais).

## Ce que faisait la V1 (toujours incluse, onglet « Offres d'exemple »)

- **Matching** : le score est la part des compétences requises que le
  candidat possède déjà (`matcher.py`, Python pur, sans clé API).
- **Skill Gap** : compétences manquantes de la meilleure offre, avec
  une ressource gratuite pour chacune.
- **8 offres d'exemple** (`data/jobs.json`) et un **profil d'exemple
  fictif** (`data/sample_profile.json`, aucune donnée personnelle).
- **Export CSV** des résultats et filtre par score minimum.

## Lancer le projet

Version web (Flask + HTML/CSS/JavaScript, celle déployée sur Vercel) :

```bash
pip install -r requirements.txt
python3 app.py
# puis ouvrir http://127.0.0.1:5000
# mode debug local : FLASK_DEBUG=1 python3 app.py
```

Version Streamlit :

```bash
pip install -r requirements-streamlit.txt
streamlit run streamlit_app.py
```

Version légère, sans aucune installation (Python standard seul) :

```bash
python3 app_lite.py
# puis ouvrir http://127.0.0.1:8000
```

Test du moteur seul :

```bash
python3 matcher.py
# Résultat attendu : Support Technique (Errachidia) et Téléconseiller
# (Meknès) à 100 %, puis Assistant Data / BI à 75 %
# (il ne manque que Power BI).
```

## Tests

```bash
pip install -r requirements.txt -r requirements-dev.txt
pytest -q        # suite complète
ruff check .     # lint
```

La CI GitHub Actions (`.github/workflows/ci.yml`) lance pytest et ruff
sur chaque push et pull request, en Python 3.12.

## Méthode de matching

Le score par défaut est un **matching par règles**, pas un modèle
d'apprentissage automatique : un catalogue d'une centaine de compétences
(`data/skills.json`) est recherché dans le texte du CV et de l'offre, et
le score est la part des compétences requises détectées (les
compétences « souhaitées » pèsent moitié moins ; langues, expérience et
diplôme comptent pour 30 % quand ils sont détectés). L'**analyse Gemini
est optionnelle** et désactivée par défaut : elle n'intervient que si
l'utilisateur coche la case, auquel cas le CV et l'offre sont envoyés à
Google. Le nom « AI » du projet renvoie à cette analyse optionnelle, pas
au moteur de score de base.

## Construction et rôle de l'IA

Ce projet a été développé avec une assistance IA importante. Le
propriétaire a défini le produit (côté candidat d'abord), les choix du
catalogue de compétences orienté offres marocaines et les priorités ;
il teste la démo et décide des publications. Le code a été en grande
partie généré puis relu, corrigé et testé (suite pytest et lint en CI).
C'est donc une réalisation assistée par IA, dirigée et validée par son
auteur, et non du code entièrement écrit à la main.

## Limites connues

- **Analyse par catalogue par défaut** : seules les compétences de
  `data/skills.json` sont détectées ; une compétence absente du
  catalogue (ou formulée de façon inhabituelle) ne comptera pas.
  L'analyse IA optionnelle (Gemini) comprend mieux les formulations
  libres, mais elle peut se tromper ou inventer : ses conseils sont
  indicatifs, comme les scores, à croiser avec la lecture de l'offre.
- **Quota IA gratuit** : l'analyse Gemini dépend du quota gratuit de
  la clé configurée ; une fois atteint, elle est indisponible
  jusqu'au renouvellement (l'analyse par catalogue reste active).
- **Lecture par lien partielle** : les grandes plateformes
  (LinkedIn, Indeed…) bloquent souvent la lecture automatique ;
  dans ce cas, coller le texte de l'offre reste la méthode fiable.
- **Niveaux de langues approximatifs** : « courant » ≈ C1,
  « bon niveau » ≈ B2 ; un niveau non écrit dans le CV est affiché
  « non précisé », pas deviné.
- **Expérience et diplôme** : détectés seulement s'ils sont écrits
  explicitement (« 2 ans d'expérience », « Bac+3 ») ; les dates
  d'emploi du CV ne sont pas converties en années d'expérience.
- **Rate limit en mémoire** : 20 analyses/minute/IP, réinitialisé à
  chaque redémarrage de l'instance serverless.
- **PDF scannés** : un CV en image (sans texte extractible) ne peut
  pas être lu ; coller le texte à la place.

## Roadmap

1. ~~Extraction automatique des compétences depuis un CV (PDF).~~ ✅ V2
2. ~~Extraction des compétences des descriptions d'offres.~~ ✅ V2
3. ~~Démo publique en ligne.~~ ✅ https://ai-job-matcher-ma.vercel.app
4. ~~Suivi des candidatures par offre.~~ ✅ (navigateur)
5. Côté entreprises : publier une offre et classer les candidats reçus.

## Structure

```
ai-job-matcher-v1/
├── app.py                      # Version web Flask (déployée sur Vercel)
├── gemini_analyse.py           # Analyse IA optionnelle (Gemini, stdlib)
├── streamlit_app.py            # Version Streamlit (V1 + V2)
├── app_lite.py                 # Interface web légère, Python standard seul
├── matcher.py                  # Moteur de matching et d'analyse (testable seul)
├── offer_fetch.py              # Lecture d'offre par URL (protection SSRF)
├── api/
│   └── index.py                # Point d'entrée Vercel
├── templates/
│   └── index.html              # Page de la version Flask
├── static/
│   ├── style.css
│   └── script.js
├── tests/
│   ├── test_matcher.py         # Moteur : matching, critères, catalogue
│   ├── test_offer_fetch.py     # Lecture URL : extraction, SSRF, mocks
│   ├── test_web.py             # Flask : routes, PDF, rate limit
│   └── test_gemini.py          # Analyse IA (API simulée)
├── data/
│   ├── skills.json             # Catalogue de compétences (source unique)
│   ├── jobs.json               # 8 offres d'exemple
│   └── sample_profile.json     # Profil d'exemple fictif
├── requirements.txt            # Flask + pypdf (Vercel)
├── requirements-streamlit.txt  # streamlit, pandas, pypdf
├── requirements-dev.txt        # pytest, ruff
└── .github/workflows/ci.yml    # CI : pytest + ruff, Python 3.12
```

## Remerciements

Merci à **Youness Eddahby** pour ses contributions au design et à
certaines fonctionnalités, apportées via les pull requests
[#1](https://github.com/houssainebenadou-bit/AI-Job-Matcher/pull/1),
[#2](https://github.com/houssainebenadou-bit/AI-Job-Matcher/pull/2) et
[#3](https://github.com/houssainebenadou-bit/AI-Job-Matcher/pull/3)
(fusionnées le 19 décembre 2026).

## Qui est derrière ?

AI Job Matcher est un projet d'**El Houssaine Benadou**, construit avec
une assistance IA importante (voir la section sur la construction plus
haut) et testé en CI à chaque modification. Un bug, une compétence
manquante au catalogue, une idée ? Un e-mail à
[houssainebenadou@gmail.com](mailto:houssainebenadou@gmail.com) ou un
tour sur [github.com/houssainebenadou-bit](https://github.com/houssainebenadou-bit).

© 2026 El Houssaine Benadou. Aucun fichier de licence n'est joint à ce
dépôt : merci de contacter l'auteur avant toute réutilisation du code.
