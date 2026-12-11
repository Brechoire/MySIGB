# 032 — Optimisation SQL et affichage de la recherche catalogue

## Demande

Analyser la page `/catalogue/` (requêtes SQL, temps d'affichage) et l'optimiser
au maximum. La liste des notices ne doit pas être affichée tant qu'aucune
recherche n'est lancée.

## Objectif

- Supprimer les requêtes inutiles de la page initiale (jointure + `GROUP BY`
  sur 71 313 notices, tri sans index).
- Accélérer la recherche et corriger la sensibilité aux accents/majuscules.
- Conserver la pagination, les auteurs, le nombre d'exemplaires et les états
  vides existants.
- Ne pas modifier la page Exemplaires (plan 031 en cours).

## Todolist

- [x] Mesurer les temps et les requêtes SQL avant modification.
- [x] Ajouter l'index FTS5 `catalogue_notice_fts` et ses triggers.
- [x] Ajouter `catalogue/services.py` (expression FTS, recherche, paginator).
- [x] Modifier la vue `index` : aucune liste sans `q`, comptage FTS, annotation
      des exemplaires limitée à la page.
- [x] Modifier le gabarit : état initial sans tableau, aide accents.
- [x] Adapter et compléter les tests.
- [x] Relever les mesures après modification.
- [x] Vérifier `check`, migrations, Ruff et la suite complète.

## Fait

### Analyse avant modification

| Scénario | Requêtes | Temps médian | Cause |
|---|---:|---:|---|
| `/catalogue/` sans recherche | 7 | 311 ms | jointure + `GROUP BY` sur 71 313 notices, tri `titre` sans index, `COUNT` imbriqué |
| `?q=Misérables` | 7 | 154 ms | `LIKE '%…%'` sur 3 colonnes + count groupé |
| `?q=978` | 7 | 403 ms | 52 337 résultats, tri complet + count groupé |
| `/catalogue/exemplaires/` | 9 | 17 ms | hors périmètre |

`icontains` sur SQLite ne gère pas la casse des caractères accentués :
`MISÉRABLES` ne trouvait pas « Misérables ».

### Index FTS5

- `catalogue/migrations/0003_index_fts_notices.py` : table virtuelle externe
  `catalogue_notice_fts` (`titre`, `titre_complement`, `code`), tokenizer
  `unicode61 remove_diacritics 2`, `content='catalogue_notice'`.
- Triggers `AFTER INSERT`, `AFTER DELETE`, `AFTER UPDATE OF titre,
  titre_complement, code` pour synchroniser l'index avec l'ORM et l'import.
- Reconstruction initiale des 71 313 notices (~0,2 s).
- Migration réversible et sans effet sur les backends non SQLite.

### Recherche

- `catalogue/services.py` :
  - découpage de la saisie en mots Unicode (10 maximum) ;
  - expression `"mot"* AND "mot2"*` : préfixe de mot, accents et majuscules
    ignorés, opérateurs FTS neutralisés ;
  - requête `Notice` jointe à l'index FTS ;
  - `PaginatorFts` : total directement dans l'index, sans scan des notices ;
  - repli `icontains` sur un backend non SQLite.
- `catalogue/views.py` : `q` vide ⇒ `page=None`, aucune requête notice ;
  `q` renseigné ⇒ recherche FTS + annotation des exemplaires par sous-requête
  limitée aux 20 lignes de la page, `only()` et préchargement des auteurs.

### Interface

- Sans `q` : carte « Commencez par une recherche », aucun tableau, lien vers
  les exemplaires.
- Avec `q` : résultats, compteur, pagination et état vide conservés (bouton
  « Effacer la recherche »).
- Aide complétée : « La recherche ignore les accents et les majuscules. »
- Aucun changement de `exemplaires.html`.

### Tests

- `catalogue/tests.py` : tests adaptés à la liste conditionnelle ; ajout de
  l'absence de requête notice sans `q`, du nombre de requêtes borné, des
  accents/casse, du multi-mots, des caractères spéciaux, de la synchronisation
  FTS après création/modification/suppression et après `bulk_create`, et de
  l'expression FTS.
- `home/tests_accessibilite.py` : le test du tableau catalogue lance une
  recherche pour obtenir le tableau.

## Vérification

- `./env/Scripts/python.exe manage.py check` : 0 problème.
- `./env/Scripts/python.exe manage.py makemigrations --check --dry-run` :
  « No changes detected ».
- `./env/Scripts/python.exe manage.py migrate` : `0003_index_fts_notices` OK.
- `./env/Scripts/python.exe manage.py test catalogue` : 70 tests OK.
- `./env/Scripts/python.exe manage.py test` : 266 tests OK.
- `ruff check .` : « All checks passed! ».
- Taille de `db.sqlite3` : 96,8 Mo → 101,4 Mo (+4,6 Mo pour l'index).
- Index FTS : 71 313 lignes, 3 triggers présents.
- Contrôle visuel Edge headless (1366 × 1000) : état initial, résultats
  « Misérables » et état vide actionnable conformes.
- Aucune nouvelle classe Tailwind nécessaire : pas de reconstruction CSS
  (le CSS 031 en cours n'a pas été touché).
- Version du projet portée à 0.2.0 (`VERSION`, `package.json`,
  `package-lock.json`).

### Mesures après modification (médiane sur 5 passages)

| Scénario | Requêtes | Temps médian |
|---|---:|---:|
| `/catalogue/` sans recherche | 3 (session, compte, identité) | **3,1 ms** |
| `?q=Misérables` | 7 | **5,8 ms** |
| `?q=MISÉRABLES` | 7 | **5,6 ms** |
| `?q=miserables` | 7 | **5,7 ms** |
| `?q=978` (52 k résultats) | 7 | **40,9 ms** |
| `/catalogue/exemplaires/` | 9 | **8,4 ms** |

- Sans `q`, aucune requête ne référence `catalogue_notice`.
- La recherche `MISÉRABLES` / `miserables` trouve désormais « Les Misérables ».

## Limites

- Recherche par **début de mot** : `rables` ne trouve plus « Misérables ».
- Index spécifique SQLite (FTS5) ; repli `icontains` sur un autre backend.
- Tri alphabétique des 52 k résultats de `978` : ~41 ms incompressibles sans
  changer l'ordre d'affichage.
- Les modifications 030/031 en cours n'ont pas été incluses dans ce plan.
