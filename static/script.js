// AI Job Matcher — petits comportements d'interface (JavaScript vanilla)

// Afficher le nom du CV PDF choisi
const fileInput = document.getElementById("cv_pdf");
const fileName = document.getElementById("file-name");
if (fileInput && fileName) {
  fileInput.addEventListener("change", () => {
    fileName.textContent = fileInput.files.length
      ? "📄 " + fileInput.files[0].name
      : "";
  });
}

// Bouton « Essayer avec un exemple » : remplit les deux zones avec un cas fictif
const exampleBtn = document.getElementById("example-btn");
if (exampleBtn) {
  exampleBtn.addEventListener("click", () => {
    document.getElementById("cv_text").value =
      "Licence en informatique de gestion. Compétences : Python, SQL, Excel, " +
      "français courant, anglais B1, Git, HTML, CSS, JavaScript. " +
      "1 an d'expérience en stage.";
    document.getElementById("offer_text").value =
      "Assistant data Bac+3, 2 ans d'expérience minimum. Python, SQL, Power BI, " +
      "Excel. Français courant et anglais B2 exigés.";
    document.querySelector(".actions").scrollIntoView({ behavior: "smooth" });
  });
}

// Après un résultat, faire défiler jusqu'à lui
const result = document.getElementById("result");
if (result) {
  result.scrollIntoView({ behavior: "smooth", block: "start" });
}

// --- Suivi de candidatures (localStorage, rien côté serveur) ---
const SUIVI_KEY = "ajm_candidatures";
const STATUTS = ["À postuler", "Postulé", "Entretien", "Refusé", "Accepté"];

function loadSuivi() {
  try {
    const items = JSON.parse(localStorage.getItem(SUIVI_KEY));
    // Entrée corrompue ou d'un ancien format : repartir proprement
    // au lieu de planter tout le suivi.
    if (!Array.isArray(items)) return [];
    return items.filter((item) => item && typeof item.titre === "string");
  } catch { return []; }
}
function saveSuivi(items) {
  try { localStorage.setItem(SUIVI_KEY, JSON.stringify(items)); }
  catch { /* stockage plein ou bloqué : le suivi reste en mémoire */ }
}
function renderSuivi() {
  const box = document.getElementById("suivi-list");
  if (!box) return;
  const items = loadSuivi();
  if (!items.length) {
    box.innerHTML = "<p>Aucune candidature suivie pour le moment. " +
      "Analyse une offre puis clique « Enregistrer dans mon suivi ».</p>";
    return;
  }
  box.innerHTML = "";
  items.forEach((item, i) => {
    const row = document.createElement("div");
    row.className = "suivi-row";
    const info = document.createElement("span");
    info.textContent = item.date + " · " + item.titre +
      (item.score != null ? " · " + item.score + " %" : "");
    const select = document.createElement("select");
    STATUTS.forEach((s) => {
      const opt = document.createElement("option");
      opt.value = s; opt.textContent = s;
      if (s === item.statut) opt.selected = true;
      select.appendChild(opt);
    });
    select.addEventListener("change", () => {
      const all = loadSuivi(); all[i].statut = select.value;
      saveSuivi(all);
    });
    const del = document.createElement("button");
    del.type = "button"; del.className = "ghost"; del.textContent = "🗑";
    del.title = "Retirer du suivi";
    del.addEventListener("click", () => {
      const all = loadSuivi(); all.splice(i, 1);
      saveSuivi(all); renderSuivi();
    });
    row.append(info, select, del);
    box.appendChild(row);
  });
}
const saveBtn = document.getElementById("save-btn");
if (saveBtn) {
  saveBtn.addEventListener("click", () => {
    if (saveBtn.disabled) return;
    const offer = document.getElementById("offer_text").value.trim();
    const titre = (offer.split("\n")[0] || "Offre").slice(0, 80);
    const score = Number(saveBtn.dataset.score);
    const items = loadSuivi();
    items.unshift({
      titre: titre,
      score: Number.isFinite(score) ? score : null,
      statut: "À postuler",
      date: new Date().toLocaleDateString("fr-FR"),
    });
    saveSuivi(items);
    saveBtn.disabled = true;
    saveBtn.textContent = "✅ Enregistré dans le suivi";
    renderSuivi();
    document.getElementById("suivi").scrollIntoView({ behavior: "smooth" });
  });
}
renderSuivi();
