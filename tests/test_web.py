"""Tests de la version web Flask. Lancer : python3 tests/test_web.py"""

import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import app as web_app
from app import _rate_limit_hits, app

client = app.test_client()


def test_home():
    response = client.get("/")
    assert response.status_code == 200
    assert "AI Job Matcher" in response.get_data(as_text=True)


def test_analyse_texte():
    response = client.post("/analyser", data={
        "cv_text": "Python, SQL, Excel, français, anglais, Git, HTML CSS JavaScript",
        "offer_text": "Assistant data : Python, SQL, Power BI, Excel. Anglais souhaité.",
    })
    body = response.get_data(as_text=True)
    assert response.status_code == 200
    # Anglais souhaité pèse moitié moins : 78 % (voir test_matcher).
    assert "78" in body and "Power BI" in body


def test_analyse_pdf_invalide():
    response = client.post("/analyser", data={
        "cv_pdf": (io.BytesIO(b"pas un pdf"), "cv.pdf"),
        "offer_text": "Python, SQL",
    }, content_type="multipart/form-data")
    assert "Impossible de lire" in response.get_data(as_text=True)


def test_analyse_vide():
    response = client.post("/analyser", data={"cv_text": "", "offer_text": ""})
    assert "Ajoute" in response.get_data(as_text=True)



def _pdf_bytes(pages):
    """Petit PDF valide de `pages` pages (objets minimaux, sans librairie)."""
    objects = []
    kids = " ".join(f"{4 + 2 * i} 0 R" for i in range(pages))
    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objects.append(f"<< /Type /Pages /Kids [{kids}] /Count {pages} >>".encode())
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    for i in range(pages):
        content = f"BT /F1 12 Tf 72 720 Td (CV page {i + 1} Python SQL) Tj ET".encode()
        objects.append(
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Contents " + str(5 + 2 * i).encode() +
            b" 0 R /Resources << /Font << /F1 3 0 R >> >> >>")
        objects.append(b"<< /Length " + str(len(content)).encode() +
                       b" >>\nstream\n" + content + b"\nendstream")
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n".encode()
    out += b"0000000000 65535 f \n"
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode()
    out += (f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref}\n%%EOF").encode()
    return bytes(out)


def test_pdf_limite_pages():
    _rate_limit_hits.clear()
    response = client.post("/analyser", data={
        "cv_pdf": (io.BytesIO(_pdf_bytes(web_app.MAX_PDF_PAGES + 1)), "cv.pdf"),
        "offer_text": "Python, SQL",
    }, content_type="multipart/form-data")
    body = response.get_data(as_text=True)
    assert "pages maximum" in body
    _rate_limit_hits.clear()


def test_rate_limit_429():
    _rate_limit_hits.clear()
    try:
        for _ in range(web_app.RATE_LIMIT_MAX):
            response = client.post("/analyser", data={
                "cv_text": "Python", "offer_text": "Python"})
            assert response.status_code == 200
        response = client.post("/analyser", data={
            "cv_text": "Python", "offer_text": "Python"})
        assert response.status_code == 429
        assert "Trop de requêtes" in response.get_data(as_text=True)
    finally:
        _rate_limit_hits.clear()


def test_erreurs_url_et_pdf_combinees():
    _rate_limit_hits.clear()
    response = client.post("/analyser", data={
        "cv_pdf": (io.BytesIO(b"pas un pdf"), "cv.pdf"),
        "offer_url": "http://127.0.0.1/offre",
        "offer_text": "",
    }, content_type="multipart/form-data")
    body = response.get_data(as_text=True)
    assert "ne peut pas être lu automatiquement" in body
    assert "Impossible de lire ce PDF" in body
    _rate_limit_hits.clear()


def test_rate_limit_menage_anciennes_ip():
    import time
    from collections import defaultdict, deque

    bucket = defaultdict(deque)
    old = time.monotonic() - web_app.RATE_LIMIT_WINDOW - 1
    for i in range(600):
        bucket[f"192.0.2.{i}"].append(old)
    assert web_app._rate_limited("203.0.113.1", bucket, 5) is False
    # Les IP expirées sont purgées, pas accumulées pour toujours.
    assert len(bucket) == 1


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"✓ {name}")
    print("Tous les tests web passent.")
