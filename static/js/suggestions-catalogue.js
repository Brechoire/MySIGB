/* Suggestions de recherche du catalogue (progressive enhancement, vanilla).
 *
 * Sans JavaScript, le formulaire et la recherche corrigée côté serveur restent
 * inchangés. Avec JavaScript, chaque champ texte portant
 * `data-suggestions-conteneur` devient une combobox ARIA alimentée par
 * /catalogue/suggestions/ : flèches, Entrée, Échap, clic extérieur et annonce
 * du nombre de suggestions par une zone de statut. Le champ « Tous les
 * champs » (q) soumet le formulaire à la sélection ; les champs avancés
 * remplissent uniquement leur valeur.
 */
(function () {
  "use strict";

  var formulaire = document.querySelector("[data-recherche-catalogue]");
  if (!formulaire || typeof window.fetch !== "function") return;

  var url = formulaire.getAttribute("data-suggestions-url");
  var conteneurs = formulaire.querySelectorAll("[data-suggestions-conteneur]");
  if (!url || !conteneurs.length) return;

  var instances = [];

  function initialiser(conteneur) {
    var champ = conteneur.querySelector("input");
    if (!champ) return;

    var nomChamp = conteneur.getAttribute("data-suggestions-champ") || "q";
    var estRechercheSimple = nomChamp === "q";

    var identifiantBase = estRechercheSimple
      ? "suggestions-catalogue"
      : "suggestions-catalogue-" + nomChamp;
    var identifiantListe = identifiantBase;
    var suffixe = 2;
    while (document.getElementById(identifiantListe)) {
      identifiantListe = identifiantBase + "-" + suffixe;
      suffixe += 1;
    }

    var libelle = "Suggestions de recherche";
    if (champ.id) {
      var etiquette = document.querySelector(
        'label[for="' + champ.id + '"]'
      );
      if (etiquette && etiquette.textContent.trim()) {
        libelle = "Suggestions pour " + etiquette.textContent.trim();
      }
    }

    var liste = document.createElement("ul");
    liste.id = identifiantListe;
    liste.className = "suggestions-catalogue";
    liste.setAttribute("role", "listbox");
    liste.setAttribute("aria-label", libelle);
    liste.hidden = true;

    var statut = document.createElement("span");
    statut.className = "sr-only";
    statut.setAttribute("role", "status");

    conteneur.appendChild(liste);
    conteneur.appendChild(statut);

    champ.setAttribute("role", "combobox");
    champ.setAttribute("aria-autocomplete", "list");
    champ.setAttribute("aria-expanded", "false");
    champ.setAttribute("aria-controls", liste.id);
    champ.setAttribute("aria-haspopup", "listbox");
    champ.setAttribute("autocomplete", "off");

    var suggestions = [];
    var actif = -1;
    var minuteur = null;
    var controleur = null;

    function fermer() {
      if (minuteur) {
        window.clearTimeout(minuteur);
        minuteur = null;
      }
      if (controleur) {
        controleur.abort();
        controleur = null;
      }
      suggestions = [];
      actif = -1;
      liste.textContent = "";
      liste.hidden = true;
      champ.setAttribute("aria-expanded", "false");
      champ.removeAttribute("aria-activedescendant");
      statut.textContent = "";
    }

    function definirActif(index) {
      actif = index;
      var options = liste.children;
      for (var i = 0; i < options.length; i += 1) {
        options[i].setAttribute(
          "aria-selected",
          i === actif ? "true" : "false"
        );
      }
      if (actif >= 0 && options[actif]) {
        champ.setAttribute("aria-activedescendant", options[actif].id);
        if (typeof options[actif].scrollIntoView === "function") {
          options[actif].scrollIntoView({ block: "nearest" });
        }
      } else {
        champ.removeAttribute("aria-activedescendant");
      }
    }

    function choisir(index) {
      if (index < 0 || index >= suggestions.length) return;
      var valeur = suggestions[index];
      if (typeof valeur !== "string") return;
      champ.value = valeur;
      fermer();
      if (estRechercheSimple) {
        if (typeof formulaire.requestSubmit === "function") {
          formulaire.requestSubmit();
        } else {
          formulaire.submit();
        }
      } else {
        statut.textContent = "Valeur sélectionnée : " + valeur;
      }
    }

    function rendre(items) {
      suggestions = items;
      actif = -1;
      liste.textContent = "";
      if (!items.length) {
        liste.hidden = true;
        champ.setAttribute("aria-expanded", "false");
        champ.removeAttribute("aria-activedescendant");
        statut.textContent = "Aucune suggestion";
        return;
      }
      items.forEach(function (item, index) {
        var option = document.createElement("li");
        option.id = liste.id + "-" + index;
        option.setAttribute("role", "option");
        option.setAttribute("aria-selected", "false");
        option.textContent = item;
        option.addEventListener("mousedown", function (event) {
          event.preventDefault();
        });
        option.addEventListener("click", function (event) {
          event.stopPropagation();
          choisir(index);
        });
        liste.appendChild(option);
      });
      liste.hidden = false;
      champ.setAttribute("aria-expanded", "true");
      statut.textContent =
        items.length +
        " suggestion" +
        (items.length > 1 ? "s" : "") +
        " disponible" +
        (items.length > 1 ? "s" : "");
    }

    function charger(requete) {
      if (controleur) controleur.abort();
      controleur =
        typeof window.AbortController === "function"
          ? new window.AbortController()
          : null;
      var cible = new URL(url, window.location.origin);
      cible.searchParams.set("q", requete);
      if (!estRechercheSimple) {
        cible.searchParams.set("champ", nomChamp);
      }
      var options = {
        headers: { Accept: "application/json" },
        credentials: "same-origin"
      };
      if (controleur) options.signal = controleur.signal;
      window
        .fetch(cible.toString(), options)
        .then(function (reponse) {
          if (!reponse.ok) throw new Error("suggestions indisponibles");
          return reponse.json();
        })
        .then(function (donnees) {
          if (champ.value.trim() !== requete) return;
          var items = Array.isArray(donnees.suggestions)
            ? donnees.suggestions
                .filter(function (valeur) {
                  return typeof valeur === "string";
                })
                .slice(0, 8)
            : [];
          rendre(items);
        })
        .catch(function (erreur) {
          if (erreur && erreur.name === "AbortError") return;
          if (champ.value.trim() === requete) rendre([]);
        });
    }

    champ.addEventListener("input", function () {
      fermer();
      var requete = champ.value.trim();
      if (requete.length < 2) return;
      minuteur = window.setTimeout(function () {
        charger(requete);
      }, 180);
    });

    champ.addEventListener("keydown", function (event) {
      if (event.key === "ArrowDown") {
        if (!suggestions.length) {
          var requete = champ.value.trim();
          if (requete.length >= 2) {
            if (event.preventDefault) event.preventDefault();
            if (minuteur) {
              window.clearTimeout(minuteur);
              minuteur = null;
            }
            charger(requete);
          }
          return;
        }
        event.preventDefault();
        if (liste.hidden) {
          liste.hidden = false;
          champ.setAttribute("aria-expanded", "true");
        }
        definirActif(actif < suggestions.length - 1 ? actif + 1 : 0);
      } else if (event.key === "ArrowUp") {
        if (!suggestions.length) return;
        event.preventDefault();
        definirActif(actif > 0 ? actif - 1 : suggestions.length - 1);
      } else if (event.key === "Enter") {
        if (actif >= 0 && suggestions.length) {
          event.preventDefault();
          choisir(actif);
        }
      } else if (event.key === "Escape") {
        if (!liste.hidden || suggestions.length) {
          event.preventDefault();
          fermer();
        }
      } else if (event.key === "Tab") {
        fermer();
      }
    });

    instances.push({
      conteneur: conteneur,
      fermer: fermer
    });
  }

  Array.prototype.forEach.call(conteneurs, initialiser);

  document.addEventListener("click", function (event) {
    instances.forEach(function (instance) {
      if (!instance.conteneur.contains(event.target)) {
        instance.fermer();
      }
    });
  });
})();
