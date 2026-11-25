# 011 — Catalogue : visualisation en lecture seule

## Demande

Pouvoir visualiser le catalogue PMB repris : notices, exemplaires et leurs
référentiels (auteurs, éditeurs, collections, types, statuts, sites, sections,
catégories). Lecture seule pour ce lot.

## Objectif

App Django `catalogue` avec modèles miroirs PMB (identifiants source
conservés), vues de consultation (liste + recherche + fiche notice avec ses
exemplaires), tests TDD sur jeu synthétique. L'import réel du dump est traité
séparément (plan suivant, 013+) pour garder ce lot vérifiable et rapide.

## Périmètre

**Dedans** : `docs_type`, `docs_statut`, `docs_location`, `docs_section`,
`docs_codestat`, `publishers`, `collections`, `sub_collections`, `series`,
`categories`, `authors` ; `notices`, `bulletins`, `exemplaires`,
`responsability`, `notices_categories` ; liste des notices avec recherche,
fiche notice, liste des exemplaires.

**Dehors (assumé)** : import du dump (plan 013+) ; édition/création de notices ;
UNIMARC complet ; OPAC ; `titres_uniformes`, `notices_relations`, custom
fields, médias/thumbnails ; adresses éditeurs/sites (RGPD, non affichées).

## Contexte SQL (preuves)

Sources : `sql/schema-pmb.md`, `docs/sql/RELATIONS_BDD.md`, `DICTIONNAIRE_SQL.md`.
Aucune lecture du dump pour ce plan (hors étape 0 agrégée).

- `notices` (56 col.) : `notice_id` PK ; `tit1..tit4` ; `ed1_id`/`ed2_id` ;
  `coll_id`/`subcoll_id` ; `tparent_id` auto-réf. ; `typdoc` char(2) ;
  `niveau_biblio`/`niveau_hierar` char(1) ; `date_parution` sentinelle
  `0000-00-00` ; `prix`/`year`/`code` en chaînes ; `thumbnail_url` MEDIUMBLOB.
- `exemplaires` (29 col.) : `expl_id` PK ; `expl_cb` UNIQUE nullable ;
  `expl_notice` **et** `expl_bulletin` (0 = non utilisé) ; refs `expl_typdoc`,
  `expl_section`, `expl_statut`, `expl_location`, `expl_codestat`.
- `bulletins` (9 col.) : `bulletin_notice` (mère) + `num_notice`
  (dépouillement) ; `bulletin_cb` unique nullable.
- `responsability` (6 col.) : PK composite `(id, author, notice, fonction)` →
  doublons métier permis (audit A5).
- `notices_categories` (5 col.) : PK `(notice, num_noeud, num_vedette)`.
- 0 FK déclarée (MyISAM) ; AUTO_INCREMENT ≠ effectif (audit A9) ;
  encodage source utf8mb3.

## Todolist

- [x] Étape 0 : extraction bornée (comptages, sentinelles, distributions, longueurs), résultats agrégés dans `MEMO_SQL.md`
- [x] Plan + ledger de suivi
- [x] TDD : tests modèles (RED), puis `catalogue/models.py` (GREEN)
- [x] Migrations + admin lecture
- [x] TDD : tests vues (RED), puis vues/URLs/templates (GREEN)
- [x] Lien « Catalogue » dans la navigation (partials header + footer)
- [x] Docs : `MAPPING_IMPORT.md` (lignes catalogue), `AGENTS.md`
- [x] Vérifier : `check` + `test` + rendu manuel
- [ ] Prochaine demande : plan 013+ `import_pmb_catalogue`

## Conception

### Modèles (`catalogue/models.py`)

Tous portent leur identifiant PMB (`legacy_*`, unique) et des libellés FR avec
la colonne source. Référentiels : `Site`, `Section`, `StatutExemplaire`,
`TypeDocument`, `CodeStat`, `Editeur`, `Collection`, `SousCollection`, `Serie`,
`Categorie`, `Auteur`. Bibliographie : `Notice`, `Bulletin`, `Exemplaire`,
`Responsabilite`, `NoticeCategorie`.

Exclus de `notices` : `index_*`, `map_*`, `opac_*`, `thumbnail_url`,
`notice_is_new*` (caches/BLOB sans usage de consultation).

Contraintes : `Exemplaire.code_barres` unique nullable ; `Responsabilite`
unique `(notice, auteur, fonction, ordre)` ; `NoticeCategorie` unique
`(notice, categorie, num_vedette)` ; FK `empr` non créées (entiers legacy).

### URLs (`app_name = "catalogue"`)

| URL | nom | contenu |
|---|---|---|
| `/catalogue/` | `index` | liste paginée (20) + recherche `?q=` titre/complément/code, nb exemplaires |
| `/catalogue/<int:notice_id>/` | `notice_detail` | notice, auteurs + fonctions, catégories, bulletins, exemplaires |
| `/catalogue/exemplaires/` | `exemplaires` | liste paginée + recherche CB/cote, lien notice |

### Décisions

- `typdoc` char(2) conservé tel quel ; affichage via `TypeDocument` seulement
  si l'étape 0 prouve la correspondance avec `tdoc_codage_import`, sinon brut.
- Pas de CRUD : lecture seule, admin pour les corrections.

## Fait

- Étape 0 mesurée sur le dump local (lecture en flux, sorties agrégées) :
  71 313 notices, 87 457 exemplaires, 5 478 bulletins, 59 638 auteurs,
  135 250 responsabilités, 40 771 notices-catégories, 0 rejet de parsing.
  Sentinelles : 4 828 dates de parution à zéro, 83 128 `expl_bulletin=0`,
  8 296 codes vides ; longueurs max tit1 366, code 32, CB 17, cote 35.
- Découverte : `notices.typdoc` est un code lettres (`a`, `g`, `j`...) sans
  correspondance avec `docs_type` (ids entiers, `tdoc_codage_import` vide) —
  conservé brut, documenté dans `MEMO_SQL.md`.
- App `catalogue` : 16 modèles (11 référentiels + 5 bibliographiques), tous avec
  `legacy_*` unique, contraintes métier et libellés FR. Exclusions documentées.
- Admin Django enregistré pour corrections manuelles.
- Vues lecture seule : `/catalogue/` (pagination 20 + recherche titre/code),
  `/catalogue/<legacy_notice_id>/`, `/catalogue/exemplaires/` (recherche CB/cote).
- Navigation : liens Catalogue dans les partials header et footer (refonte 012).
- Docs : `MEMO_SQL.md` (mesures), `MAPPING_IMPORT.md` (lignes catalogue),
  `AGENTS.md` (app et pages).
- Ruling : le plan 013+ porte l'import (le numéro 012 est pris par la refonte UI).

## Vérification

- Étape 0 : extracteur testé sur fixture synthétique (5/5), puis 3,6 Go lus,
  `rejets_parsing: 0`.
- `./env/bin/python manage.py check` : 0 problème.
- `./env/bin/python manage.py test` : 72/72 OK (25 tests catalogue : 14 modèles
  + 11 vues, dont un garde-fou anti-N+1 sur les catégories ; 47 tests
  existants, dont la refonte 012).
- Rendu : liste (avec données et vide), fiche minimale, fiche complète,
  recherche et pagination couvertes par les tests de vues ; `/catalogue/`
  accessible uniquement connecté.
