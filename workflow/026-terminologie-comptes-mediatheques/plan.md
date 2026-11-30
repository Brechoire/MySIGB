# 026 — Terminologie des comptes : Administrateur / Médiathèque / Agent

## Demande

Le terme « Administrateur » ne convient pas : une médiathèque n'est pas admin.
Système réel : un superuser (tous les droits), des comptes staff (un par
médiathèque, pas un par agent), et plus tard des lecteurs rattachés à une
médiathèque (pas encore ajoutés).

## Objectif

Mapping validé : `is_superuser` → **Administrateur** (technique, tous droits),
`is_staff` → **Médiathèque** (un compte par structure), standard → **Agent**
(inchangé, cas rares type comptes techniques). Renommage complet du vocabulaire
visible (badges fiche + annuaire, titres, annuaire, navigation, administration).

## Todolist

- [x] `accounts/views.detail` : rôle « Administrateur » / « Médiathèque » / « Agent », aides `est_staff` / `est_superuser` reformulées
- [x] `accounts/templates/accounts/detail.html` : badges + fil d'Ariane « Médiathèques »
- [x] `home/templates/home/index.html` : carte, section, annuaire, tableau (badges + en-tête + caption), stats, état vide
- [x] `home/templates/home/administration.html` : « Comptes médiathèques » + descriptif
- [x] `app/navigation.py` : « Médiathèques enregistrées », « Comptes médiathèques »
- [x] `home/views.py` : stat staff = médiathèques (hors superusers) + commentaires
- [x] Tests : `accounts/tests_acces.py` (badges par rôle, anciens libellés absents), `home/tests.py`, `home/tests_navigation.py`
- [x] Vérifier : `check` + `test` + `build:css` + `git diff --check`

## Fait

- Ancres techniques inchangées (`#comptes`, `id="comptes"`, clé `stats.staff`) : seul le texte visible change, aucun lien cassé.
- « Gérer dans l'admin », « Ouvrir dans l'admin », module « Administration » conservés : ils désignent l'interface technique Django, pas un rôle.
- Badge « Agent » conservé pour les comptes standard non-staff (ex. techniques) ; les lecteurs ne sont pas encore dans le système (hors périmètre).
- Anciens libellés « Superadministrateur » / « Administrateur » (rôle staff) supprimés des gabarits.

## Vérification

- `./env/Scripts/python manage.py check` : OK.
- `./env/Scripts/python manage.py test` : OK (suite complète).
- `npm run build:css` : OK (aucune nouvelle classe, rebuild de cohérence).
- `git diff --check` : propre.
- À la charge du demandeur : relecture visuelle fiche + accueil + administration.
