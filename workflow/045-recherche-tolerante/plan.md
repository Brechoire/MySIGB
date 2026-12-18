# 045 — Recherche tolérante aux fautes de frappe

## Demande

Améliorer la recherche du catalogue pour proposer une correction lorsqu'une
requête sans résultat semble contenir une faute de frappe (ex. « titeur » pour
« titeuf »). Les suggestions pendant la frappe sont reportées à un lot 2.

## Objectif

- Corriger une requête sans résultat à partir du vocabulaire de l'index FTS5
  (distance de Damerau-Levenshtein, classement par distance, préfixe et
  fréquence).
- Afficher directement les résultats corrigés avec un bandeau explicitant le
  terme d'origine, les autres suggestions et un lien vers la recherche exacte.
- Ne jamais corriger une requête qui renvoie déjà des résultats, les codes
  numériques, ni les mots de moins de 4 caractères.
- Ne modifier ni le schéma, ni les permissions, ni ajouter de JavaScript pour
  ce lot.

## Todolist

- [x] Service de suggestions dans `catalogue/services.py` : normalisation,
      distance bornée, vocabulaire FTS5, classement et validation des
      combinaisons multi-mots.
- [x] `PaginatorFts` accepte un total précalculé pour éviter un comptage double.
- [x] Vue `catalogue:index` : repli uniquement à zéro résultat, paramètre
      `exact=1`, contexte de correction et pagination conservée.
- [x] Gabarit `index.html` : bandeau, suggestions cliquables, lien recherche
      exacte, titres adaptés et aide mise à jour.
- [x] Tests dédiés (`catalogue/tests_recherche.py`) : distance, seuils,
      classement, exemples, sécurité FTS, vue, pagination, exact, absence de
      requête vocabulaire sur recherche fructueuse.
- [x] Vérification complète (check, migrations, tests, Ruff, CSS).

## Fait

- `catalogue/services.py` : normalisation compatible FTS5, distance de
  Damerau-Levenshtein bornée, lecture du vocabulaire via `fts5vocab`,
  classement par distance/préfixe/fréquence, jeu de candidats et validation par
  comptage FTS. Les codes numériques, les mots courts et les requêtes ayant
  déjà des résultats ne sont jamais corrigés.
- Repli sur un préfiltre par fin de mot quand la faute porte sur la première
  lettre, puis sur les longueurs proches en dernier recours ; le vocabulaire
  est créé une fois par connexion et toute erreur SQLite désactive proprement
  les suggestions sans casser la recherche.
- `catalogue/views.py` : recherche normale inchangée, comptage FTS unique
  partagé avec `PaginatorFts`, correction uniquement à zéro résultat, lien de
  recherche exacte `?q=...&exact=1`, pagination conservée sur la requête
  d'origine.
- `catalogue/templates/catalogue/index.html` : bandeau « Aucun résultat pour
  … Vouliez-vous dire … », autres suggestions cliquables, lien vers la
  recherche exacte, suggestion dans l'état vide en mode exact, aide mise à
  jour.
- Exemple validé sur la base locale : « titeur » → première suggestion
  « titeuf » (6 notices), puis « tireur » et « tuteur ». « titefu » → « titeuf »
  par inversion adjacente ; « ziteuf » → « titeuf » par repli première lettre.

## Vérification

- [x] `manage.py check` : aucun problème.
- [x] `manage.py makemigrations --check --dry-run` : aucune migration nécessaire.
- [x] `manage.py test --verbosity 1` : 451 tests réussis, dont 20 tests dédiés
      dans `catalogue/tests_recherche.py`.
- [x] `ruff check .` : aucune erreur.
- [x] `npm run build:css` : CSS reconstruit.
- [x] Lot 2 repris et complété dans `workflow/046-recherche-suggestions-rapides/`.
