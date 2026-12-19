"""Lecture d'une offre depuis son URL (option « coller le lien »).

Sécurité (protection SSRF / DNS rebinding) :
- seuls http/https sur les ports 80/443 sont acceptés ;
- le nom d'hôte est résolu une seule fois, chaque IP obtenue doit
  être publique (ip.is_global), les IPv6 « IPv4-mapped » sont
  refusées, puis la connexion se fait directement à l'IP vérifiée
  (avec le bon en-tête Host et le SNI TLS pour le certificat) — un
  attaquant ne peut donc pas faire pointer le DNS vers une adresse
  interne entre la vérification et la connexion ;
- redirections suivies manuellement (5 max), chacune revalidée et
  rerésolue de la même façon ;
- timeout global sur toute l'opération et taille de réponse limitée.

Si le site bloque la lecture automatique (LinkedIn, Indeed…),
l'utilisateur colle le texte de l'offre à la place.
"""

import codecs
import html
import http.client
import ipaddress
import json
import re
import socket
import ssl
import time
import zlib
from urllib.parse import urljoin, urlparse

MAX_BYTES = 1_000_000
TIMEOUT = 8            # timeout d'une étape (connexion, lecture…)
TOTAL_TIMEOUT = 12     # timeout global, redirections comprises
MAX_REDIRECTS = 5
USER_AGENT = "AI-Job-Matcher/2.1 (+https://ai-job-matcher-ma.vercel.app)"
_ALLOWED_CONTENT_TYPES = ("text/html", "text/plain", "application/xhtml+xml")


class OfferFetchError(Exception):
    """Erreur de lecture d'URL, avec message affichable en français."""


def _is_public_ip(ip) -> bool:
    """True si l'IP est publique routable (refuse privé/local/réservé
    et les IPv6 encapsulant une IPv4, ex. ::ffff:127.0.0.1)."""
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        return False
    return ip.is_global


def _resolve_public_ips(hostname: str, port: int):
    """Résoudre un hôte une fois et ne garder que des IP publiques.

    Lève OfferFetchError si la résolution échoue ou si une seule des
    IP obtenues n'est pas publique (réponse DNS mixte suspecte).
    """
    # Hôte déjà sous forme d'IP littérale : pas de DNS.
    try:
        literal = ipaddress.ip_address(hostname)
    except ValueError:
        literal = None
    if literal is not None:
        if not _is_public_ip(literal):
            raise OfferFetchError(
                "Ce lien ne peut pas être lu automatiquement. "
                "Colle le texte de l'offre à la place.")
        return [str(literal)]

    try:
        # Nom internationalisé -> forme ASCII (punycode) pour le DNS,
        # l'en-tête Host et le SNI TLS.
        ascii_hostname = hostname.encode("idna").decode("ascii")
        infos = socket.getaddrinfo(ascii_hostname, port,
                                   proto=socket.IPPROTO_TCP)
    except (socket.gaierror, UnicodeError):
        raise OfferFetchError(
            "Impossible de lire ce lien automatiquement (site protégé ?). "
            "Colle le texte de l'offre à la place.") from None
    ips = []
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if not _is_public_ip(ip):
            raise OfferFetchError(
                "Ce lien ne peut pas être lu automatiquement. "
                "Colle le texte de l'offre à la place.")
        if str(ip) not in ips:
            ips.append(str(ip))
    if not ips:
        raise OfferFetchError(
            "Impossible de lire ce lien automatiquement (site protégé ?). "
            "Colle le texte de l'offre à la place.")
    return ips


def _parse_and_check(url: str):
    """Valider schéma/port/identifiants ; retourne (parsed, port)."""
    url = (url or "").strip()
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise OfferFetchError(
            "Lien invalide : colle l'adresse complète de l'offre "
            "(commençant par https://).")
    if parsed.username or parsed.password:
        raise OfferFetchError(
            "Ce lien ne peut pas être lu automatiquement. "
            "Colle le texte de l'offre à la place.")
    default_port = 443 if parsed.scheme == "https" else 80
    try:
        port = parsed.port or default_port
    except ValueError:
        raise OfferFetchError(
            "Lien invalide : colle l'adresse complète de l'offre "
            "(commençant par https://).") from None
    if port not in (80, 443) or port != default_port:
        raise OfferFetchError(
            "Ce lien ne peut pas être lu automatiquement. "
            "Colle le texte de l'offre à la place.")
    return parsed, port


def validate_url(url: str) -> str:
    """Valider une URL d'offre (schéma, port, IP publique) ; la retourne."""
    parsed, port = _parse_and_check(url)
    _resolve_public_ips(parsed.hostname, port)
    return (url or "").strip()


def _remaining(deadline: float) -> float:
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise OfferFetchError(
            "La lecture du lien a pris trop de temps. "
            "Colle le texte de l'offre à la place.")
    return min(remaining, TIMEOUT)


def _fetch_once(parsed, port: int, ip: str, deadline: float):
    """Une requête HTTP(S) vers l'IP déjà vérifiée.

    Retourne (status, en-têtes en minuscules, corps en octets).
    Le nom d'hôte d'origine sert pour l'en-tête Host et le SNI TLS,
    donc le certificat reste vérifié normalement.
    """
    timeout = _remaining(deadline)
    ascii_hostname = parsed.hostname.encode("idna").decode("ascii")
    sock = socket.create_connection((ip, port), timeout=timeout)
    try:
        if parsed.scheme == "https":
            context = ssl.create_default_context()
            sock = context.wrap_socket(sock, server_hostname=ascii_hostname)
        sock.settimeout(_remaining(deadline))
        connection = http.client.HTTPConnection(ascii_hostname, port,
                                                timeout=timeout)
        connection.sock = sock
        path = parsed.path or "/"
        if parsed.query:
            path += "?" + parsed.query
        connection.request("GET", path, headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,text/plain",
            "Accept-Language": "fr,en",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "close",
        })
        response = connection.getresponse()
        body = response.read(MAX_BYTES + 1)
        headers = {name.lower(): value
                   for name, value in response.getheaders()}
        return response.status, headers, body
    finally:
        try:
            sock.close()
        except OSError:
            pass


def _decode_body(body: bytes, headers: dict) -> str:
    """Décoder le corps : décompression bornée, charset validé.

    Un charset inconnu ou invalide retombe sur UTF-8 au lieu de lever
    LookupError (qui donnait une erreur 500 côté web).
    """
    encoding = headers.get("content-encoding", "").strip().lower()
    if encoding in ("gzip", "deflate"):
        # wbits=31 : gzip ; wbits=-15 : deflate brut (repli fréquent).
        for wbits in ((31,) if encoding == "gzip" else (15, -15)):
            try:
                body = zlib.decompressobj(wbits).decompress(
                    body, MAX_BYTES + 1)
                break
            except zlib.error:
                continue
    charset = "utf-8"
    match = re.search(r"charset=[\"']?([\w-]+)",
                      headers.get("content-type", ""), flags=re.I)
    if match:
        try:
            charset = codecs.lookup(match.group(1)).name
        except LookupError:
            charset = "utf-8"
    return body[:MAX_BYTES].decode(charset, errors="replace")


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
    deadline = time.monotonic() + TOTAL_TIMEOUT
    current_url = (url or "").strip()
    for _ in range(MAX_REDIRECTS + 1):
        parsed, port = _parse_and_check(current_url)
        ips = _resolve_public_ips(parsed.hostname, port)
        last_error = None
        status = headers = body = None
        for ip in ips:
            try:
                status, headers, body = _fetch_once(parsed, port, ip, deadline)
                break
            except OfferFetchError:
                raise
            except (OSError, http.client.HTTPException) as exc:
                last_error = exc
        if status is None:
            raise OfferFetchError(
                "Impossible de lire ce lien automatiquement "
                "(site protégé ?). Colle le texte de l'offre à la place."
            ) from last_error
        _remaining(deadline)  # timeout global, même après la lecture

        if status in (301, 302, 303, 307, 308) and headers.get("location"):
            current_url = urljoin(current_url, headers["location"])
            continue
        if status != 200:
            raise OfferFetchError(
                "Impossible de lire ce lien automatiquement "
                "(site protégé ?). Colle le texte de l'offre à la place.")

        content_type = (headers.get("content-type", "")
                        .split(";")[0].strip().lower())
        if content_type and content_type not in _ALLOWED_CONTENT_TYPES:
            raise OfferFetchError(
                "Ce lien ne mène pas à une page d'offre lisible. "
                "Colle le texte de l'offre à la place.")
        text = extract_html_text(_decode_body(body, headers))
        if len(text) < 80:
            raise OfferFetchError(
                "La page lue ne contient pas assez de texte d'offre. "
                "Colle le texte de l'offre à la place.")
        return text
    raise OfferFetchError(
        "Ce lien redirige trop de fois. "
        "Colle le texte de l'offre à la place.")
