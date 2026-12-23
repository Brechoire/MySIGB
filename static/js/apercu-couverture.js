/* Aperçu de la couverture dans le formulaire de modification d'une notice.
 * Progressive enhancement : sans JavaScript, le formulaire et l'aperçu
 * serveur de la couverture actuelle restent utilisables.
 */
(function () {
  "use strict";

  var image = document.querySelector("[data-apercu-image]");
  var repli = document.querySelector("[data-apercu-repli]");
  var statut = document.querySelector("[data-apercu-statut]");
  var champUrl = document.getElementById("id_couverture_url");
  var champFichier = document.getElementById("id_couverture_fichier");
  var caseSupprimer = document.getElementById("id_supprimer_couverture");
  if (!image || !repli || !champUrl || !champFichier) return;

  var srcInitiale = image.getAttribute("src") || "";
  var initialeVisible = !image.classList.contains("hidden");
  var apercuFichier = null;
  var minuterieUrl = null;

  function ecrireStatut(texte) {
    if (statut) statut.textContent = texte || "";
  }

  function montrerImage(src, texte) {
    if (!src) {
      montrerRepli(texte);
      return;
    }
    image.src = src;
    image.classList.remove("hidden");
    repli.classList.add("hidden");
    repli.classList.remove("flex");
    ecrireStatut(texte || "");
  }

  function montrerRepli(texte) {
    image.classList.add("hidden");
    image.removeAttribute("src");
    repli.classList.remove("hidden");
    repli.classList.add("flex");
    ecrireStatut(texte || "");
  }

  function libererApercuFichier() {
    if (apercuFichier) {
      URL.revokeObjectURL(apercuFichier);
      apercuFichier = null;
    }
  }

  function afficherEtatChoisi() {
    var fichier = champFichier.files && champFichier.files[0];
    if (fichier) {
      libererApercuFichier();
      apercuFichier = URL.createObjectURL(fichier);
      montrerImage(
        apercuFichier,
        "Aperçu du fichier choisi : " + fichier.name + " (converti en WebP à l’enregistrement)"
      );
      return;
    }
    if (caseSupprimer && caseSupprimer.checked) {
      montrerRepli("La couverture actuelle sera supprimée à l’enregistrement.");
      return;
    }
    var url = (champUrl.value || "").trim();
    if (url) {
      montrerImage(url, "Aperçu de l’URL de couverture.");
      return;
    }
    if (
      initialeVisible &&
      srcInitiale &&
      srcInitiale.indexOf("/media/") === 0
    ) {
      montrerImage(srcInitiale, "");
    } else {
      montrerRepli("");
    }
  }

  image.addEventListener("error", function () {
    if (image.classList.contains("hidden")) return;
    montrerRepli("Impossible d’afficher l’aperçu de cette image.");
  });

  champFichier.addEventListener("change", afficherEtatChoisi);

  champUrl.addEventListener("input", function () {
    window.clearTimeout(minuterieUrl);
    minuterieUrl = window.setTimeout(function () {
      if (champFichier.files && champFichier.files[0]) return;
      var url = (champUrl.value || "").trim();
      if (!url) {
        afficherEtatChoisi();
        return;
      }
      if (!/^https?:\/\//i.test(url)) {
        montrerRepli("URL d’image invalide (http:// ou https:// attendu).");
        return;
      }
      montrerImage(url, "Aperçu de l’URL de couverture.");
    }, 400);
  });

  if (caseSupprimer) {
    caseSupprimer.addEventListener("change", afficherEtatChoisi);
  }

  window.addEventListener("pagehide", libererApercuFichier);
})();
