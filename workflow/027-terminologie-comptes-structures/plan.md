# 027 — Terminologie des comptes : « Structure » au lieu de « Médiathèque »

## Demande

Les comptes staff ne sont pas que des médiathèques (ex. portage à domicile).
Il faut un terme parapluie : **Structure**.

## Objectif

Mapping : `is_superuser` → **Administrateur** (technique), `is_staff` →
**Structure** (un compte par structure utilisatrice : médiathèque, portage à
domicile, etc.), standard → **Agent** (inchangé). Mêmes fichiers que le 026,
simple substitution visible.

## Todolist

- [x] `accounts/views.detail` : rôle « Structure », aide `est_staff` reformulée
- [x] `accounts/templates/accounts/detail.html` : badge + fil d'Ariane « Structures »
- [x] `home/templates/home/index.html` : carte, section, annuaire, tableau, stats, état vide
- [x] `home/templates/home/administration.html` : « Comptes structures » + descriptif
- [x] `app/navigation.py` : « Structures enregistrées », « Comptes structures »
- [x] `home/views.py` : commentaires
- [x] Tests : `accounts/tests_acces.py`, `home/tests.py`, `home/tests_navigation.py`, `home/tests_accessibilite.py`
- [x] Vérifier : `check` + `test` + `build:css` + `git diff --check`

## Fait

- Ancres techniques inchangées (`#comptes`, `id="comptes"`, clé `stats.staff`).
- Hors périmètre (inchangés) : historique `workflow/`, noms de sites du catalogue,
  identité du réseau (« réseau de médiathèques »), module « Administration »,
  « Gérer dans l'admin », badge « Agent ».

## Vérification

- `./env/Scripts/python manage.py check` : OK.
- `./env/Scripts/python manage.py test` : OK (212 tests).
- `npm run build:css` : OK (aucune nouvelle classe, rebuild de cohérence).
- `git diff --check` : propre.
- À la charge du demandeur : relecture visuelle fiche + accueil + administration.
