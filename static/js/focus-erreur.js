/* Place le focus sur le premier champ invalide d'un formulaire (vanilla).
 *
 * Progressive enhancement : sans JS, les erreurs restent annoncées par les
 * blocs role="alert" et reliées aux champs par aria-describedby.
 */
(function () {
  "use strict";

  function focusPremiereErreur() {
    var champ = document.querySelector("main [aria-invalid='true']");
    if (champ && typeof champ.focus === "function") champ.focus();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", focusPremiereErreur);
  } else {
    focusPremiereErreur();
  }
})();
