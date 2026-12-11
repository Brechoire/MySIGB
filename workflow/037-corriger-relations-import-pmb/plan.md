# 037 — Corriger les relations PMB et durcir le parseur SQL

> **Pour l'agent :** exécuter les tâches dans l'ordre, en TDD. Chaque case
> cochée doit être appuyée par une sortie de commande réelle. Les commits
> précèdent la reconstruction des données (tâche 5).

**Objectif :** aligner `catalogue` sur les relations réelles de PMB
(`notices.tparent_id` → `series`, `collections.collection_parent` →
`publishers`) et supprimer les corruptions du parseur de dump SQL.

**Architecture :** modèles miroirs en lecture seule ; l'import rejoue le dump
local. Le parseur lit le dump en flux, reconstruit les instructions SQL
complètes (multilignes), applique la liste de colonnes explicite et décode les
échappements MySQL. La reconstruction du catalogue est opérationnelle, pas une
migration de données : les tables sont vidées puis réimportées.

**Stack :** Django 6.1, Python 3.12, SQLite/FTS5, Ruff, tests Django.

**Spec :** audit « Base de données et import PMB » du 11/12/2026, validé sur
`sql/base_fourmies_19_03_2026.sql` et le code PMB 8.x.

## Demande

Corriger les deux relations bibliographiques erronées, les tests qui les
valident, et les trois anomalies du parseur SQL. Reconstruire le catalogue
local pour réparer les liens et les textes déjà corrompus.

## Contraintes globales

- Branche `037-corriger-relations-import-pmb`, créée depuis `036` : les lots
  035 et 036 ne sont pas encore fusionnés dans `main`.
- Ne jamais exposer de données personnelles ou bibliographiques dans la sortie
  des commandes.
- Import en simulation par défaut ; `--apply` pour écrire.
- Aucune nouvelle dépendance Python.
- UI en français ; libellé « Série » sur la fiche notice.
- `VERSION` et `package.json` bumpés ensemble (0.2.0 → 0.2.1).
- Le catalogue SQLite est reconstructible : aucune saisie manuelle.

## Structure des fichiers

- Modifier : `catalogue/models.py` (relations), `catalogue/views.py`,
  `catalogue/templates/catalogue/notice_detail.html`,
  `catalogue/management/commands/import_pmb_catalogue.py`,
  `catalogue/parsing.py`, `accounts/management/commands/import_pmb_users.py`.
- Créer : `catalogue/migrations/0005_relations_pmb.py`,
  `catalogue/tests_parsing.py`.
- Modifier les tests : `catalogue/tests.py`, `catalogue/tests_import.py`,
  `accounts/tests.py`.
- Documentation : `docs/sql/RELATIONS_SQL.md`, `docs/sql/MAPPING_IMPORT.md`,
  `VERSION`, `package.json`, ce plan.

## Tâches

### Tâche 1 — Relations `Notice.serie` et `Collection.editeur`

**Fichiers :** `catalogue/models.py`, `catalogue/views.py`,
`catalogue/templates/catalogue/notice_detail.html`,
`catalogue/management/commands/import_pmb_catalogue.py`,
`catalogue/tests.py`, `catalogue/tests_import.py`,
`catalogue/migrations/0005_relations_pmb.py`.

**Interfaces :**
- `Notice.serie` : FK vers `Serie`, `related_name="notices"`, null.
- `Collection.editeur` : FK vers `Editeur`, `related_name="collections"`, null.
- `SousCollection.parent` reste une FK vers `Collection`.

- [x] **1.1** Écrire les tests de modèle qui échouent avec l'API cible :
  `Notice(serie=serie)` et `Collection(editeur=editeur)`, avec assertions sur
  les relations inverses `serie.notices` et `editeur.collections`.
- [x] **1.2** Adapter le dump synthétique de `tests_import.py` pour reproduire
  les collisions d'identifiants : série `1000` et notice `1000`, éditeur `10`
  et collection `10`. Ajouter les assertions `.serie.nom == "Ma série"` et
  `.editeur.nom == "Editeur X"`.
- [x] **1.3** Lancer les tests ciblés : ils doivent échouer (`serie`/`editeur`
  inconnus, ancienne relation utilisée).
- [x] **1.4** Modifier les modèles : remplacer `titre_parent` par `serie`
  (FK `Serie`) et `parent` par `editeur` (FK `Editeur`).
- [x] **1.5** Modifier l'import :
  `_maj_auto_reference(Notice, "notices", "tparent_id", ..., "serie", Serie,
  "legacy_serie_id")` et
  `_maj_auto_reference(Collection, "collections", "collection_parent", ...,
  "editeur", Editeur, "legacy_ed_id")`.
- [x] **1.6** Modifier la fiche notice : `select_related("serie")`, libellé
  « Série », affichage du nom sans lien vers une notice.
- [x] **1.7** Créer la migration `0005_relations_pmb.py` : ajout des nouveaux
  champs, suppression des anciens, puis recréation des triggers FTS SQLite
  (`catalogue_notice_fts_ai`, `_ad`, `_au`) et `rebuild` de l'index. Les
  triggers sont perdus lors de la reconstruction de la table par SQLite.
- [x] **1.8** Lancer `./env/bin/python manage.py test` : toute la suite doit
  passer, y compris les tests FTS.
- [x] **1.9** Commit : `fix(catalogue): corriger les relations PMB notices/series et collections/editeurs`.

### Tâche 2 — Durcir le parseur de dump catalogue

**Fichiers :** `catalogue/parsing.py`,
`catalogue/management/commands/import_pmb_catalogue.py`,
`catalogue/tests_parsing.py`, `catalogue/tests_import.py`.

**Interfaces :**
- `parsing.instruction_complete(texte: str) -> bool` : vrai si l'instruction
  se termine par un `;` hors chaîne, commentaire ou identifiant.
- `parsing.colonnes_insert(texte: str) -> list[str]` : colonnes d'une liste
  explicite `(...)`.
- `parsing.decouper_valeurs` décode `\0`, `\b`, `\n`, `\r`, `\t`, `\Z`,
  `\\`, `\'`, `\"`, conserve `\%`/`\_` et lève `ValueError` sur chaîne non
  terminée.
- `INSERT_RE` accepte `INSERT [IGNORE] INTO \`table\` (\`a\`, \`b\`) VALUES`.

- [x] **2.1** Écrire `catalogue/tests_parsing.py` avec les cas suivants :
  échappements MySQL, apostrophe échappée/doublée, `\%`/`\_`, chaîne non
  terminée, `instruction_complete` avec `;` dans une chaîne ou un commentaire.
- [x] **2.2** Ajouter les tests d'intégration `extraire` : INSERT multiligne,
  colonnes explicites inversées, colonnes explicites sans CREATE, `INSERT
  IGNORE`, valeur `Ligne1\nLigne2` restituée avec un vrai saut de ligne.
- [x] **2.3** Lancer ces tests : ils doivent échouer sur les anomalies
  reproduites.
- [x] **2.4** Implémenter `instruction_complete`, `colonnes_insert`, le
  décodage des échappements et la détection de chaîne non terminée.
- [x] **2.5** Réécrire `extraire` pour accumuler les instructions jusqu'au `;`
  réel, utiliser la liste de colonnes explicite quand elle existe, et rejeter
  proprement les instructions incomplètes en fin de fichier.
- [x] **2.6** Lancer `./env/bin/python manage.py test catalogue.tests_parsing
  catalogue.tests_import`.
- [x] **2.7** Commit : `fix(catalogue): durcir le parseur des dumps SQL PMB`.

### Tâche 3 — Mutualiser le parseur avec l'import des comptes

**Fichiers :** `accounts/management/commands/import_pmb_users.py`,
`accounts/tests.py`.

- [x] **3.1** Ajouter un test d'import d'un compte dont le prénom contient
  `Ligne1\nLigne2`, et un test d'INSERT users multiligne.
- [x] **3.2** Lancer ces tests : ils doivent échouer.
- [x] **3.3** Remplacer le parseur local par `catalogue.parsing`
  (`decouper_valeurs`, `iter_tuples`, `instruction_complete`, `colonnes_create`)
  et accumuler les instructions comme dans le catalogue.
- [x] **3.4** Relancer `./env/bin/python manage.py test accounts`.
- [x] **3.5** Commit : `refactor(accounts): partager le parseur SQL du catalogue`.

### Tâche 4 — Documentation et version

**Fichiers :** `docs/sql/RELATIONS_SQL.md`, `docs/sql/MAPPING_IMPORT.md`,
`VERSION`, `package.json`, ce plan.

- [x] **4.1** Remplacer l'hypothèse `notices.tparent_id` → `notices` par
  `series.serie_id`, et ajouter `collections.collection_parent` →
  `publishers.ed_id` avec les preuves (code PMB + statistiques du dump).
- [x] **4.2** Mettre à jour `MAPPING_IMPORT.md` : relations corrigées, parseur
  durci, date de reconstruction.
- [x] **4.3** Bumper `VERSION` et `package.json` à `0.2.1`.
- [x] **4.4** Commit : `docs(catalogue): documenter les relations PMB corrigées`.

### Tâche 5 — Reconstruire le catalogue local

> Opération destructive mais réversible par la sauvegarde. Les commits 1 à 4
> doivent exister avant de lancer.

- [x] **5.1** Sauvegarder `db.sqlite3` dans
  `/tmp/opencode/db.sqlite3.avant-037.bak`.
- [x] **5.2** Vider les tables `catalogue_*` dans l'ordre des dépendances
  (responsabilite, noticecategorie, exemplaire, bulletin, notice, auteur,
  categorie, serie, souscollection, collection, editeur, codestat,
  typedocument, statutexemplaire, section, site). Vérifier que le compte et
  l'identité du réseau ne sont pas touchés.
- [x] **5.3** Appliquer les migrations.
- [x] **5.4** Lancer
  `./env/bin/python manage.py import_pmb_catalogue --source=sql/base_fourmies_19_03_2026.sql --apply --rejets=/tmp/opencode/rejets-037-apply.json`.
- [x] **5.5** Vérifier : notices 71 313, exemplaires 87 457, notices avec
  série 14 482, collections avec éditeur 7 567, résumés contenant `.rn` = 0,
  aucun rejet de parsing.
- [x] **5.6** Vérifier les triggers FTS et une recherche réelle.
- [x] **5.7** Relancer `ruff check .`, `manage.py check` et toute la suite de
  tests.
- [x] **5.8** Renseigner les sections « Fait » et « Vérification » de ce plan,
  puis commit : `chore(catalogue): reconstruire le catalogue apres correction`.

## Fait

### Relations

- `Notice.titre_parent` remplacé par `Notice.serie` (FK `Serie`).
- `Collection.parent` remplacé par `Collection.editeur` (FK `Editeur`).
- `SousCollection.parent` reste une FK vers `Collection`.
- Migration `0005_relations_pmb` : ajout/suppression des champs, puis
  recréation des triggers FTS SQLite perdus lors de la reconstruction de
  `catalogue_notice`.
- Import : `tparent_id` → `Serie.legacy_serie_id` et
  `collection_parent` → `Editeur.legacy_ed_id`.
- Fiche notice : libellé « Série », sans lien vers une notice.

### Parseur

- Instructions SQL accumulées jusqu'au `;` réel (multilignes, `;` dans les
  chaînes ou commentaires).
- Listes de colonnes explicites (`INSERT INTO t (a,b) VALUES ...`) prises en
  compte, y compris sans `CREATE TABLE`.
- `INSERT IGNORE` accepté ; échappements MySQL décodés (`\n`, `\r`, `\t`,
  `\0`, `\Z`, `\\`, `\'`, `\%`, `\_`) ; chaîne non terminée rejetée.
- Parseur partagé avec `import_pmb_users`.

### Reconstruction

- Sauvegarde préalable : `/tmp/opencode/db.sqlite3.avant-037.bak`.
- Catalogue vidé, migration appliquée, import `--apply` en 1 min 42 s.
- Extraction : 0 rejet de parsing.
- Chargement : 71 313 notices, 87 457 exemplaires, 135 214 responsabilités
  (36 doublons), 40 768 catégories de notice (3 rejets).
- `references_manquantes=15` (contre 13 239 avant), détail : 2 exemplaires,
  10 notices, 3 notices-catégories.
- 14 482 notices avec série (3 336 séries distinctes), 7 567 collections avec
  éditeur (1 989 éditeurs distincts), 0 résumé contenant `.rn`, 19 675 résumés
  avec un vrai saut de ligne.
- Triggers FTS présents ; recherche « Misérables » : 14 résultats.

### Documentation et version

- `RELATIONS_SQL.md` : relations confirmées avec preuves.
- `MAPPING_IMPORT.md` : correction et reconstruction datées.
- `VERSION`, `package.json` et `package-lock.json` à `0.2.1`.

### Correctifs de la revue finale

- I1 : la migration `0005` recrée les triggers FTS aussi en marche arrière ;
  descente `0005 → 0004 → 0005` vérifiée sur une copie, triggers présents.
- I2 : détection des INSERT sur leur préfixe ; `VALUES` et listes de colonnes
  peuvent être sur les lignes suivantes ; plusieurs instructions par ligne
  sont traitées.
- I3 : borne de 16 Mo sur les instructions incomplètes ; les lignes des tables
  non ciblées ne sont plus analysées (extraction complète revenue à 44 s).
- I4 : chaque rejet incrémente le compteur et porte le numéro de ligne source.
- I5 : la fixture utilise deux séries aux pk divergents ; le test de collision
  échoue si l'import retombe sur `Notice`.
- Tests ajoutés : `VALUES` multiligne, colonnes explicites multilignes, deux
  instructions par ligne, compteur de rejets, taille maximale, migration
  inverse.

## Vérification

- [x] `ruff check .`
- [x] `./env/bin/python manage.py check`
- [x] `./env/bin/python manage.py makemigrations --check --dry-run`
- [x] `./env/bin/python manage.py test` : 330 tests OK
- [x] `./env/bin/python manage.py check --deploy --fail-level WARNING`
- [x] `npm run build:css` (les templates ont été modifiés)
- [x] Extraction complète du dump : 0 rejet, 44 s
- [x] `PRAGMA integrity_check` / `foreign_key_check` : ok / vide
- [x] Migration inverse sur copie : triggers FTS présents après descente et
  remontée
