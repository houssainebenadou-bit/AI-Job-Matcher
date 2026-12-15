"""Tests lecture d'offre par URL. Lancer : python3 tests/test_offer_fetch.py"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from offer_fetch import OfferFetchError, extract_html_text, validate_url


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


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"✓ {name}")
    print("Tous les tests URL passent.")
