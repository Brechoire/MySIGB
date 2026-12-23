# 078 — Couvertures des notices depuis PMB et visuel de remplacement

## Demande

Afficher la couverture des notices dans MySIGB à partir du champ PMB
`notices.thumbnail_url`, conserver les URL externes directes (Amazon, Decitre,
etc.), extraire localement les images embarquées, différer les images servies
par PMB et afficher un visuel « Pas de couverture » lorsqu'il n'y a pas
d'image.

## Objectif

- Ajouter les champs `Notice.couverture` (fichier local) et
  `Notice.couverture_url` (URL externe directe).
- Lire `thumbnail_url` dans `import_pmb_catalogue` : extraire les images
  `data:image/...;base64,...` dans `media/catalogue/couvertures/`, conserver
  les URL externes, ignorer les URL PMB (récupération ultérieure) et les
  valeurs invalides, sans écraser un fichier inchangé et en supprimant
  l'ancien fichier remplacé.
- Afficher la couverture sur la fiche notice et les cartes du catalogue, avec
  repli « Pas de couverture » et remplacement automatique en cas d'image
  cassée.
- Ne pas committer `media/` : les fichiers locaux seront copiés sur le serveur
  en production.

## Todolist

- [x] Ajouter `couverture` et `couverture_url` à `Notice` + migration `0010`
      avec restauration des triggers FTS après reconstruction SQLite.
- [x] Étendre `COLONNES["notices"]` et `Chargeur` (`_couverture_notice`,
      compteurs de rapport, validation Pillow/base64/URL).
- [x] Créer le partial `catalogue/partials/couverture.html` et
      `static/js/couvertures.js`.
- [x] Intégrer la couverture à la fiche notice et aux cartes ; précharger les
      champs dans `_annoter_page_notices`.
- [x] Ajouter les tests d'import (URL externe, data URI, dry-run, PMB/invalide,
      remplacement/suppression du fichier) et d'affichage (fiche, cartes).
- [x] Mettre à jour `AGENTS.md`, `README.md`, `VERSION`, `package.json`,
      `package-lock.json` (0.22.0) et ce plan.
- [x] Vérifier check, migrations, Ruff, tests complets et build CSS.

## Fait

- `catalogue/models.py` : `couverture = ImageField(upload_to="catalogue/couvertures/")`
  et `couverture_url = URLField(max_length=1000)` ; migration
  `0010_notice_couverture_notice_couverture_url.py` avec `RunPython` de
  restauration des triggers FTS (`catalogue_notice_fts_ai/ad/au`) et rebuild.
- `catalogue/management/commands/import_pmb_catalogue.py` : lecture de
  `thumbnail_url`, validation `data:image` (base64 + Pillow, 2 Mo max),
  hash SHA-1 pour nommer les fichiers locaux, reprise idempotente, suppression
  des anciens fichiers remplacés, compteurs `couvertures: fichiers=… urls=…
  ignorees=… pmb_differees=…`.
- `catalogue/templates/catalogue/partials/couverture.html`,
  `catalogue/templates/catalogue/notice_detail.html`,
  `catalogue/templates/catalogue/partials/resultats_cartes.html`,
  `static/js/couvertures.js`, `templates/base.html` : affichage local/URL,
  repli « Pas de couverture » et gestion des erreurs de chargement.
- Tests : `catalogue/tests_import.py`, `catalogue/tests.py`,
  `catalogue/tests_affichage.py`.

## Vérification

- [x] `manage.py check` : aucun problème.
- [x] `makemigrations --check --dry-run` : aucune migration manquante.
- [x] `ruff check .` : aucune erreur.
- [x] `npm run build:css` : `static/css/app.css` reconstruit.
- [x] `manage.py test` : 740 tests réussis, dont 276 dans `catalogue`.
- [x] Migration `catalogue.0010` appliquée sur la base locale (`manage.py migrate`).
- [x] Simulation import sur le dump réel `sql/base_22_12_2026.sql` : 70 096
      notices, 0 rejet ; `--apply` non exécuté sur la base locale.
- [ ] Non vérifié : test manuel navigateur réel, récupération des images PMB
      (certificat client indisponible, différée).
