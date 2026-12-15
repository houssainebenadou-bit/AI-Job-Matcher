"""Lecture d'une offre depuis son URL (option « coller le lien »).

Sécurité : seuls http/https publics sont acceptés. Les adresses privées,
locales ou réservées sont refusées (protection SSRF), y compris après
redirection. Taille et temps de lecture sont limités. Si le site bloque
la lecture automatique (LinkedIn, Indeed…), l'utilisateur colle le texte.
"""

import html
import ipaddress
import json
import re
import socket
import urllib.request
from urllib.parse import urlparse

MAX_BYTES = 1_000_000
TIMEOUT = 8
USER_AGENT = "AI-Job-Matcher/2.1 (+https://ai-job-matcher-ma.vercel.app)"


class OfferFetchError(Exception):
    pass


def _host_is_public(hostname: str) -> bool:
    try:
        infos = socket.getaddrinfo(hostname, None)
    except socket.gaierror:
        return False
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if (ip.is_private or ip.is_loopback or ip.is_link_local
                or ip.is_reserved or ip.is_multicast or ip.is_unspecified):
            return False
    return bool(infos)


def validate_url(url: str) -> str:
    url = (url or "").strip()
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise OfferFetchError("Lien invalide : colle l'adresse complète de l'offre "
                              "(commençant par https://).")
    if not _host_is_public(parsed.hostname):
        raise OfferFetchError("Ce lien ne peut pas être lu automatiquement. "
                              "Colle le texte de l'offre à la place.")
    return url


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        validate_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def extract_html_text(page_html: str) -> str:
    """Texte utile d'une page d'offre : JSON-LD JobPosting si présent,
    sinon le texte visible sans scripts/styles/navigation."""
    for block in re.findall(
            r'<script[^>]+type="application/ld\+json"[^>]*>(.*?)</script>',
            page_html, flags=re.S | re.I):
        try:
            data = json.loads(html.unescape(block.strip()))
        except (ValueError, TypeError):
            continue
        items = data if isinstance(data, list) else [data]
        for item in items:
            if isinstance(item, dict) and item.get("@type") == "JobPosting":
                parts = [item.get("title", ""), item.get("description", ""),
                         item.get("qualifications", ""), item.get("skills", "")]
                text = _clean(" ".join(str(p) for p in parts if p))
                if len(text) > 40:
                    return text
    body = re.sub(r"<(script|style|nav|footer|header|noscript)[^>]*>.*?</\1>",
                  " ", page_html, flags=re.S | re.I)
    return _clean(body)


def _clean(text: str) -> str:
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def fetch_offer_text(url: str) -> str:
    """Télécharger la page de l'offre et retourner son texte utile."""
    url = validate_url(url)
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT,
                                                    "Accept-Language": "fr,en"})
    opener = urllib.request.build_opener(_SafeRedirectHandler())
    try:
        with opener.open(request, timeout=TIMEOUT) as response:
            content_type = response.headers.get_content_type()
            if content_type not in ("text/html", "text/plain",
                                    "application/xhtml+xml"):
                raise OfferFetchError(
                    "Ce lien ne mène pas à une page d'offre lisible. "
                    "Colle le texte de l'offre à la place.")
            raw = response.read(MAX_BYTES + 1)
            charset = response.headers.get_content_charset() or "utf-8"
    except OfferFetchError:
        raise
    except Exception:
        raise OfferFetchError(
            "Impossible de lire ce lien automatiquement (site protégé ?). "
            "Colle le texte de l'offre à la place.")
    text = extract_html_text(raw[:MAX_BYTES].decode(charset, errors="replace"))
    if len(text) < 80:
        raise OfferFetchError(
            "La page lue ne contient pas assez de texte d'offre. "
            "Colle le texte de l'offre à la place.")
    return text
