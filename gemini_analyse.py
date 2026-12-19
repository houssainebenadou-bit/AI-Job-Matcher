"""Analyse approfondie optionnelle par IA (Google Gemini).

Contrairement à l'analyse par catalogue (matcher.py, 100 % locale),
cette analyse envoie le texte du CV et de l'offre à Google : elle ne
doit donc être lancée que si l'utilisateur l'a explicitement demandée
(case cochée dans le formulaire).

Configuration par variables d'environnement uniquement :
- GEMINI_API_KEY : clé API Google AI Studio (jamais dans le code).
- GEMINI_MODEL   : modèle à utiliser (défaut : gemini-3.5-flash-lite).

Bibliothèque standard seule (urllib), aucune dépendance ajoutée.
"""

import json
import os
import urllib.error
import urllib.request

API_URL = ("https://generativelanguage.googleapis.com/v1beta/models/"
           "{model}:generateContent")
DEFAULT_MODEL = "gemini-3.5-flash-lite"
# Si le modèle par défaut n'est pas disponible pour la clé (404), on
# essaie ces modèles gratuits courants, dans l'ordre.
FALLBACK_MODELS = ("gemini-3.8-flash",)
TIMEOUT = 15  # secondes par modèle (limite fonction Vercel)
MAX_INPUT_CHARS = 8000  # par texte (CV et offre), pour borner le coût
MAX_ITEMS = 6  # éléments max par liste retournée
MAX_ITEM_CHARS = 300
MAX_RESUME_CHARS = 1200


class GeminiError(Exception):
    """Erreur d'analyse IA, avec un message affichable à l'utilisateur.

    Le message ne contient jamais la clé API ni le corps brut de la
    réponse d'erreur de Google.
    """


def _clean_list(value, limit=MAX_ITEMS):
    """Valider une liste de chaînes : types, nombre et longueur bornés."""
    if not isinstance(value, list):
        return []
    items = []
    for item in value:
        if isinstance(item, str) and item.strip():
            items.append(item.strip()[:MAX_ITEM_CHARS])
        if len(items) >= limit:
            break
    return items


def _parse_response(payload):
    """Extraire et valider le JSON d'analyse de la réponse Gemini."""
    try:
        parts = payload["candidates"][0]["content"]["parts"]
        # La réponse peut être découpée en plusieurs morceaux.
        text = "".join(part.get("text", "") for part in parts
                       if isinstance(part, dict))
    except (KeyError, IndexError, TypeError, AttributeError):
        raise GeminiError(
            "L'analyse IA n'a pas renvoyé de résultat exploitable. "
            "Réessaie dans un moment.") from None
    if not isinstance(text, str):
        raise GeminiError(
            "L'analyse IA n'a pas renvoyé de résultat exploitable. "
            "Réessaie dans un moment.")
    # Retirer d'éventuelles balises de code Markdown autour du JSON.
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[-1]
        if cleaned.rstrip().endswith("```"):
            cleaned = cleaned.rstrip()[:-3]
    try:
        data = json.loads(cleaned)
    except ValueError:
        raise GeminiError(
            "L'analyse IA n'a pas renvoyé de résultat exploitable. "
            "Réessaie dans un moment.") from None
    if not isinstance(data, dict):
        raise GeminiError(
            "L'analyse IA n'a pas renvoyé de résultat exploitable. "
            "Réessaie dans un moment.")
    resume = data.get("resume")
    return {
        "resume": (resume.strip()[:MAX_RESUME_CHARS]
                   if isinstance(resume, str) else ""),
        "points_forts": _clean_list(data.get("points_forts")),
        "ecarts": _clean_list(data.get("ecarts")),
        "conseils": _clean_list(data.get("conseils"), limit=3),
        "competences_implicites": _clean_list(
            data.get("competences_implicites")),
    }


def _prompt(cv_text, offer_text, score_info):
    """Prompt français demandant un JSON strict, rien d'autre."""
    contexte = ""
    if score_info:
        contexte = (
            "\nAnalyse automatique déjà faite (par catalogue de "
            f"compétences) : score {score_info.get('score')} %, "
            f"compétences présentes : "
            f"{', '.join(score_info.get('matched') or []) or 'aucune'} ; "
            f"manquantes : "
            f"{', '.join(score_info.get('missing') or []) or 'aucune'}.\n")
    return (
        "Tu es un conseiller en recrutement au Maroc. Compare ce CV à "
        "cette offre d'emploi et réponds UNIQUEMENT avec un objet JSON "
        "valide, sans texte avant ni après, avec exactement ces clés :\n"
        '- "resume" : 2 à 3 phrases sur l\'adéquation globale.\n'
        '- "points_forts" : liste des atouts du candidat pour ce poste.\n'
        '- "ecarts" : liste des écarts importants par rapport à l\'offre.\n'
        '- "conseils" : exactement 3 actions concrètes pour améliorer '
        "ses chances (formation, reformulation du CV, préparation…).\n"
        '- "competences_implicites" : compétences que la formulation de '
        "l'offre sous-entend sans les nommer explicitement.\n"
        "Réponds en français, de façon concrète et honnête, sans "
        "inventer d'expérience absente du CV."
        f"{contexte}\n--- CV ---\n{cv_text[:MAX_INPUT_CHARS]}\n"
        f"\n--- OFFRE D'EMPLOI ---\n{offer_text[:MAX_INPUT_CHARS]}"
    )


def analyse_ia(cv_text, offer_text, score_info=None):
    """Analyse approfondie CV/offre par Gemini. Lève GeminiError sinon.

    Retourne un dict : resume, points_forts, ecarts, conseils (3),
    competences_implicites.
    """
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise GeminiError(
            "Analyse IA non configurée sur ce serveur. L'analyse par "
            "catalogue ci-dessus reste disponible.")
    configured = os.environ.get("GEMINI_MODEL", "").strip()
    models = [configured] if configured else [DEFAULT_MODEL,
                                               *FALLBACK_MODELS]
    body = json.dumps({
        "contents": [{"parts": [{"text": _prompt(cv_text, offer_text,
                                                  score_info)}]}],
        "generationConfig": {"responseMimeType": "application/json"},
    }).encode("utf-8")
    last_code = None
    for model in models:
        request = urllib.request.Request(
            API_URL.format(model=model), data=body, method="POST",
            headers={"Content-Type": "application/json",
                     "x-goog-api-key": api_key})
        try:
            with urllib.request.urlopen(request,
                                        timeout=TIMEOUT) as response:
                payload = json.loads(response.read().decode("utf-8"))
            return _parse_response(payload)
        except urllib.error.HTTPError as exc:
            if exc.code == 429:
                raise GeminiError(
                    "Quota gratuit de l'IA atteint pour le moment. "
                    "Réessaie plus tard ; l'analyse par catalogue "
                    "ci-dessus reste valable.") from None
            last_code = exc.code
            if exc.code not in (404, 500, 503):
                break  # autre erreur : changer de modèle n'aidera pas
            # 404 modèle indisponible, 500/503 modèle surchargé :
            # on essaie le modèle suivant.
        except (urllib.error.URLError, TimeoutError, OSError):
            last_code = "réseau/délai"
            continue  # modèle suivant si disponible
        except ValueError:
            raise GeminiError(
                "L'analyse IA n'a pas renvoyé de résultat exploitable. "
                "Réessaie dans un moment.") from None
    # Code HTTP seulement (jamais le corps brut ni la clé) : il aide
    # le propriétaire à diagnostiquer (404 modèle, 401/403 clé…).
    raise GeminiError(
        f"L'analyse IA a échoué (erreur Google {last_code}). "
        "Réessaie dans un moment.")

