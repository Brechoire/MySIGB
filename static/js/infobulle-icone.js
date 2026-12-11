/* Infobulles des icônes de tableau.
 *
 * CSS : affichage au survol et au focus. Ce script ajoute le clic (tactile),
 * la fermeture par Échap (WCAG 1.4.13) et le clic extérieur, sans dépendance.
 */
(function () {
  "use strict";

  function fermer(infobulle) {
    var bouton = infobulle.querySelector("button[aria-expanded]");
    infobulle.classList.remove("ouvert");
    infobulle.classList.add("ferme");
    if (bouton) bouton.setAttribute("aria-expanded", "false");
  }

  function reinitialiser(infobulle) {
    infobulle.classList.remove("ferme");
  }

  function init() {
    var infobulles = Array.prototype.slice.call(
      document.querySelectorAll("[data-infobulle-icone]")
    );
    if (!infobulles.length) return;

    infobulles.forEach(function (infobulle) {
      var bouton = infobulle.querySelector("button[aria-expanded]");
      if (!bouton) return;

      bouton.addEventListener("click", function (evenement) {
        evenement.stopPropagation();
        var estOuverte = infobulle.classList.contains("ouvert");
        infobulles.forEach(function (autre) {
          if (autre !== infobulle) fermer(autre);
        });
        if (estOuverte) {
          fermer(infobulle);
        } else {
          infobulle.classList.remove("ferme");
          infobulle.classList.add("ouvert");
          bouton.setAttribute("aria-expanded", "true");
        }
      });

      infobulle.addEventListener("mouseenter", function () {
        reinitialiser(infobulle);
      });
      infobulle.addEventListener("mouseleave", function () {
        reinitialiser(infobulle);
      });
      infobulle.addEventListener("focusin", function () {
        reinitialiser(infobulle);
      });
      infobulle.addEventListener("focusout", function () {
        reinitialiser(infobulle);
      });
    });

    document.addEventListener("click", function (evenement) {
      infobulles.forEach(function (infobulle) {
        if (!infobulle.contains(evenement.target)) fermer(infobulle);
      });
    });

    document.addEventListener("keydown", function (evenement) {
      if (evenement.key !== "Escape" && evenement.key !== "Esc") return;
      infobulles.forEach(fermer);
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
