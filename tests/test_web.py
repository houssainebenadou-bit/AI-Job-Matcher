"""Tests de la version web Flask. Lancer : python3 tests/test_web.py"""

import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app import app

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
    assert "80" in body and "Power BI" in body


def test_analyse_pdf_invalide():
    response = client.post("/analyser", data={
        "cv_pdf": (io.BytesIO(b"pas un pdf"), "cv.pdf"),
        "offer_text": "Python, SQL",
    }, content_type="multipart/form-data")
    assert "Impossible de lire" in response.get_data(as_text=True)


def test_analyse_vide():
    response = client.post("/analyser", data={"cv_text": "", "offer_text": ""})
    assert "Ajoute" in response.get_data(as_text=True)


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"✓ {name}")
    print("Tous les tests web passent.")
