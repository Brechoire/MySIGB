# 047 — Formulaire de recherche avancée du catalogue

## Demande

Ajouter sur `/catalogue/` un formulaire de recherche avancée inspiré de PMB
(Auteur/titre, Éditeur/collection, Exemplaire), modernisé selon le design
MySIGB, avec des requêtes rapides et accessibles.

## Objectif

- Intégrer un formulaire multi-critères dans `/catalogue/` sans casser la
  recherche simple, ses suggestions, sa correction orthographique et ses modes
  d'affichage.
- Critères disponibles : tous champs indexés, titre, auteur, catégorie, types
  de notice, statut de notice, dates, ISBN/ISSN, identifiant notice, éditeur,
  collection, sous-collection, série, exemplaire (code-barres, cote, site,
  section, statut, type).
- Onglets accessibles progressifs (sans JS tous les panneaux restent visibles),
  design responsive Tailwind/Preline, compteurs de facettes mis en cache.
- Requêtes optimisées : FTS5 pour les textes, sous-requêtes `IN`/`EXISTS`,
  index SQLite ciblés, pagination et annotations mutualisées, paramètres
  conservés en pagination et changement de mode.
- Critères actifs affichés en puces supprimables, erreurs de formulaire
  accessibles.

## Hors périmètre

- Index décimale, oeuvre/expression, paniers, Z39.50, expression booléenne et
  documents numériques (données absentes ou trop partielles).

## Todolist

- [x] Libellés/facettes/options et formulaire de validation (`forms.py`,
      `recherche_avancee.py`).
- [x] Constructeur de requêtes avancées et index SQLite.
- [x] Refonte de la vue `index` et mutualisation des annotations de page.
- [x] Gabarit de recherche avancée, onglets progressifs et conservation des
      filtres.
- [x] Styles CSS et script d'onglets/date.
- [x] Tests dédiés et mise à jour des tests de requêtes/comportement.
- [x] Vérifications complètes et mesures de latence.

## Fait

- `catalogue/forms.py` : formulaire `RechercheAvanceeForm` avec validation des
  dates souples (`AAAA`, `MM/AAAA`, `JJ/MM/AAAA`, ISO), identifiant numérique,
  critères actifs, onglet actif et erreurs accessibles.
- `catalogue/recherche_avancee.py` : libellés Types/Statuts, facettes et
  options d'exemplaires mises en cache par état de base, bornes de dates et
  construction du queryset avancé.
- Recherche « Tous les champs » via union SQL FTS5 + autorités indexées
  (auteurs, catégories, éditeurs, collections, sous-collections, séries), avec
  échappement `LIKE` ; filtres spécifiques par sous-requêtes `IN`/`EXISTS` ;
  filtre Exemplaire incluant les exemplaires rattachés par bulletin.
- Vue `index` unique pour recherche simple et avancée : comptage unique via
  `_PaginatorTotal`, annotation mutualisée des résultats, conservation des
  critères dans la pagination et le changement de mode d'affichage, correction
  orthographique conservée pour `q` seul.
- Formulaire intégré à `/catalogue/` : trois onglets progressifs (Auteur/titre,
  Éditeur/collection, Exemplaire), cases à cocher Types/Statuts avec compteurs,
  dates exacte/période, sélecteurs d'exemplaires, critères actifs supprimables,
  erreurs reliées aux champs, CSS et JS `recherche-avancee.js`.
- Migrations `catalogue.0007` (index `typdoc`, `statut`, `date_parution`) et
  `catalogue.0008` (index de tri `titre`, `legacy_notice_id`).
- Tests : `catalogue/tests_recherche_avancee.py` (requêtes, dates, doublons,
  exemplaires par bulletin, erreurs, onglets, pagination, affichage).

## Vérification

- [x] `manage.py check` : aucun problème.
- [x] `manage.py makemigrations --check --dry-run` : aucune migration en attente.
- [x] `manage.py test --verbosity 1` : **484 tests réussis**.
- [x] `ruff check .` : aucune erreur.
- [x] `node --check` sur `recherche-avancee.js` et
      `suggestions-catalogue.js` : syntaxe valide.
- [x] `npm run build:css` : CSS reconstruit.
- [x] `git diff --check` : pas d'erreur (avertissements CRLF préexistants).
- [x] Mesures locales (71 313 notices, cache chaud) : page initiale ~7 ms
      (3 requêtes), `auteur=hugo` ~18 ms, combinaison auteur+catégorie+type
      ~13 ms (4 requêtes), `q=hugo` ~23 ms, plage de dates large ~89 ms,
      critère exemplaire ~61 ms ; jeton `titeur` avec correction ~54 ms après
      échauffement (première construction des caches ~210 ms une fois).
- [ ] Validation manuelle lecteur d'écran de la barre d'onglets et des
      critères actifs : non réalisée dans cette session ; le HTML ARIA, le
      clavier et le fallback sans JavaScript sont couverts par le code et les
      tests serveur.
- Note : les libellés des codes `typdoc` rares (`i`, `l`, `m`, `r`, `x`, `y`)
      et du statut `4` sont des propositions à confirmer avec l'établissement ;
      le mapping est centralisé dans `catalogue/recherche_avancee.py`.
