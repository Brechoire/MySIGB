/* Infobulles des pastilles de membres (vanilla, sans dépendance).
 *
 * Progressive enhancement : sans JS, le CSS affiche l'infobulle au survol et
 * au focus. Avec JS, Échap masque l'infobulle sans déplacer le focus ; elle
 * réapparaît au prochain survol ou focus.
 */
(function () {
  "use strict";

  function init() {
    var enveloppes = Array.prototype.slice.call(
      document.querySelectorAll(".pastille-membre-enveloppe")
    );
    if (!enveloppes.length) return;

    enveloppes.forEach(function (enveloppe) {
      var pastille = enveloppe.querySelector(".pastille-membre");
      enveloppe.addEventListener("pointerenter", function () {
        enveloppe.classList.remove("infobulle-fermee");
      });
      if (pastille) {
        pastille.addEventListener("focus", function () {
          enveloppe.classList.remove("infobulle-fermee");
        });
      }
    });

    document.addEventListener("keydown", function (evenement) {
      if (evenement.key !== "Escape" && evenement.key !== "Esc") return;
      enveloppes.forEach(function (enveloppe) {
        if (
          enveloppe.matches(":hover") ||
          enveloppe.contains(document.activeElement)
        ) {
          enveloppe.classList.add("infobulle-fermee");
        }
      });
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
