/* Suggestions de recherche emprunteur (progressive enhancement, vanilla).
 *
 * Sans JavaScript, le formulaire GET et la liste de résultats restent
 * inchangés. Avec JavaScript, le champ portant `data-suggestions-conteneur`
 * devient une combobox ARIA alimentée par /adherents/suggestions/ : les
 * suggestions sont des adhérents (nom, code-barres, site, statut, expiration)
 * et leur sélection ouvre directement la fiche avec un retour `next`.
 */
(function () {
  "use strict";

  var formulaire = document.querySelector("[data-recherche-adherents]");
  if (!formulaire || typeof window.fetch !== "function") return;

  var url = formulaire.getAttribute("data-suggestions-url");
  var conteneur = formulaire.querySelector("[data-suggestions-conteneur]");
  if (!url || !conteneur) return;

  var champ = conteneur.querySelector('input[type="search"], input');
  if (!champ) return;
  var selectSite = formulaire.querySelector('select[name="site"]');

  var identifiantListe = "suggestions-adherents";
  var suffixe = 2;
  while (document.getElementById(identifiantListe)) {
    identifiantListe = "suggestions-adherents-" + suffixe;
    suffixe += 1;
  }

  var libelle = "Suggestions d'adhérents";
  if (champ.id) {
    var etiquette = document.querySelector('label[for="' + champ.id + '"]');
    if (etiquette && etiquette.textContent.trim()) {
      libelle = "Suggestions pour " + etiquette.textContent.trim();
    }
  }

  var liste = document.createElement("ul");
  liste.id = identifiantListe;
  liste.className = "suggestions-adherents";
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
  var numeroRequete = 0;

  function fermer() {
    numeroRequete += 1;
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

  function texte(valeur) {
    return typeof valeur === "string" ? valeur.trim() : "";
  }

  function nomAffiche(item) {
    var codeBarres = texte(item.code_barres);
    var nomComplet = texte(item.nom_complet);
    if (!nomComplet || nomComplet === codeBarres) {
      var morceaux = [texte(item.prenom), texte(item.nom)].filter(Boolean);
      nomComplet = morceaux.join(" ");
    }
    return nomComplet || "Adhérent sans nom";
  }

  function details(item) {
    var morceaux = [];
    var codeBarres = texte(item.code_barres);
    var site = texte(item.site);
    var statutItem = texte(item.statut);
    var expiration = texte(item.date_expiration);
    if (codeBarres) morceaux.push("Code-barres " + codeBarres);
    if (site) morceaux.push(site);
    if (statutItem) morceaux.push(statutItem);
    if (expiration) morceaux.push("Expire le " + expiration);
    return morceaux.join(" · ");
  }

  function choisir(index) {
    if (index < 0 || index >= suggestions.length) return;
    var item = suggestions[index];
    var cible = texte(item && item.url);
    if (!cible) return;
    var destination;
    try {
      destination = new URL(cible, window.location.origin);
    } catch (erreur) {
      return;
    }
    if (destination.origin !== window.location.origin) return;
    destination.searchParams.set(
      "next",
      window.location.pathname + window.location.search
    );
    fermer();
    window.location.assign(destination.toString());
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

      var principal = document.createElement("span");
      principal.className = "suggestion-principal";
      principal.textContent = nomAffiche(item);
      option.appendChild(principal);

      var detail = details(item);
      if (detail) {
        option.appendChild(document.createTextNode(" "));
        var complement = document.createElement("span");
        complement.className = "suggestion-details";
        complement.textContent = detail;
        option.appendChild(complement);
      }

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
    var requeteNumero = (numeroRequete += 1);

    var cible = new URL(url, window.location.origin);
    cible.searchParams.set("q", requete);
    var caches = formulaire.querySelectorAll('input[type="hidden"]');
    for (var i = 0; i < caches.length; i += 1) {
      if (caches[i].name && caches[i].value !== "") {
        cible.searchParams.set(caches[i].name, caches[i].value);
      }
    }
    if (selectSite) {
      cible.searchParams.set("site", selectSite.value);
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
        if (requeteNumero !== numeroRequete) return;
        if (champ.value.trim() !== requete) return;
        var items = Array.isArray(donnees.suggestions)
          ? donnees.suggestions
              .filter(function (item) {
                return item && typeof item === "object" && texte(item.url);
              })
              .slice(0, 8)
          : [];
        rendre(items);
      })
      .catch(function (erreur) {
        if (erreur && erreur.name === "AbortError") return;
        if (requeteNumero !== numeroRequete) return;
        if (champ.value.trim() === requete) {
          rendre([]);
          statut.textContent = "Suggestions indisponibles";
        }
      });
  }

  champ.addEventListener("input", function () {
    fermer();
    var requete = champ.value.trim();
    if (requete.length < 2) return;
    minuteur = window.setTimeout(function () {
      minuteur = null;
      charger(requete);
    }, 150);
  });

  if (selectSite) {
    selectSite.addEventListener("change", function () {
      var requete = champ.value.trim();
      fermer();
      if (requete.length >= 2) {
        charger(requete);
      }
    });
  }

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
    } else if (event.key === "Home" && !liste.hidden && suggestions.length) {
      event.preventDefault();
      definirActif(0);
    } else if (event.key === "End" && !liste.hidden && suggestions.length) {
      event.preventDefault();
      definirActif(suggestions.length - 1);
    } else if (event.key === "Enter") {
      if (actif >= 0 && suggestions.length) {
        event.preventDefault();
        choisir(actif);
      }
    } else if (event.key === "Escape") {
      if (!liste.hidden || suggestions.length || minuteur || controleur) {
        event.preventDefault();
        fermer();
      }
    } else if (event.key === "Tab") {
      fermer();
    }
  });

  document.addEventListener("click", function (event) {
    if (!conteneur.contains(event.target)) {
      fermer();
    }
  });
})();
