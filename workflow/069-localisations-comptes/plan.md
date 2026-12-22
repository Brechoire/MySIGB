# 069 — Administration des localisations de comptes

## Demande

Le compte « Le 36 » (`anor`) voyait tous les retards car aucun compte n'avait
de localisation liée (`Compte.site` vide). Créer un module d'administration
réservé aux superusers permettant de relier les comptes agents à une
localisation, sur le modèle de la gestion des groupes et permissions, avec une
interface accessible RGAA/WCAG AA et responsive.

## Objectif

- Page `/administration/localisations-comptes/` réservée aux superusers, hors
  pages accordables par groupe, avec carte sur `/administration/` et lien dans
  la sidebar Administration.
- Formulaire unique listant les comptes non-superusers (nom, identifiant,
  actif/inactif, groupes en lecture seule) avec un choix de localisation par
  compte (« Toutes les localisations (aucune) » ou un site).
- Enregistrement atomique des seuls comptes modifiés ; validation serveur de la
  liste des sites ; message de confirmation ; champ absent non modifié.
- `site_defini_manuellement` sur `Compte` : un changement de localisation
  (y compris son effacement) marque le compte comme défini manuellement pour
  que `import_pmb_users` ne le remplace plus ; l'admin Django expose le champ
  et le coche si `site` est modifié.
- Superusers exclus du formulaire : ils voient toujours tous les sites.
- Accessibilité RGAA 4.1.2 AA / WCAG 2.2 AA et responsive : labels associés,
  fieldset/legend, erreurs `role="alert"` et focus sur le premier champ invalide,
  contrastes, cibles `min-h-11`, empilement mobile sans débordement.
- Hors périmètre : restriction des autres pages Prêts, édition des groupes ou
  des rôles depuis ce module, réimport PMB automatique.

## Todolist

- [x] Ajouter `site_defini_manuellement` au modèle `Compte` et la migration
      `accounts/0006_compte_site_defini_manuellement.py`.
- [x] Mettre à jour `import_pmb_users` pour ne pas écraser les localisations
      définies manuellement et `CompteAdmin` pour exposer/marquer le champ.
- [x] Créer `LocalisationsComptesForm` (champs dynamiques, validation, lignes
      pour le gabarit, enregistrement transactionnel des seuls changements).
- [x] Créer la vue `accounts_admin:localisations`, son URL
      (`/administration/localisations-comptes/`), le gabarit accessible et la
      déclarer dans `accounts/acces_pages.py` (`VUES_EXCLUES`).
- [x] Intégrer la navigation (sidebar Administration) et la carte du tableau de
      bord `/administration/`.
- [x] Écrire les tests d'accès, de liste, de mise à jour, d'effacement, de site
      invalide, de champs forgés/absents, de cas vide, de navigation et
      d'import PMB ; mettre à jour les tests de navigation.
- [x] Reconstruire `static/css/app.css` et mettre à jour `AGENTS.md`,
      `README.md`, `COMMANDES.md`, `VERSION`, `package.json`,
      `package-lock.json` (0.13.0) et ce plan.
- [x] Vérifier check, migrations, Ruff, suite complète, build CSS, navigateur
      bureau/mobile et Axe WCAG 2.2 AA.

## Fait

- Modèle `Compte.site_defini_manuellement` (booléen, défaut `False`) et
  migration `0006`; admin Django : champs `site` et `site_defini_manuellement`
  éditables, `save_model` marque le compte manuel quand `site` change.
- `import_pmb_users` ne réécrit plus `site` si `site_defini_manuellement` est
  vrai ; les nouveaux comptes et les comptes non marqués conservent le
  rattachement automatique depuis `deflt_docs_location`.
- `LocalisationsComptesForm` dans `accounts/forms.py` : champs `ChoiceField`
  par compte non-superuser, liste des sites validée côté serveur, lignes prêtes
  pour le gabarit, enregistrement `transaction.atomic()` des seuls comptes dont
  la localisation change avec `site_defini_manuellement=True` ; un champ absent
  n'est pas modifié.
- Vue `accounts.views.localisations_comptes` (`@superuser_requis`,
  GET/POST), URL `accounts_admin:localisations` montée sous
  `/administration/localisations-comptes/`, template
  `accounts/templates/accounts/administration_localisations.html` (fieldset
  par compte, legends masquées, labels avec contexte sr-only, erreurs
  `role="alert"`, aide, état vide, `focus-erreur.js`), exclue de `PageAcces`
  dans `accounts/acces_pages.py`.
- Navigation : lien « Localisations des comptes » dans la sidebar
  Administration (`app/navigation.py`) et carte sur
  `home/templates/home/administration.html`.
- Tests : `accounts/tests_localisations.py` (10 tests), tests import PMB et
  admin dans `accounts/tests.py`, tests de navigation `home/tests_navigation.py`.
- Documentation et version : `AGENTS.md`, `README.md`, `COMMANDES.md`,
  `VERSION`, `package.json`, `package-lock.json` portés à 0.13.0.

## Vérification

- [x] `manage.py check` sans erreur ; `makemigrations --check --dry-run` :
      aucun changement.
- [x] `ruff check .` : tout passe.
- [x] `manage.py test` : 680 tests réussis.
- [x] `npm run build:css` : `static/css/app.css` reconstruit.
- [x] Navigateur (Playwright) à 1 440 px et 320 px sur `/administration/` et
      `/administration/localisations-comptes/` : 4 cartes sur le tableau de
      bord, formulaire lisible (23 comptes affichés, superuser sans champ),
      aucun débordement horizontal (`scrollWidth == innerWidth` à 320 px),
      enregistrement d'une localisation et message « La localisation de 1
      compte a été mise à jour. », sélection conservée et badge « Localisation
      définie manuellement » ; Axe WCAG 2.2 AA : 0 violation sur les deux pages
      (bureau et mobile).
- [ ] Non vérifié : lecteur d'écran réel, appareil tactile physique, rendu
      `forced-colors` en conditions réelles.
