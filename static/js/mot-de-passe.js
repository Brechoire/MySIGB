/* Checklist dynamique du changement de mot de passe (vanilla, sans dépendance).
 *
 * Progressive enhancement : sans JS, la liste des règles reste affichée
 * en texte statique et le serveur valide à l'envoi. Avec JS, chaque règle
 * passe à « Validé » (vert + ✓) ou « À vérifier » (rouge + ✕), avec un
 * état neutre (gris + ○) avant toute saisie.
 *
 * Limites honnêtes : la ressemblance aux infos personnelles et la liste des
 * mots courants sont estimées dans le navigateur (inclusion insensible aux
 * accents, petite liste FR/EN). Le serveur Django reste l'arbitre final.
 */
(function () {
  "use strict";

  var MOTS_COURANTS = [
    "password", "motdepasse", "mot-de-passe", "changeme", "change-moi",
    "12345678", "123456789", "1234567890", "00000000", "11111111",
    "azerty", "azerty123", "qwerty", "qwerty123", "bonjour", "bonjour123",
    "bibliotheque", "bibliotheque123", "mysigb", "pmb12345",
    "letmein", "welcome", "admin123", "passw0rd", "password1", "password123",
  ];

  function normaliser(texte) {
    return (texte || "")
      .toLowerCase()
      .normalize("NFD")
      .replace(/[̀-ͯ]/g, "");
  }

  function tokensPersonnels(checklist) {
    var brut = [
      checklist.getAttribute("data-username"),
      checklist.getAttribute("data-prenom"),
      checklist.getAttribute("data-nom"),
      checklist.getAttribute("data-email"),
    ];
    var morceaux = [];
    brut.forEach(function (valeur) {
      if (!valeur) return;
      // Partie locale de l'email (avant @) + découpage sur tout séparateur.
      var sansDomaine = valeur.split("@")[0];
      [valeur, sansDomaine].forEach(function (candidat) {
        normaliser(candidat)
          .split(/[^a-z0-9]+/)
          .forEach(function (morceau) {
            if (morceau.length >= 4) morceaux.push(morceau);
          });
      });
    });
    return morceaux;
  }

  function ressembleAuxInfos(motDePasse, morceaux) {
    var normalise = normaliser(motDePasse);
    if (normalise.length < 4) return false;
    for (var i = 0; i < morceaux.length; i++) {
      var morceau = morceaux[i];
      if (!morceau) continue;
      if (normalise.indexOf(morceau) !== -1) return true;
      if (morceau.length >= 6 && morceau.indexOf(normalise) !== -1) return true;
    }
    return false;
  }

  function estMotCourant(motDePasse) {
    return MOTS_COURANTS.indexOf(normaliser(motDePasse)) !== -1;
  }

  function scoreForce(motDePasse) {
    var score = 0;
    if (motDePasse.length >= 8) score += 1;
    if (motDePasse.length >= 12) score += 1;
    var classes = 0;
    if (/[a-zà-ÿ]/.test(motDePasse)) classes += 1;
    if (/[A-ZÀ-Þ]/.test(motDePasse)) classes += 1;
    if (/\d/.test(motDePasse)) classes += 1;
    if (/[^a-zA-Z0-9à-ÿÀ-Þ]/.test(motDePasse)) classes += 1;
    if (classes >= 3) score += 1;
    if (classes >= 4) score += 1;
    return score; // 0 à 5
  }

  function texteForce(score, vide) {
    if (vide) return "En attente de saisie";
    if (score <= 1) return "Force faible";
    if (score <= 3) return "Force moyenne";
    return "Force élevée";
  }

  function definirEtat(li, etat) {
    li.setAttribute("data-etat", etat);
    li.classList.remove("regle-valide", "regle-invalide", "regle-attente");
    var icone = li.querySelector("[data-icone]");
    var statut = li.querySelector("[data-statut]");
    if (etat === "valide") {
      li.classList.add("regle-valide");
      if (icone) icone.textContent = "✓";
      if (statut) statut.textContent = "Validé";
    } else if (etat === "invalide") {
      li.classList.add("regle-invalide");
      if (icone) icone.textContent = "✕";
      if (statut) statut.textContent = "À vérifier";
    } else {
      li.classList.add("regle-attente");
      if (icone) icone.textContent = "○";
      if (statut) statut.textContent = "En attente";
    }
  }

  function init() {
    var formulaire = document.querySelector("[data-form-mot-de-passe]");
    if (!formulaire) return;
    var checklist = formulaire.querySelector("[data-checklist]");
    if (!checklist) return;

    var champAncien = formulaire.querySelector("#id_old_password");
    var champNouveau = formulaire.querySelector("#id_new_password1");
    var champConfirmation = formulaire.querySelector("#id_new_password2");
    if (!champAncien || !champNouveau || !champConfirmation) return;

    var morceaux = tokensPersonnels(checklist);
    var regles = {};
    checklist.querySelectorAll("[data-regle]").forEach(function (li) {
      regles[li.getAttribute("data-regle")] = li;
    });

    var resume = formulaire.querySelector("[data-resume]");
    var jaugeTexte = formulaire.querySelector("[data-jauge-texte]");
    var jaugeBarre = formulaire.querySelector("[data-jauge-barre]");
    var jauge = formulaire.querySelector("[data-jauge]");

    // Lier explicitement le champ aux indications + checklist pour les
    // lecteurs d'écran (complète le rendu serveur qui ne le fait pas).
    var indications = formulaire.querySelector(
      "#" + champNouveau.id + "_indications"
    );
    if (indications) {
      if (!checklist.id) checklist.id = champNouveau.id + "_checklist";
      champNouveau.setAttribute(
        "aria-describedby",
        indications.id + " " + checklist.id
      );
    }

    // Boutons afficher/masquer : révélés seulement si le JS fonctionne.
    formulaire.querySelectorAll("[data-basculer]").forEach(function (bouton) {
      bouton.hidden = false;
      bouton.addEventListener("click", function () {
        var cible = document.getElementById(
          bouton.getAttribute("data-basculer")
        );
        if (!cible) return;
        var masque = cible.type === "password";
        cible.type = masque ? "text" : "password";
        bouton.setAttribute("aria-pressed", masque ? "true" : "false");
        bouton.textContent = masque ? "Masquer" : "Afficher";
        cible.focus();
      });
    });

    function evaluer() {
      var nouveau = champNouveau.value || "";
      var ancien = champAncien.value || "";
      var confirmation = champConfirmation.value || "";
      var aSaisiNouveau = nouveau.length > 0;
      var valides = 0;
      var total = 0;

      function appliquer(nom, estValide, enAttente) {
        var li = regles[nom];
        if (!li) return;
        total += 1;
        if (enAttente) {
          definirEtat(li, "attente");
        } else if (estValide) {
          definirEtat(li, "valide");
          valides += 1;
        } else {
          definirEtat(li, "invalide");
        }
      }

      appliquer("longueur", nouveau.length >= 8, !aSaisiNouveau);
      appliquer("numerique", !/^\d+$/.test(nouveau), !aSaisiNouveau);
      appliquer(
        "similarite",
        !ressembleAuxInfos(nouveau, morceaux),
        !aSaisiNouveau
      );
      appliquer("commun", !estMotCourant(nouveau), !aSaisiNouveau);
      appliquer(
        "different",
        ancien !== "" && nouveau !== "" && ancien !== nouveau,
        nouveau === "" || ancien === ""
      );
      appliquer(
        "confirmation",
        nouveau !== "" && nouveau === confirmation,
        nouveau === "" && confirmation === ""
      );

      if (resume) {
        if (!aSaisiNouveau && confirmation === "") {
          resume.textContent =
            "Saisissez un mot de passe pour voir les règles se valider.";
        } else {
          var mot = valides === 1 ? "règle validée" : "règles validées";
          resume.textContent = valides + " " + mot + " sur " + total + ".";
        }
      }

      if (jaugeTexte && jaugeBarre && jauge) {
        var score = scoreForce(nouveau);
        jaugeTexte.textContent = texteForce(score, !aSaisiNouveau);
        var largeur = !aSaisiNouveau ? 0 : score <= 1 ? 33 : score <= 3 ? 66 : 100;
        jaugeBarre.style.width = largeur + "%";
        jauge.setAttribute("data-niveau", !aSaisiNouveau ? "attente" : score <= 1 ? "faible" : score <= 3 ? "moyen" : "fort");
      }
    }

    champAncien.addEventListener("input", evaluer);
    champNouveau.addEventListener("input", evaluer);
    champConfirmation.addEventListener("input", evaluer);
    evaluer();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
