# 077 — Historique complet des prêts en cartes enrichies

## Demande

Appliquer le même visuel travaillé à la page
`http://127.0.0.1:8000/prets/adherents/6764/`, historique complet des prêts d'un
adhérent.

## Objectif

- Partager le même rendu en cartes que les cinq derniers prêts archivés de la
  fiche adhérent : titre, cote, localisation et code-barres de l'exemplaire,
  période, durée et prolongations.
- Remplacer le tableau de l'historique complet par une liste de cartes
  accessible, paginée comme avant, sans débordement horizontal.
- Conserver le repli « Exemplaire inconnu / PMB … » lorsqu'un exemplaire n'est
  pas rattaché à un prêt archivé.

## Todolist

- [x] Extraire la carte de prêt archivé dans
      `prets/templates/prets/partials/carte_pret_archive.html`.
- [x] Utiliser ce partial dans `adherents/templates/adherents/detail.html`.
- [x] Remplacer le tableau de `prets/templates/prets/adherent.html` par une
      liste de cartes avec `aria-label` explicite, pagination conservée et
      suppression de l'avis de défilement horizontal devenu inutile.
- [x] Ajouter le repli « Exemplaire inconnu / PMB … » dans la carte.
- [x] Ajouter un test dans `prets/tests.py` vérifiant cote, localisation,
      code-barres, durée, prolongation et libellé accessible de la liste.
- [x] Mettre à jour `AGENTS.md`, `README.md`, `VERSION`, `package.json`,
      `package-lock.json` (0.21.0) et ce plan.
- [x] Vérifier check, migrations, Ruff, tests complets et build CSS.

## Fait

- `prets/templates/prets/partials/carte_pret_archive.html` : carte partagée
  (icône livre, document, `Cote`, `Localisation`, `Exemplaire`, période,
  durée, prolongations ; repli exemplaire inconnu avec identifiant PMB).
- `adherents/templates/adherents/detail.html` : la liste des cinq derniers
  prêts inclut simplement la carte partagée.
- `prets/templates/prets/adherent.html` : la section « Historique des prêts »
  utilise la même carte pour chaque prêt de la page paginée, avec
  `aria-label="Historique des prêts de …, du plus récent au plus ancien"`.
- Tests `prets/tests.py` :
  `test_page_adherent_historique_en_cartes_enrichies`.

## Vérification

- [x] `manage.py check` : aucun problème.
- [x] `makemigrations --check --dry-run` : aucune migration manquante.
- [x] `ruff check .` : aucune erreur.
- [x] `npm run build:css` : `static/css/app.css` reconstruit sans diff.
- [x] `manage.py test` : 733 tests réussis, dont 58 dans `prets` et 72 dans
      `adherents`.
- [ ] Non vérifié : rendu visuel manuel dans un navigateur réel.
