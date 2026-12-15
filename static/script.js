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
