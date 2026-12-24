# 085 — Page Localisations des comptes en pleine largeur

## Demande

La page `/administration/localisations-comptes/` doit prendre toute la largeur
disponible.

## Analyse

- Le gabarit `accounts/administration_localisations.html` enveloppe tout le
  contenu dans `<div class="mx-auto max-w-5xl space-y-6">`, ce qui plafonne la
  largeur à 64 rem et centre le bloc.
- `templates/base.html` fournit déjà un conteneur `main` pleine largeur
  (`min-w-0 flex-1`) à côté de la sidebar ; les pages d'administration
  existantes (`prets/administration_parametres.html`,
  `home/administration.html`) utilisent un simple `<div class="space-y-6">`
  ou `space-y-8`.
- Les textes de lecture restent limités par `max-w-prose` sur les paragraphes
  d'introduction et d'aide, ce qui préserve le confort de lecture.

## Objectif

- Retirer la contrainte `mx-auto max-w-5xl` du conteneur principal de
  `accounts/administration_localisations.html` pour que la page occupe toute
  la largeur de la zone de contenu.

## Todolist

- [x] Créer la branche `085-elargir-localisations-comptes`.
- [x] Supprimer `mx-auto max-w-5xl` du conteneur principal du gabarit.
- [x] Mettre à jour `VERSION`, `package.json`, `package-lock.json` (0.25.1)
  et ce plan.
- [x] Exécuter les vérifications.

## Fait

- `accounts/templates/accounts/administration_localisations.html` : conteneur
  racine `space-y-6` (plus de largeur maximale ni de centrage).
- `VERSION`, `package.json`, `package-lock.json` : 0.25.1.

## Vérification

- Fonctionnalités et composants réutilisés : gabarit `base.html` et conteneur
  de contenu existants ; aucune nouvelle classe CSS introduite (`space-y-6`
  déjà compilée dans `static/css/app.css`).
- Risques de requêtes N+1 : non applicable (modification de gabarit seule).
- Nombre de requêtes SQL avant/après : inchangé.
- Pagination et gestion des volumes : non applicable.
- Pertinence des index : non applicable.
- Pertinence du cache : non applicable.
- Pertinence d'un rafraîchissement partiel avec HTMX : non applicable.
- Accessibilité et navigation clavier : structure, hiérarchie de titres,
  fieldsets et textes `max-w-prose` inchangés ; largeur pleine avec la même
  marge `px-4 sm:px-6 lg:px-8` du conteneur principal.
- Permissions et confidentialité : non applicable (aucune modification de
  vue, d'URL ou de droit).
- Tests ajoutés ou modifiés : aucun test spécifique (changement de classe CSS
  de gabarit) ; les tests existants de `accounts` couvrent la page.
- Commandes exécutées et résultats obtenus :
  - [x] `manage.py test accounts` : 96 tests réussis.
  - [x] `ruff check .` : aucune erreur.
  - [x] `manage.py check` : OK.
  - [x] `npm run build:css` : exécuté, contenu de `static/css/app.css`
        identique (aucun changement CSS à versionner).
- Limites et vérifications restant à effectuer : contrôle visuel navigateur
  de la page sur bureau et mobile.
