# 034 — Optimisations du catalogue

## Demande

Appliquer les corrections prioritaires de l'audit du catalogue, sans modifier
directement la base existante. Les optimisations doivent être portées par le
code et les migrations afin d'être recréées sur une base neuve et conservées
lors des imports suivants.

## Objectif

- Ajouter les index de tri et de filtre au modèle `Exemplaire` et à une
  migration, donc rejouables après suppression de `db.sqlite3`.
- Rendre les statuts et types d'exemplaires lisibles sans infobulle.
- Ajouter une pagination première/dernière page commune aux deux pages.
- Relier les exemplaires de périodiques à la notice de leur bulletin.
- Renforcer les tests de requêtes et d'affichage.
- Documenter la compression et le cache des fichiers statiques en production.

## Todolist

- [x] Créer la migration des index `Exemplaire`.
- [x] Afficher les libellés texte des statuts et types.
- [x] Factoriser la pagination et ajouter première/dernière page.
- [x] Ajouter le lien vers la notice du bulletin pour les périodiques.
- [x] Mettre à jour les tests concernés et ajouter des tests de requêtes.
- [x] Documenter la configuration statique de production.
- [x] Lancer Ruff, les checks Django, les tests et le build CSS.

## Fait

- Index `cote`, `(statut, code_barres)`, `(section, code_barres)`,
  `(site, code_barres)` et `(type_document, code_barres)` déclarés dans
  `Exemplaire.Meta.indexes`, avec la migration `0004_index_exemplaires`.
- Statuts et types affichés en texte, sans bouton ni infobulle ; le script
  `infobulle-icone.js` et ses styles dédiés ont été retirés.
- Pagination commune `templates/partials/pagination.html` avec première et
  dernière page, liens `rel=prev/next`, conservation des paramètres.
- Les exemplaires de périodiques pointent vers la notice de leur bulletin.
- Pagination en deux étapes pour les tris par libellé (`site`, `type_doc`,
  `statut`) afin de ne trier que des identifiants.
- Tests d'index, de requêtes, de libellés, de périodiques et de tris.
- `list_select_related` ajouté à l'admin des exemplaires pour éviter les
  requêtes FK par ligne.
- Test de cache du dernier plan rendu déterministe (résolution mtime).
- Configuration nginx de compression/cache documentée dans `COMMANDES.md`.

## Vérification

- [x] `ruff check .`
- [x] `./env/bin/python manage.py check`
- [x] `./env/bin/python manage.py makemigrations --check --dry-run`
- [x] `./env/bin/python manage.py test` (280 tests)
- [x] `npm run build:css`
- [x] Migration testée sur une copie temporaire : index créés et utilisés.
- [x] Vérifier que `db.sqlite3` n'a pas été modifié : empreinte SHA-256
  identique avant/après (`3356BDE9…C89C55`).
