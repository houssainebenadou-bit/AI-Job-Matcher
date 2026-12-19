"""AI Job Matcher — version legere, sans Streamlit ni pandas.

Pour Termux / telephone : aucune installation, juste Python.
Lancer :  python3 app_lite.py
Puis ouvrir :  http://127.0.0.1:8000
"""

import csv
import html
import io
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

from matcher import load_jobs, match_jobs, skill_gap

BASE = Path(__file__).parent
PORT = 8000


def load_profile():
    for name in ("data/real_profile.json", "data/sample_profile.json"):
        p = BASE / name
        if p.exists():
            return json.loads(p.read_text(encoding="utf-8"))
    return {"name": "Candidat", "skills": []}


def render(skills):
    profile = load_profile()
    ranked = match_jobs(skills, load_jobs())
    top = ranked[0] if ranked else None

    rows = ""
    for j in ranked:
        missing = ", ".join(j["missing"]) or "Aucune 🎉"
        rows += (
            f"<tr><td>{html.escape(j['title'])}</td>"
            f"<td>{html.escape(j['company'])}</td>"
            f"<td>{html.escape(j['location'])}</td>"
            f"<td><b>{j['score']} %</b></td>"
            f"<td>{html.escape(missing)}</td></tr>"
        )

    gap_html = ""
    if top:
        gap_html = (
            f"<h2>🔍 Skill Gap — {html.escape(top['title'])} ({top['score']} %)</h2>"
            f"<p><b>✅ Tu as déjà :</b> {html.escape(', '.join(top['matched']) or '—')}</p>"
            f"<p><b>❌ Il te manque :</b> {html.escape(', '.join(top['missing']) or 'Rien — postule !')}</p>"
        )
        if top["missing"]:
            gap_html += "<p><b>📚 Pour combler l'écart :</b></p><ul>"
            for item in skill_gap(top):
                if item["resource"]:
                    name, url = item["resource"]
                    gap_html += (
                        f"<li><b>{html.escape(item['skill'])}</b> → "
                        f"<a href=\"{html.escape(url)}\">{html.escape(name)}</a></li>"
                    )
                else:
                    gap_html += f"<li><b>{html.escape(item['skill'])}</b></li>"
            gap_html += "</ul>"

    skills_value = html.escape(", ".join(skills))
    # Le lien CSV doit transporter les compétences affichées, sinon le
    # téléchargement retombe sur le profil par défaut.
    csv_href = "/results.csv?skills=" + quote(", ".join(skills))
    return f"""<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AI Job Matcher + Skill Gap</title>
<style>
body {{ font-family: sans-serif; margin: 20px; background: #f6f6f6; color: #222; }}
h1 {{ font-size: 24px; }} table {{ border-collapse: collapse; width: 100%; background: white; }}
th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; font-size: 14px; }}
th {{ background: #222; color: white; }}
input {{ width: 100%; padding: 10px; font-size: 15px; margin: 8px 0; }}
button {{ padding: 10px 16px; font-size: 15px; }}
</style></head><body>
<h1>🎯 AI Job Matcher + Skill Gap</h1>
<p><b>{html.escape(profile.get('name', ''))}</b> — {html.escape(profile.get('level', ''))}</p>
<form method="get">
<label>Tes compétences (séparées par des virgules) :</label>
<input name="skills" value="{skills_value}">
<button type="submit">Calculer</button>
</form>
<p><a href="{csv_href}">⬇️ Télécharger les résultats (CSV)</a></p>
<table><tr><th>Offre</th><th>Entreprise</th><th>Lieu</th><th>Match</th><th>Compétences manquantes</th></tr>
{rows}</table>
{gap_html}
<p><small>Sources : offres Indeed / Jooble reçues les 15–16 nov. 2026 + exemples.</small></p>
</body></html>"""


def csv_bytes(skills):
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Offre", "Entreprise", "Lieu", "Match %", "Manquantes"])
    for j in match_jobs(skills, load_jobs()):
        w.writerow([j["title"], j["company"], j["location"], j["score"], ", ".join(j["missing"])])
    return buf.getvalue().encode("utf-8")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        parsed = urlparse(self.path)
        qs = parse_qs(parsed.query)
        profile = load_profile()
        if qs.get("skills"):
            skills = [s.strip() for s in qs["skills"][0].split(",") if s.strip()]
        else:
            skills = profile.get("skills", [])
        if parsed.path == "/results.csv":
            data = csv_bytes(skills)
            self.send_response(200)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header("Content-Disposition", 'attachment; filename="job_matches.csv"')
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        page = render(skills).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(page)))
        self.end_headers()
        self.wfile.write(page)


if __name__ == "__main__":
    print(f"Ouvre : http://127.0.0.1:{PORT}")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
