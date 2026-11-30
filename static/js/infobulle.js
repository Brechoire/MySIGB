/* Infobulles d'aide de la fiche compte (vanilla, sans dépendance).
 *
 * Progressive enhancement : sans JS, le texte d'aide reste dans le DOM et
 * le CSS le révèle au survol (`:hover`) et au clavier (`:focus-within`).
 * Avec JS, le bouton « ? » bascule au clic, `Echap` referme et rend le
 * focus, un clic extérieur referme, une seule infobulle à la fois.
 */
(function () {
  "use strict";

  function fermer(infobulle) {
    var bouton = infobulle.querySelector("[aria-expanded]");
    var bulle = infobulle.querySelector('[role="tooltip"]');
    if (bouton) bouton.setAttribute("aria-expanded", "false");
    if (bulle) bulle.hidden = true;
    infobulle.classList.remove("ouvert");
  }

  function ouvrir(infobulle) {
    var bouton = infobulle.querySelector("[aria-expanded]");
    var bulle = infobulle.querySelector('[role="tooltip"]');
    if (bouton) bouton.setAttribute("aria-expanded", "true");
    if (bulle) bulle.hidden = false;
    infobulle.classList.add("ouvert");
  }

  function init() {
    var infobulles = Array.prototype.slice.call(
      document.querySelectorAll("[data-infobulle]")
    );
    if (!infobulles.length) return;

    infobulles.forEach(function (infobulle) {
      var bouton = infobulle.querySelector("button[aria-expanded]");
      if (!bouton) return;
      bouton.addEventListener("click", function (evenement) {
        evenement.stopPropagation();
        var estOuverte = bouton.getAttribute("aria-expanded") === "true";
        infobulles.forEach(function (autre) {
          if (autre !== infobulle) fermer(autre);
        });
        if (estOuverte) {
          fermer(infobulle);
        } else {
          ouvrir(infobulle);
        }
      });
      bouton.addEventListener("keydown", function (evenement) {
        if (evenement.key === "Escape" || evenement.key === "Esc") {
          fermer(infobulle);
          bouton.focus();
        }
      });
    });

    document.addEventListener("click", function (evenement) {
      infobulles.forEach(function (infobulle) {
        if (!infobulle.contains(evenement.target)) fermer(infobulle);
      });
    });

    document.addEventListener("keydown", function (evenement) {
      if (evenement.key === "Escape" || evenement.key === "Esc") {
        infobulles.forEach(fermer);
      }
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
