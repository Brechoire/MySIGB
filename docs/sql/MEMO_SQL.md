# MEMO_SQL — memoire compacte

- Source : sql/base_fourmies_19_03_2026.sql, 3 811 084 014 o, SHA-256 8287509f055df878c6e8e15cb17ed58efebc56ef05833c062f4c7ce54758c9d4 ; .gz 571 458 668 o, SHA-256 69b672fc... (contenu suppose identique, a confirmer).
- Analyse : 2026-10-21, extracteur DDL local (flux, INSERT jamais accumules, 129 defauts masques, 0 portion non couverte).
- Mesures locales du 2026-11-25 (flux, sorties agregees seulement) : 71 313 notices, 87 457 exemplaires, 5 478 bulletins, 59 638 auteurs, 135 250 responsabilites, 40 771 notices_categories, 10 734 categories, 6 809 editeurs, 7 567 collections, 564 sous-collections, 3 341 series ; referentiels 20 types, 12 statuts, 12 sites, 35 sections, 3 codestats ; 0 rejet de parsing.
- Sentinelles mesurees : `notices.date_parution='0000-00-00'` 4 828 ; `notices.code` vide 8 296 ; `notices.year` vide 4 395 ; `exemplaires.expl_bulletin=0` 83 128 ; `exemplaires.expl_cb` vide 0 ; `bulletins.date_date` zero 13. Longueurs max : tit1 366, code 32, expl_cb 17, cote 35.
- `notices.typdoc` = code lettres PMB (a 61 733, g 4 069, j 3 307...) sans correspondance avec `docs_type` (ids 42, 96... ; `tdoc_codage_import` presque toujours vide) : espaces de codes distincts, conserver brut.
- Import catalogue du 25/11/2026 (`import_pmb_catalogue`) : 71 313 notices, 87 457 exemplaires, 5 478 bulletins, 59 638 auteurs, 135 214 responsabilites (36 doublons), 40 768 liaisons categories (3 rejets), 0 rejet de parsing, 13 239 references orphelines laissees NULL. `bulletins.bulletin_cb` n'est pas UNIQUE (208 doublons constates, tous conserves).
- Invariants : 619 CREATE + 619 DROP ; 0 FK declaree ; MyISAM x619 (totalite) ; utf8mb3 ; CB uniques (empr, exemplaires) ; PK pret = exemplaire.
- Hypotheses : liens par nommage (RELATIONS_SQL) ; comptes pro = empr categ 2 ; PMB v8 (declare).
- Pieges : 0000-00-00/''/0 ; PK composite responsability ; categories PK (num_noeud,langue) ; AUTO_INCREMENT != effectif ; INSERT statements != tuples != lignes.
- Decisions 21/10/2026 : perimetre complet ; dump reste dans sql/ (risque assume) ; doc dans docs/sql/ ; secrets non repris.
- Prochaines actions : import catalogue (apres 013), COUNT par annee, code PMB v8 (relances/amendes), correspondance comptes pro/sites, custom fields utilises ou non.
