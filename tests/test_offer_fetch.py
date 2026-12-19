"""Tests lecture d'offre par URL. Lancer : pytest tests/test_offer_fetch.py -q
ou simplement : python3 tests/test_offer_fetch.py"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import offer_fetch
from offer_fetch import (OfferFetchError, extract_html_text,
                         fetch_offer_text, validate_url)


def test_extract_json_ld():
    page = """<html><head><script type="application/ld+json">
    {"@type":"JobPosting","title":"Assistant data",
     "description":"<p>Python, SQL, Power BI et Excel. Anglais B2.</p>"}
    </script></head><body><nav>Menu</nav></body></html>"""
    text = extract_html_text(page)
    assert "Assistant data" in text and "Power BI" in text


def test_extract_visible_text():
    page = ("<html><body><nav>Accueil Emplois</nav><main><h1>Téléconseiller</h1>"
            "<p>Relation client, français courant, darija.</p></main>"
            "<script>var x=1;</script></body></html>")
    text = extract_html_text(page)
    assert "Téléconseiller" in text and "var x" not in text


def test_validate_url_blocks_private():
    for bad in ("http://localhost/admin", "http://127.0.0.1/",
                "http://192.168.1.1/", "file:///etc/passwd", "pas-un-lien"):
        try:
            validate_url(bad)
        except OfferFetchError:
            continue
        raise AssertionError(f"URL acceptée à tort : {bad}")



def _fake_getaddrinfo(ip):
    def fake(host, port, proto=0):
        family = offer_fetch.socket.AF_INET6 if ":" in ip else offer_fetch.socket.AF_INET
        return [(family, offer_fetch.socket.SOCK_STREAM, proto, "", (ip, port))]
    return fake


def test_validate_url_ipv6_et_privees(monkeypatch=None):
    # IPv6 publique littérale acceptée, privées et IPv4-mapped refusées.
    assert validate_url("https://[2606:4700:4700::1111]/offre")
    for bad in ("https://[::1]/", "https://[fe80::1]/",
                "https://[::ffff:127.0.0.1]/", "https://[::ffff:8.8.8.8]/",
                "http://10.0.0.5/", "http://172.16.0.1/",
                "http://169.254.1.1/", "https://8.8.8.8:8080/offre",
                "https://user:pass@8.8.8.8/offre"):
        try:
            validate_url(bad)
        except OfferFetchError:
            continue
        raise AssertionError(f"URL acceptée à tort : {bad}")


def test_validate_url_dns_prive_refuse():
    original = offer_fetch.socket.getaddrinfo
    offer_fetch.socket.getaddrinfo = _fake_getaddrinfo("192.168.1.10")
    try:
        try:
            validate_url("https://offres.exemple.ma/poste")
        except OfferFetchError:
            pass
        else:
            raise AssertionError("DNS vers IP privée accepté à tort")
    finally:
        offer_fetch.socket.getaddrinfo = original


def test_fetch_offer_text_mock():
    page = ("<html><body><main><h1>Assistant data</h1><p>Python, SQL, "
            "Power BI et Excel. Français courant, anglais B2. "
            "2 ans d'expérience, Bac+3.</p></main></body></html>")
    calls = []

    def fake_fetch_once(parsed, port, ip, deadline):
        calls.append((parsed.hostname, port, ip))
        return 200, {"content-type": "text/html; charset=utf-8"}, page.encode()

    original_dns = offer_fetch.socket.getaddrinfo
    original_fetch = offer_fetch._fetch_once
    offer_fetch.socket.getaddrinfo = _fake_getaddrinfo("93.184.216.34")
    offer_fetch._fetch_once = fake_fetch_once
    try:
        text = fetch_offer_text("https://offres.exemple.ma/poste/1")
    finally:
        offer_fetch.socket.getaddrinfo = original_dns
        offer_fetch._fetch_once = original_fetch
    assert "Assistant data" in text and "Power BI" in text
    # Connexion à l'IP résolue et vérifiée, pas au nom d'hôte.
    assert calls == [("offres.exemple.ma", 443, "93.184.216.34")]


def test_fetch_offer_text_redirection_mock():
    page = ("<html><body><p>Offre : Python, SQL, Excel, français courant. "
            "Poste basé à Rabat, débutant accepté.</p></body></html>")
    responses = [
        (302, {"location": "https://offres.exemple.ma/final"}, b""),
        (200, {"content-type": "text/html"}, page.encode()),
    ]

    def fake_fetch_once(parsed, port, ip, deadline):
        return responses.pop(0)

    original_dns = offer_fetch.socket.getaddrinfo
    original_fetch = offer_fetch._fetch_once
    offer_fetch.socket.getaddrinfo = _fake_getaddrinfo("93.184.216.34")
    offer_fetch._fetch_once = fake_fetch_once
    try:
        text = fetch_offer_text("https://offres.exemple.ma/ancien")
    finally:
        offer_fetch.socket.getaddrinfo = original_dns
        offer_fetch._fetch_once = original_fetch
    assert "Python" in text


def _fetch_with_headers(headers, body):
    def fake_fetch_once(parsed, port, ip, deadline):
        return 200, headers, body

    original_dns = offer_fetch.socket.getaddrinfo
    original_fetch = offer_fetch._fetch_once
    offer_fetch.socket.getaddrinfo = _fake_getaddrinfo("93.184.216.34")
    offer_fetch._fetch_once = fake_fetch_once
    try:
        return fetch_offer_text("https://offres.exemple.ma/poste/1")
    finally:
        offer_fetch.socket.getaddrinfo = original_dns
        offer_fetch._fetch_once = original_fetch


_PAGE = ("<html><body><main><h1>Assistant data</h1><p>Python, SQL, "
         "Power BI et Excel. Français courant, anglais B2. "
         "2 ans d'expérience, Bac+3.</p></main></body></html>")


def test_fetch_charset_inconnu_et_content_type_capitalise():
    # Avant : LookupError (500) sur charset inconnu, et rejet de
    # « Text/HTML » à cause de la casse.
    text = _fetch_with_headers(
        {"content-type": "Text/HTML; charset=charset-bidon-xyz"},
        _PAGE.encode())
    assert "Assistant data" in text and "Power BI" in text


def test_fetch_page_gzip():
    import gzip

    text = _fetch_with_headers(
        {"content-type": "text/html; charset=utf-8",
         "content-encoding": "gzip"},
        gzip.compress(_PAGE.encode()))
    assert "Assistant data" in text and "Power BI" in text


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"✓ {name}")
    print("Tous les tests URL passent.")
