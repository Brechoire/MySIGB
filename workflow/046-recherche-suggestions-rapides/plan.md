# 046 — Recherche approximative rapide et suggestions à la frappe

## Demande

Optimiser le moteur de recherche tolérant aux fautes pour qu'il couvre
efficacement tout le catalogue (pas de traitement notice par notice), tenir la
charge et proposer des suggestions pendant la saisie, avec un rendu accessible.

## Objectif

- Remplacer les balayages répétés du vocabulaire FTS5 par un index
  approximatif global mis en cache par processus : bigrammes, anagrammes,
  distance de Damerau-Levenshtein.
- Étendre la couverture : 1 faute dès 4 lettres, 2 fautes dès 6 lettres,
  fautes d'initiale, inversions adjacentes (anagrammes), mots de 3 lettres très
  proches ; classement distance, anagramme, fréquence, préfixe.
- Conserver le comportement validé : correction automatique seulement à zéro
  résultat, résultats corrigés + bandeau, autres suggestions et lien vers la
  recherche exacte, pagination conservée.
- Ajouter un endpoint de suggestions pour le dernier mot saisi et une combobox
  accessible progressive (ARIA, clavier, délai de temporisation, statut).
- Invalider le cache dès que la base change (écritures locales, autre
  connexion, nouvelle connexion).
- Limiter les requêtes SQL : pas d'accès au vocabulaire sur une recherche
  fructueuse, comptage unique partagé avec `PaginatorFts`, validation FTS des
  suggestions multi-mots uniquement.

## Todolist

- [x] Index approximatif en mémoire : vocabulaire FTS, bigrammes, anagrammes,
      cache par connexion et invalidation (`data_version`, `total_changes`,
      `connection_created`).
- [x] Tolérance et classement renforcés ; suppression des filtres d'initiale
      trop restrictifs ; test des fautes d'initiale, inversions, doubles fautes
      et mots de 3 lettres.
- [x] `suggerer_termes()` pour les compléments et corrections du dernier mot,
      avec validation FTS si un préfixe de requête est déjà saisi.
- [x] Vue `catalogue:suggestions` en GET uniquement, rattachée à la page
      `catalogue_notices` (même permission que la recherche).
- [x] Combobox progressive `static/js/suggestions-catalogue.js` et styles
      `.suggestions-catalogue` (clavier, Échap, clic extérieur, statut,
      couleurs forcées).
- [x] Tests dédiés, endpoint, permissions, cache et formulaire.
- [x] Vérification complète (suite, lint, CSS, mesures) et rapport.

## Fait

- `catalogue/services.py` : index global en mémoire construit une seule fois à
  partir de `fts5vocab` (~72 000 termes sur la base locale), index bigrammes +
  anagrammes, cache invalidé sur écriture et changement de connexion. Les
  recherches fructueuses n'utilisent pas cet index.
- Tolérance : 2 fautes dès 6 lettres, anagrammes/inversions, initiales et
  mots de 3 lettres ; classement distance, anagramme, fréquence, préfixe.
- `catalogue/views.py` : endpoint JSON `suggestions/` en GET, permissions
  `catalogue_notices`, contexte de correction sans double comptage FTS.
- `catalogue/templates/catalogue/index.html` : attributs de données pour la
  combobox, aide mise à jour et chargement du script en `defer`.
- `static/js/suggestions-catalogue.js` : combobox ARIA progressive, navigation
  clavier, temporisation 180 ms, annulation des requêtes, validation des
  valeurs, échappement par `textContent`.
- `assets/css/input.css` : liste de suggestions, états sélectionnés et
  couleurs forcées.

## Vérification

- [x] `manage.py check` : aucun problème.
- [x] `manage.py makemigrations --check --dry-run` : aucune migration nécessaire.
- [x] `manage.py test --verbosity 1` : **463 tests réussis**, dont 32 dans
      `catalogue/tests_recherche.py`.
- [x] `ruff check .` : aucune erreur.
- [x] `node --check static/js/suggestions-catalogue.js` : syntaxe valide.
- [x] `npm run build:css` : CSS reconstruit avec les styles de la liste de
      suggestions et les couleurs forcées.
- [x] `git diff --check` : pas d'erreur (avertissements CRLF préexistants).
- [x] Mesures sur la base locale (71 503 termes) : construction de l'index
      approximatif ~130 ms une fois par processus ; cache ensuite ~0,07 ms ;
      correction « titeur » ~23 ms après échauffement ; suggestions de préfixe
      ~0,1–1,5 ms. La recherche fructueuse n'accède pas au vocabulaire.
- [x] Banc de mutations sur 250 notices : top-3 de la bonne suggestion ~93 %
      (substitution), ~99 % (inversion), ~96 % (omission, initiale, double
      faute) ; les échecs restants concernent surtout des jetons numériques ou
      des homonymes proches.
- [ ] Validation manuelle lecteur d'écran / navigateur de la combobox : non
      réalisée dans cette session ; les rôles ARIA, le clavier et les états
      sont couverts par le code et les tests serveur, `node --check` valide la
      syntaxe JS.
