# 048 — Positionnement sur les résultats de recherche

## Demande

Après une recherche effectuée sur `/catalogue/`, positionner l'écran sur la
section `#resultats` (critères actifs et liste des notices).

## Objectif

- Ajouter l'ancre `#resultats` à l'action du formulaire pour les navigateurs
  sans JavaScript.
- Avec JavaScript, défiler vers `#resultats` et lui donner le focus accessible
  après chaque recherche ou pagination, en tenant compte de l'en-tête collant.
- Ne rien changer lorsque la recherche n'est pas effectuée ou que le
  formulaire est invalide.

## Todolist

- [x] Ancre et marge de défilement sur `#resultats`.
- [x] Script progressif de positionnement et focus.
- [x] Tests de présence du script, de l'ancre et du style.
- [x] Vérification complète.

## Fait

- Action du formulaire de recherche : `action="/catalogue/#resultats-cible"`
  vers une ancre non focusable placée avant les résultats, pour les navigateurs
  sans JavaScript.
- `#resultats` porte `scroll-mt-32` pour compenser l'en-tête collant.
- `static/js/resultats-catalogue.js` : au chargement de la page de résultats,
  défilement sur la section **sans déplacer le focus** afin de ne pas laisser
  de contour de focus permanent autour de toute la zone de résultats.
- L'ancre `#resultats-cible` est vide, `aria-hidden="true"` et porte la même
  marge de défilement ; aucun contour bleu ne subsiste après une recherche.
- Le contour des éléments `tabindex="-1"` est désormais limité à
  `:focus-visible` : un clic souris dans la zone de résultats ne réaffiche plus
  la bordure bleue, tandis qu'un focus clavier conserve un indicateur visible.
- Le comportement ne s'applique qu'aux pages comportant `#resultats` ; le
  formulaire invalide et la page d'accueil du catalogue ne sont pas affectés.

## Vérification

- [x] `manage.py check` : aucun problème.
- [x] `ruff check .` : aucune erreur.
- [x] `node --check static/js/resultats-catalogue.js` : syntaxe valide.
- [x] `npm run build:css` : classe `scroll-mt-32` présente dans le CSS.
- [x] Tests ciblés : 112 tests réussis (dont le test d'ancre et de script).
- [x] `manage.py test` : 485 tests réussis.
