# 060 — Localisation de recherche des adhérents

## Demande

Pouvoir choisir sur quelle localisation chercher un adhérent depuis
`/adherents/`, avec par défaut toutes les localisations pour le superadmin et
la localisation du compte pour une médiathèque. Vérifier les localisations et
les comptes auxquels elles sont reliées.

## Objectif

Relier durablement chaque compte à une localisation (`Compte.site`), alimenter
ce rattachement depuis PMB, et filtrer par localisation aussi bien la liste que
les suggestions d'autocomplétion. Un compte non-superadmin peut choisir une
autre localisation ou toutes les localisations ; sa localisation reste le
choix par défaut. La page initiale sans critère reste sans liste ni requête
sur les adhérents.

## Todolist

- [x] Ajouter `Compte.site` (FK nullable vers `catalogue.Site`, `SET_NULL`),
  la migration et l'affichage/édition dans l'admin et la fiche compte.
- [x] Alimenter `Compte.site` depuis `users.deflt_docs_location` dans
  `import_pmb_users`, avec compteurs de localisations résolues/inconnues et
  mise à jour des comptes existants.
- [x] Ajouter le sélecteur « Localisation » dans le formulaire principal
  (`site`, « Toutes les localisations » + sites) avec valeur par défaut selon
  le compte et choix libre.
- [x] Appliquer la localisation aux suggestions, à la liste et aux filtres ;
  transmettre la sélection depuis le script d'autocomplétion et recharger les
  suggestions au changement de localisation.
- [x] Retirer le doublon « Médiathèque » du formulaire de filtres en conservant
  un champ caché `site`.
- [x] Ajouter les tests et mettre à jour la documentation/version.

## Fait

- `accounts/models.py` + `accounts/migrations/0005_compte_site.py` :
  `Compte.site`, libellé « localisation de rattachement », aide indiquant que
  vide vaut toutes les localisations.
- `accounts/admin.py` : champ `site` dans les formulaires de création et de
  modification, colonne et `select_related` dans la liste admin.
- `accounts/views.py` + `accounts/templates/accounts/detail.html` : affichage
  de la localisation de rattachement et aide associée sur la fiche compte.
- `accounts/management/commands/import_pmb_users.py` : résolution de
  `deflt_docs_location` vers `Site` par `legacy_idlocation` ; assignation aux
  comptes créés et mise à jour des comptes existants ; sortie avec
  `localisations` et `localisations_inconnues`.
- `adherents/services.py` : `localisation_par_defaut()` (superadmin ou compte
  sans site → toutes ; sinon `site_id` du compte), `site_explicite` pour ne pas
  compter la valeur par défaut comme critère soumis, `lire_recherche()` avec
  `compte` et validation ciblée des filtres.
- `adherents/views.py` : transmet le compte connecté à la lecture des critères ;
  charge la liste des sites pour le sélecteur même sans critère, sans requête
  sur les adhérents, catégories ou statuts.
- `adherents/templates/adherents/index.html` : sélecteur « Localisation »
  accessible avec « Toutes les localisations », aide indiquant le défaut du
  compte ; suppression du sélecteur « Médiathèque » du bas et conservation de
  `site` en champ caché.
- `static/js/suggestions-adherents.js` : envoi systématique de `site` (y
  compris vide pour « Toutes ») et rechargement des suggestions au changement
  de localisation.
- Relation compte ↔ localisation vérifiée sur les données locales et le dump
  PMB : 22 comptes importés reliés via `deflt_docs_location` (12 localisations),
  `momignies` pointant vers Glageon (site 6) ; comptes sans rattachement :
  `jeranders` (superadmin), `v`, `v24`, `verif`, `cible` (legacy PMB 7 absent).
- `AGENTS.md`, `docs/sql/MAPPING_IMPORT.md`, `VERSION`, `package.json` et
  `package-lock.json` mis à jour en 0.8.0.

## Vérification

- [x] Migrations générées et cohérentes (`makemigrations --check --dry-run`).
- [x] `manage.py check` et `ruff check .` sans erreur.
- [x] `node --check static/js/suggestions-adherents.js` et `npm run build:css`.
- [x] Tests ciblés `accounts`, `adherents` et registre : 148 tests réussis.
- [x] Suite complète : 610 tests réussis.
- [x] Contrôle navigateur avec base temporaire : compte lié à Feron → sélecteur
  sur Feron par défaut, aucune liste initiale ; suggestions « CB » limitées à
  Feron ; passage à « Toutes les localisations » → 3 suggestions ; passage à
  Antoon Krings → seule suggestion de ce site ; axe WCAG 2.2 AA sans violation.
- [ ] Non vérifié : lecteur d'écran réel, appareil tactile physique, import sur
  le dump PMB réel (commande prête ; le dump local n'a pas été réimporté dans
  la base de travail).
