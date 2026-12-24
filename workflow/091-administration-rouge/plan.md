# 091 — Accent rouge pour le module Administration

## Demande

Rendre le lien Administration du header rouge, ainsi que la sidebar du module
Administration, en reprenant le principe des couleurs de Catalogue et
Circulation, mais en rouge.

## Objectif

- L'onglet Administration du header est rouge en permanence (au repos et actif),
  indépendamment de la préférence d'inversion Catalogue/Circulation.
- La sidebar du module Administration (bureau et mobile) utilise le même accent
  rouge : icônes de groupe, liens actifs, pastilles et fonds clairs.
- Le contenu des pages Administration reste dans le bleu neutre actuel ; le
  rouge est limité à l'onglet et à la sidebar.

## Analyse

- `app/navigation.py` calcule `orange` pour le module Catalogue ou Circulation
  selon `Compte.inverser_couleurs` ; ce drapeau colore l'onglet et la sidebar,
  et `templates/base.html` l'applique aussi à `<main>` pour l'orange.
- `assets/css/input.css` déclare l'accent orange en réassignant les variables
  `--color-blue-*` vers la palette orange ; le header et la sidebar utilisent
  déjà ces classes bleues, donc un nouvel accent rouge peut réutiliser le même
  mécanisme.
- `templates/partials/header.html` colore les onglets Catalogue et Circulation
  en permanence et applique `data-accent` par onglet ; `sidebar.html` applique
  `data-accent` à la navigation complète (rendue en bureau et en mobile).
- Les contrastes AA sont conservés avec les teintes rouges foncées pour le
  texte et les bordures (`red-700` à `red-950`), et `red-50` pour les fonds
  actifs, selon la même correspondance que l'accent orange.

## Todolist

- [x] Ajouter le drapeau `rouge` du module et du contexte de navigation pour
  Administration, sans modifier `orange`.
- [x] Appliquer `data-accent="rouge"` à l'onglet Administration et à la sidebar
  Administration, sans l'appliquer à `<main>`.
- [x] Ajouter la correspondance des variables bleues vers la palette rouge
  dans `assets/css/input.css` et reconstruire `static/css/app.css`.
- [x] Ajouter les tests de navigation : onglet et sidebar rouges, onglet rouge
  hors module, indépendance vis-à-vis de l'inversion des couleurs, contenu non
  recoloré.
- [x] Mettre à jour la documentation utile et ce plan.
- [x] Exécuter les vérifications (tests ciblés, suite complète, check, Ruff,
  build CSS) et consigner les résultats réels.

## Fait

- `app/navigation.py` : `rouge` ajouté à chaque module (`id == "administration"`)
  et au contexte (`module_actif_id == "administration"`).
- `templates/partials/header.html` : l'onglet Administration reçoit
  `data-accent="rouge"` et reste coloré au repos comme actif.
- `templates/partials/sidebar.html` : `data-accent="rouge"` sur la navigation
  lorsque le module Administration est actif, pour les sidebars bureau et
  mobile.
- `assets/css/input.css` : bloc `[data-accent="rouge"]` réassignant les
  variables bleues vers la palette rouge ; `static/css/app.css` reconstruit.
- `home/tests_navigation.py` : trois tests ajoutés dans
  `AdministrationNavigationTest` (onglet + sidebar rouges et `<main>` inchangé,
  onglet rouge hors module, rouge conservé avec la palette inversée).
- `README.md` et `AGENTS.md` : principe de l'accent rouge Administration
  documenté.

## Vérification

- Fonctionnalités et composants réutilisés : mécanisme existant `data-accent`
  et variables `--color-blue-*` de `assets/css/input.css`, navigation et
  gabarits header/sidebar existants, suite `home.tests_navigation`.
- Risques de requêtes N+1 : aucun ; seul un booléen de contexte est ajouté, sans
  accès base de données supplémentaire.
- Nombre de requêtes SQL avant/après : identique (aucune requête ajoutée ni
  retirée).
- Pagination et gestion des volumes : non applicable.
- Pertinence des index : non applicable.
- Pertinence du cache : non applicable.
- Pertinence d'un rafraîchissement partiel avec HTMX : non applicable ; aucun
  comportement interactif modifié.
- Accessibilité et navigation clavier : textes rouges foncés sur blanc ou
  `red-50` (contrastes AA de la palette), repères non colorés conservés
  (`aria-current`, bordure et fond actifs, soulignement au survol), focus et
  navigation clavier inchangés. Contrôle visuel navigateur non réalisé.
- Permissions et confidentialité : inchangées ; l'onglet et la sidebar
  Administration restent réservés aux superusers.
- Tests ajoutés ou modifiés : `home/tests_navigation.py`
  (`test_administration_onglet_et_sidebar_en_rouge`,
  `test_onglet_administration_reste_rouge_hors_module`,
  `test_administration_reste_rouge_avec_palette_inversee`).
- Commandes exécutées et résultats obtenus :
  - [x] `./env/bin/python manage.py test` : 866 tests réussis.
  - [x] `./env/bin/python manage.py test home.tests_navigation` : 29 tests
    réussis.
  - [x] `./env/bin/python manage.py check` : OK.
  - [x] `./env/bin/python manage.py makemigrations --check --dry-run` :
    aucune migration.
  - [x] `ruff check .` : « All checks passed! ».
  - [x] `npm run build:css` : `static/css/app.css` reconstruit, bloc
    `[data-accent=rouge]` présent.
- Limites et vérifications restant à effectuer : contrôle visuel navigateur
  (bureau/mobile) non réalisé dans cette session.
