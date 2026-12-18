/* Positionne l'écran sur les résultats après une recherche.
 *
 * Progressive enhancement : l'action du formulaire porte déjà #resultats-cible
 * (ancre non focusable) pour les navigateurs sans JavaScript. Avec JavaScript,
 * on défile vers la section sans lui donner le focus, afin d'éviter le
 * contour de focus permanent sur toute la zone de résultats.
 */
(function () {
  "use strict";

  var resultats = document.getElementById("resultats");
  if (!resultats) return;

  function positionner() {
    if (typeof resultats.scrollIntoView === "function") {
      resultats.scrollIntoView({ block: "start" });
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", positionner);
  } else {
    positionner();
  }
})();
