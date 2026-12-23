/* Affiche le visuel « Pas de couverture » si une image de couverture ne
 * charge pas (fichier local manquant ou URL externe indisponible).
 * Progressive enhancement : sans JS, le texte alternatif reste présent.
 */
(function () {
  "use strict";

  function remplacerCouverture(image) {
    var conteneur = image.parentElement;
    if (!conteneur) return;
    var repli = conteneur.querySelector("[data-couverture-repli]");
    if (!repli) return;
    image.remove();
    repli.classList.remove("hidden");
    repli.classList.add("flex");
  }

  document.addEventListener(
    "error",
    function (evenement) {
      var cible = evenement.target;
      if (!cible || cible.tagName !== "IMG" || !cible.hasAttribute("data-couverture")) {
        return;
      }
      remplacerCouverture(cible);
    },
    true
  );
})();
