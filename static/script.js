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
      "français, anglais, Git, HTML, CSS, JavaScript.";
    document.getElementById("offer_text").value =
      "Nous recherchons un assistant data maîtrisant Python, SQL, Power BI " +
      "et Excel pour nos rapports hebdomadaires. Anglais souhaité.";
    document.querySelector(".actions").scrollIntoView({ behavior: "smooth" });
  });
}

// Après un résultat, faire défiler jusqu'à lui
const result = document.getElementById("result");
if (result) {
  result.scrollIntoView({ behavior: "smooth", block: "start" });
}
