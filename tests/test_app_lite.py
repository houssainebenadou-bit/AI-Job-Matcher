"""Tests de la version légère (app_lite.py)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app_lite import csv_bytes, render


def test_lien_csv_transporte_les_competences_affichees():
    page = render(["Python", "Power BI"])
    # Avant : le lien pointait sur /results.csv sans paramètre, donc le
    # CSV téléchargé retombait sur le profil par défaut.
    assert "/results.csv?skills=Python%2C%20Power%20BI" in page


def test_csv_bytes_contenu():
    data = csv_bytes(["Python", "SQL"]).decode("utf-8")
    assert data.startswith("Offre,Entreprise,Lieu,Match %,Manquantes")
