# 049 — Lien « Effacer la recherche » à droite des onglets

## Demande

Afficher à droite de la barre d'onglets du formulaire de recherche un bouton
ou lien « Effacer la recherche » lorsqu'une recherche a été effectuée.

## Objectif

- Ajouter le lien à droite de la ligne des onglets, visible uniquement quand
  `recherche_effectuee` est vrai (recherche simple, avancée, avec ou sans
  résultat).
- Conserver le lien accessible sans JavaScript et le positionner correctement
  lorsque les onglets sont masqués sans JS.
- Retirer le doublon du pied du formulaire ; conserver l'appel à l'action de
  l'état vide.
- Ajouter les styles et tests associés.

## Todolist

- [x] Structure HTML de l'en-tête des onglets et lien conditionnel.
- [x] Styles CSS de la ligne d'en-tête et du bouton.
- [x] Adaptation JS pour la bordure lorsque les onglets sont activés.
- [x] Tests de présence/absence et vérifications complètes.

## Fait

- Ligne d'en-tête flex autour des onglets et du lien, ce dernier aligné à droite
  par `ml-auto` avec les classes utilitaires Tailwind déjà présentes dans la
  feuille compilée (le rendu reste correct même si l'ancien CSS est en cache).
- Lien « Effacer la recherche » rendu uniquement lorsque
  `recherche_effectuee` est vrai (recherche simple ou avancée, avec ou sans
  résultat), y compris sans JavaScript puisque les onglets masqués n'emportent
  plus le lien avec eux.
- Lien du pied de formulaire retiré ; l'appel à l'action de l'état vide est
  conservé.
- Ajout du bouton secondaire « Effacer la recherche » à côté du bouton
  « Rechercher » en bas du formulaire lorsqu'une recherche a été effectuée.
- Bordure inférieure et espacement ajoutés sur l'en-tête quand une recherche a
  été effectuée et, côté JS, lorsque les onglets sont affichés.
- Test ajouté : absence du lien sur la page initiale, présence avec
  `class="recherche-effacer"` après recherche.

## Vérification

- [x] `manage.py check` : aucun problème.
- [x] `ruff check .` : aucune erreur.
- [x] `node --check static/js/recherche-avancee.js` : syntaxe valide.
- [x] `npm run build:css` : styles `.recherche-entete`, `.recherche-effacer`
      et `.recherche-entete--active` présents dans le CSS compilé.
- [x] Tests ciblés : 113 tests réussis.
- [x] `manage.py test` : 487 tests réussis.
