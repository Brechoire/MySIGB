# 013 — Import du catalogue PMB (notices, exemplaires, référentiels)

## Demande

Disposer d'une commande d'import qui charge le catalogue PMB du dump local
dans les modèles de l'app `catalogue` (créée en 011), pour que les pages de
consultation affichent les données réelles.

## Objectif

Commande `import_pmb_catalogue` : extraction en flux du dump, chargement par
lots dans l'ordre des dépendances, simulation par défaut, idempotente,
sortie agrégée sans données personnelles. Volumes mesurés (25/11/2026) :
71 313 notices, 87 457 exemplaires, 5 478 bulletins, 59 638 auteurs,
135 250 responsabilités, 40 771 notices-catégories, 10 734 catégories.

## Périmètre

**Dedans** : `docs_type`, `docs_statut`, `docs_location`, `docs_section`,
`docs_codestat`, `publishers`, `collections`, `sub_collections`, `series`,
`categories`, `authors`, `notices`, `bulletins`, `exemplaires`,
`responsability`, `notices_categories`.

**Dehors** : adhérents, prêts, réservations, finance, périodiques avancés ;
`titres_uniformes`, `notices_relations`, custom fields, médias.

## Conception

### Deux phases

1. **Extraction** (une seule lecture du dump, 3,6 Go) : seules les colonnes
   utiles des 16 tables cibles sont conservées, une ligne JSON par
   enregistrement dans un dossier temporaire (`/tmp`, supprimé à la fin).
   Comptages `lus` / `rejets` / `recodees`. Aucune écriture en base.
2. **Chargement** (si `--apply`) : dans l'ordre des dépendances,
   `bulk_create` par lots de 1 000, `bulk_update` pour les auto-références
   (`collection_parent`, `sub_coll_parent`, `author_see`, `tparent_id`).

Ordre : référentiels → éditeurs/collections → auteurs → notices → bulletins →
exemplaires → responsabilités → catégories de notices.

### Options

| option | rôle |
|---|---|
| `--source` | dump `.sql` local (obligatoire) |
| `--apply` | écrit en base (défaut : simulation) |
| `--rejets` | fichier JSON local des motifs de rejet (sans valeurs) |
| `--limite` | nombre maximum de lignes par table (essai) |
| `--garder-extraction` | conserve le dossier temporaire pour diagnostic |

### Transformations

- Décodage utf-8 → cp1252 → latin-1 (dump mixte constaté en 007).
- `0000-00-00` et dates invalides → `NULL` ; chaînes vides conservées pour
  les champs texte, CB vides → `NULL` (unicité).
- Codes-barres et ISBN/ISSN en chaînes, zéros initiaux préservés.
- `0` sur une FK → `NULL` ; référence absente → `NULL` + compteur
  `references_manquantes` (pas de rejet silencieux).
- `notices.typdoc` conservé brut.
- Doublons métier `responsability` dédupliqués sur
  `(notice, auteur, fonction, ordre)`.

### Idempotence

Clé `legacy_*` par table ; les lignes déjà présentes sont comptées
`existants` et ignorées (même sémantique que `import_pmb_users`). Les
liaisons sans identifiant propre (`responsabilite`, `notice_categorie`) sont
filtrées sur leur clé métier avant insertion.

### Confidentialité

Sortie = compteurs par table uniquement. Jamais de titre, nom, CB ni valeur
en clair. Le fichier `--rejets` ne contient que des motifs et des indices de
ligne. Dossier d'extraction temporaire supprimé, jamais dans le dépôt.

## Todolist

- [x] TDD : tests parsing (tuples, encodage, sentinelles) — RED
- [x] TDD : tests commande sur dump synthétique (dry-run, apply, idempotence,
  relations, doublons, sortie sans données) — RED puis 10/10
- [x] `catalogue/parsing.py` : parseur partagé (flux, tuples, décodage)
- [x] `import_pmb_catalogue` : extraction JSONL + chargement ordonné
- [x] Validation sur dump réel en `--limite=50`, puis `--apply` complet
- [x] Docs : `MAPPING_IMPORT.md` (statuts), `AGENTS.md`, `MEMO_SQL.md`
- [x] Vérifier : `check` + `test` + comptages en base
- [x] Suite : 014 navigation par modules, 015 notes de version.
- [ ] Prochain lot fonctionnel : recherche avancée ou adhérents.

## Rulings

- Pas de champ `legacy_id` sur `Responsabilite`/`NoticeCategorie` : leur clé
  métier unique suffit à l'idempotence.
- `sub_collections.sub_coll_parent` reste interprété comme une collection
  (hypothèse documentée) ; une référence inconnue laisse `parent=NULL`.
- `Bulletin.code_barres` n'est **pas** unique : PMB `bulletins.bulletin_cb`
  n'a aucune contrainte UNIQUE observée, et 208 doublons existent. La
  contrainte Django a été retirée (migration 0002) ; `ignore_conflicts` a
  aussi été retiré pour qu'aucune perte ne soit silencieuse.

## Fait

- `catalogue/parsing.py` : décodage utf-8 → cp1252 → latin-1, tuples SQL,
  colonnes `CREATE TABLE`. Testé par la commande sur dump synthétique.
- `import_pmb_catalogue` : extraction en une passe vers JSONL temporaire
  (colonnes utiles seulement), chargement ordonné par lots de 1 000,
  auto-références en `bulk_update`, `--apply`, `--rejets`, `--limite`,
  `--garder-extraction`.
- Import réel du 25/11/2026 : 71 313 notices, 87 457 exemplaires,
  5 478 bulletins, 59 638 auteurs, 135 214 responsabilités (36 doublons
  écartés), 40 768 liaisons catégories (3 rejets), 0 rejet de parsing,
  13 239 références orphelines de la source laissées NULL et comptées.
- Correction en cours de route : `bulletins.bulletin_cb` n'est pas unique
  (208 doublons) ; contrainte retirée et perte silencieuse supprimée.
- Pages réelles vérifiées sur la base peuplée : `/catalogue/` 200 (20 lignes,
  ~0,5 s), recherche 200, fiche 200, `/catalogue/exemplaires/` 200.
- Base de dev : 95 Mo (`db.sqlite3`, gitignoré).

## Vérification

- `./env/bin/python manage.py check` : 0 problème.
- `./env/bin/python manage.py test catalogue` : 35/35 OK (14 modèles,
  11 vues, 10 import).
- Suite complète : 92/92 OK (dont 10 tests de navigation de la refonte 014).
- Comptages en base identiques à l'extraction, sauf doublons et rejets
  explicités ci-dessus.
- Aucune donnée personnelle dans les sorties ; journaux de rejets limités à
  des motifs.
