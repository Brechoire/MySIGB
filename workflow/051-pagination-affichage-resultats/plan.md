# 051 — Pagination et lisibilité des résultats du catalogue

## Demande

Optimiser l'affichage des résultats de `/catalogue/` : 4 résultats par page
actuellement pour les comptes connectés (préférence PMB par défaut), pagination
peu lisible et tableau sans contexte sur les résultats (série, collection,
type).

## Objectif

- 20 résultats par page par défaut pour le catalogue et les exemplaires ;
  migration des préférences existantes inférieures à 10 vers 20.
- Sélecteur 10 / 20 / 50 par page, mémorisé dans les préférences, avec retour
  en page 1 au changement et conservation de la recherche.
- Compteur de tranche « Notices 1 à 20 sur 89 » et pagination numérotée.
- Ligne secondaire sous le titre du tableau et de la liste compacte : type de
  document, série, collection/sous-collection et tome.
- Tests et vérifications complètes.

## Todolist

- [x] Préférence par défaut à 20, migration des valeurs `< 10`, import PMB.
- [x] Vue et gabarits : sélecteur de taille de page pour catalogue et
      exemplaires.
- [x] Annotation des métadonnées et ligne secondaire tableau/compacte.
- [x] Compteur de tranche et pagination numérotée accessible.
- [x] Styles CSS, tests et vérifications.

## Fait

- `Preferences.nb_per_page_search` passe à 20 par défaut ; la migration
  `accounts.0003` met à jour les valeurs `< 10` vers 20 et
  `import_pmb_users` normalise les petites tailles à l'import.
- Sélecteur de taille de page (`10`, `20`, `50`, plus la valeur courante si
  personnalisée) dans la barre des résultats du catalogue et dans l'en-tête
  des exemplaires. Le POST mémorise la préférence et revient en page 1 en
  conservant recherche, filtres et tri.
- Compteurs de tranche « Notices 1 à 20 sur N notices » et « Exemplaires 1 à
  20 sur N exemplaires ».
- Pagination numérotée avec ellipse au besoin, page courante `aria-current`,
  liens accessibles, `Première`/`Précédent`/`Suivant`/`Dernière` conservés.
- `_annoter_page_notices` calcule `type_principal` pour tous les modes et
  charge série/collection/sous-collection sans requête supplémentaire par
  ligne. Le tableau et la liste compacte affichent une ligne secondaire
  (type, série, collection/sous-collection, tome) masquée si vide.
- Styles `.selecteur-taille-page` ajoutés dans `assets/css/input.css` et CSS
  compilé reconstruit.

## Vérification

- [x] `manage.py check` : aucun problème.
- [x] `manage.py makemigrations --check --dry-run` : aucune migration en
      attente.
- [x] `manage.py migrate` : migration `accounts.0003` appliquée à la base
      locale.
- [x] `ruff check .` : aucune erreur.
- [x] `npm run build:css` : CSS reconstruit avec les styles du sélecteur.
- [x] `manage.py test` : 520 tests réussis.
