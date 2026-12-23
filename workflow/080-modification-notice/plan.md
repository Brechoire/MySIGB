# 080 — Modification locale des notices et conversion WebP de la couverture

## Demande

Ajouter un bouton « Modifier la notice » sur la fiche notice et une page de
modification reprenant tous les éléments modifiables de la notice avec les
valeurs actuelles, y compris la couverture. La couverture peut être une URL ou
un fichier ; tout fichier image est converti et optimisé en WebP, avec aperçu.

## Analyse

- La fiche `/catalogue/<id>/` est en lecture seule ; les pages de modification
  existantes (adhérents) utilisent un `ModelForm` prérempli, une page accordable
  dédiée et un retour `next` sécurisé.
- `Notice` possède deux champs de couverture (`couverture` fichier local et
  `couverture_url` URL externe) et un import PMB qui réécrit les notices ; un
  indicateur `modifie_manuellement` est nécessaire pour préserver les
  modifications locales lors des réimports.
- Pillow est déjà une dépendance (`requirements.txt`) et WebP est supporté.

## Objectif

- Page `/catalogue/<notice_id>/modifier/` (`catalogue:notice_modifier`), page
  accordable `catalogue_modification` (groupe Catalogue, nécessite aussi la
  consultation des notices), avec bouton visible sur la fiche selon le droit.
- Formulaire `ModifierNoticeForm` prérempli : identification, édition,
  description matérielle, contenu, couverture, données techniques et gestion.
  Les relations auteurs/catégories/bulletins/exemplaires restent gérées hors de
  cette page dans ce premier périmètre.
- Couverture : URL http(s) ou fichier ; fichier toujours converti en WebP
  optimisé (Pillow, orientation EXIF, redimensionnement max 1200 px, qualité
  ajustée vers une cible de 300 Ko, source 10 Mo max), remplacement/suppression
  de l'ancien fichier après commit, aperçu serveur + JS natif.
- Import : `modifie_manuellement` protège la notice et sa couverture des
  réimports PMB (`notices_protegees`).

## Todolist

- [x] Créer la branche `080-modification-notice` depuis `origin/main`.
- [x] Ajouter `Notice.modifie_manuellement` + migration `0011` restaurant les
      triggers FTS après reconstruction SQLite.
- [x] Créer `catalogue/couvertures.py` (conversion/optimisation WebP).
- [x] Ajouter `ModifierNoticeForm` et le service de conversion.
- [x] Ajouter vue, URL, permission `catalogue_modification`, bouton sur la
      fiche, template `notice_modifier.html` et `static/js/apercu-couverture.js`.
- [x] Protéger les notices modifiées dans `import_pmb_catalogue`.
- [x] Ajouter les tests de modification, conversion, permissions, import et
      mettre à jour `acces/tests.py`.
- [x] Mettre à jour `AGENTS.md`, `README.md`, `VERSION`, `package.json`,
      `package-lock.json` (0.23.0) et ce plan.
- [x] Vérifier check, migrations, Ruff, tests complets et build CSS.

## Fait

- `catalogue/models.py` + migration `0011_notice_modifie_manuellement.py` :
  champ `modifie_manuellement`, restauration des triggers FTS SQLite.
- `catalogue/couvertures.py` : `convertir_couverture_webp` (validation
  d'image, orientation EXIF, alpha, `thumbnail` 1200 px, WebP qualité adaptative
  avec réduction progressive, nom déterministe `.webp`).
- `catalogue/forms.py` : `ModifierNoticeForm` (tous les champs scalaires de la
  notice + URL/fichier/suppression de couverture ; validation URL http(s),
  conflits fichier/suppression, sauvegarde atomique et nettoyage des fichiers
  via `transaction.on_commit`).
- `catalogue/views.py`, `urls.py`, `acces_pages.py` : `notice_modifier`,
  permission `catalogue_modification`, retour `next`.
- `catalogue/templates/catalogue/notice_detail.html` : bouton
  « Modifier la notice » conditionné par la permission.
- `catalogue/templates/catalogue/notice_modifier.html` : formulaire en sections,
  prévisualisation, erreurs accessibles ; `static/js/apercu-couverture.js`.
- `catalogue/management/commands/import_pmb_catalogue.py` : préserve les notices
  `modifie_manuellement` (y compris la série) et affiche `notices_protegees`.
- Tests : `catalogue/tests_modification.py` (16 tests), test d'import de
  préservation, mise à jour `acces/tests.py` (pages/permissions/sections).

## Vérification

- Fonctionnalités et composants réutilisés : `templates/partials/champ_formulaire.html`,
  `catalogue/partials/couverture.html`, helpers `_url_retour_sure` /
  `_libelle_retour`, services/modèles existants.
- Risques de requêtes N+1 : non applicable au formulaire (options de listes
  chargées par les champs `ModelChoiceField`) ; aucune boucle ORM ajoutée dans
  les vues.
- Nombre de requêtes SQL avant/après : non mesuré pour cette page de
  modification ; pas de budget existant sur cette nouvelle vue.
- Pagination et gestion des volumes : non applicable (formulaire unitaire).
- Pertinence des index : non applicable (aucun filtre/tri ajouté ; migration
  sans index).
- Pertinence du cache : non applicable (formulaire et permissions non mis en
  cache).
- Pertinence d'un rafraîchissement partiel avec HTMX : non applicable (page
  simple avec aperçu JS natif).
- Accessibilité et navigation clavier : erreurs `role="alert"` avec liens vers
  les champs, labels/help liés, aperçu avec `aria-live`, bouton visible et
  focusable ; vérification manuelle lecteur d'écran non réalisée.
- Permissions et confidentialité : accès refusé sans `catalogue_notices` ou
  `catalogue_modification` ; superusers couverts ; aucun fichier temporaire
  conservé côté serveur au-delà de `media/catalogue/couvertures/`.
- Tests ajoutés ou modifiés : `catalogue/tests_modification.py`,
  `catalogue/tests_import.py`, `acces/tests.py`.
- Commandes exécutées et résultats obtenus :
  - [x] `manage.py check` et `makemigrations --check --dry-run` : OK.
  - [x] `ruff check .` : aucune erreur.
  - [x] `manage.py test catalogue.tests_modification catalogue.tests_import acces.tests` :
        53 tests réussis.
  - [x] `manage.py test acces` : 59 tests réussis.
  - [x] `manage.py test` : 757 tests réussis.
  - [x] `npm run build:css` : `static/css/app.css` reconstruit.
  - [x] `manage.py migrate` : migration `catalogue.0011` appliquée en local.
  - [x] Aperçu navigateur (Playwright) sur `/catalogue/174/modifier/` : page
        rendue, sélection d'un PNG et aperçu blob affiché, statut `aria-live`
        mis à jour, aucun message d'erreur console.
- Limites et vérifications restant à effectuer : lecteur d'écran réel non
  testé ; édition des auteurs/catégories et récupération des images PMB
  différées hors périmètre.
