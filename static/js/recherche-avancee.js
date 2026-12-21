/* Onglets accessibles et mode de date de la recherche avancée.
 *
 * Progressive enhancement : sans JavaScript, le sélecteur d'onglets reste
 * masqué et tous les panneaux restent visibles dans le formulaire.
 */
(function () {
  "use strict";

  var racine = document.querySelector("[data-recherche-avancee]");
  if (!racine) return;

  var onglets = racine.querySelector("[data-onglets-recherche]");
  var panneaux = racine.querySelectorAll("[data-panneau]");
  var boutons = onglets ? onglets.querySelectorAll("[data-onglet-cible]") : [];
  if (!onglets || !panneaux.length || !boutons.length) return;

  onglets.hidden = false;
  var entete = onglets.closest("[data-recherche-entete]");
  if (entete) {
    entete.classList.add("border-b", "border-gray-200", "pb-2");
  }

  function panneauExiste(nom) {
    return !!racine.querySelector('[data-panneau="' + nom + '"]');
  }

  var actif = racine.getAttribute("data-onglet-actif") || "notice";
  if (!panneauExiste(actif)) actif = panneaux[0].getAttribute("data-panneau");

  function activer(nom, donnerFocus) {
    if (!panneauExiste(nom)) nom = panneaux[0].getAttribute("data-panneau");
    actif = nom;
    Array.prototype.forEach.call(panneaux, function (panneau) {
      var visible = panneau.getAttribute("data-panneau") === nom;
      panneau.hidden = !visible;
      panneau.setAttribute("role", "tabpanel");
      panneau.setAttribute("aria-labelledby", "onglet-" + panneau.getAttribute("data-panneau"));
    });
    Array.prototype.forEach.call(boutons, function (bouton) {
      var selectionne = bouton.getAttribute("data-onglet-cible") === nom;
      bouton.setAttribute("aria-selected", selectionne ? "true" : "false");
      bouton.tabIndex = selectionne ? 0 : -1;
      if (selectionne && donnerFocus) bouton.focus();
    });
  }

  Array.prototype.forEach.call(boutons, function (bouton, index) {
    bouton.addEventListener("click", function () {
      activer(bouton.getAttribute("data-onglet-cible"), false);
    });
    bouton.addEventListener("keydown", function (event) {
      var cible = null;
      if (event.key === "ArrowRight") {
        cible = boutons[(index + 1) % boutons.length];
      } else if (event.key === "ArrowLeft") {
        cible = boutons[(index - 1 + boutons.length) % boutons.length];
      } else if (event.key === "Home") {
        cible = boutons[0];
      } else if (event.key === "End") {
        cible = boutons[boutons.length - 1];
      }
      if (cible) {
        event.preventDefault();
        activer(cible.getAttribute("data-onglet-cible"), true);
      }
    });
  });

  activer(actif, false);

  var radiosDate = racine.querySelectorAll('input[name="date_mode"]');
  var champFin = racine.querySelector("[data-date-fin]");
  if (radiosDate.length && champFin) {
    var inputFin = champFin.querySelector("input");
    var majDate = function () {
      var mode = "exacte";
      Array.prototype.forEach.call(radiosDate, function (radio) {
        if (radio.checked) mode = radio.value;
      });
      var exacte = mode !== "periode";
      champFin.hidden = exacte;
      if (inputFin) inputFin.disabled = exacte;
    };
    Array.prototype.forEach.call(radiosDate, function (radio) {
      radio.addEventListener("change", majDate);
    });
    majDate();
  }
})();
