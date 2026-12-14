# Mesures SQL du catalogue

Audit du 14 décembre 2026, révision applicative `12cad7f`. Python 3.14.7, Django 6.1.3, SQLite 3.50.4 sous Windows. Un seul processus, cache chaud, aucun trafic concurrent. La version déclarée dans `requirements.txt` est Django 6.1.4.

## Reproduire les mesures

1. Créer un instantané en ouvrant la base source avec `mode=ro` et `sqlite3.Connection.backup()`. Dupliquer l’instantané, conserver le premier au schéma `0003` et appliquer `migrate` sur le second. Rediriger `settings.DATABASES['default']['NAME']` avant l’initialisation Django. Les deux copies contenaient **71 313 notices, 87 457 exemplaires et 5 478 bulletins**, sans écart de clés étrangères. Après `0004`, la copie migrée disposait des cinq index `ex_*`.
2. Sur la copie migrée, utiliser `Client.get()` avec un compte ordinaire de test et capturer les requêtes du rendu complet via `connection.execute_wrapper()`. Compter dans « SQL catalogue » les instructions qui référencent `catalogue_*` et dans « SQL total » tous les accès à la base. Pour chaque cas, écarter un passage de chauffe et prendre la médiane des dix suivants. Le temps client Django inclut l’ORM, la récupération des résultats, les middlewares et le rendu. Le temps `execute()` couvre les seuls appels SQL du catalogue, récupération des lignes exclue.
3. Rejouer `EXPLAIN QUERY PLAN` avec les paramètres capturés. Pour la comparaison des schémas, rejouer la requête de liste des exemplaires avec les mêmes jointures et paramètres et chronométrer `execute().fetchall()`. Remplacer `serie_id` par `titre_parent_id` dans la seule projection des notices jointes sur `0003`. Ces champs n’interviennent dans aucun filtre ni tri mesuré.
4. Utiliser `a` (18 132 résultats), `Misérables` (14) et `zzzqxx` (0) pour les notices. Pour les fiches, prendre la première notice par clé primaire, la notice qui a le plus de bulletins et celle qui a le plus d’exemplaires directs. Pour les exemplaires, sélectionner le site qui compte le plus d’exemplaires et le fragment `000`. Prendre les pages 850 et 4 200 pour les parcours profonds. Pour le contrôle N+1, remplacer la constante de taille de page par 1 dans le processus de mesure.

## Réponses Django

| Parcours | SQL catalogue | SQL total | Client Django (ms) | SQL execute (ms) | Octets HTML |
| --- | ---: | ---: | ---: | ---: | ---: |
| Notices, ouverture | 0 | 4 | 4,23 | 0,00 | 35 264 |
| Tableau, recherche fréquente | 4 | 8 | 41,89 | 32,69 | 51 308 |
| Tableau, recherche rare | 4 | 8 | 7,44 | 0,78 | 46 231 |
| Tableau, recherche vide | 1 | 5 | 4,42 | 0,17 | 36 304 |
| Tableau, page 850 | 4 | 8 | 58,63 | 49,68 | 51 767 |
| Cartes, recherche fréquente | 4 | 8 | 45,56 | 35,36 | 102 237 |
| Compacte, recherche fréquente | 4 | 8 | 44,01 | 35,51 | 66 673 |
| Fiche, 1 exemplaire, 0 bulletin | 11 | 14 | 13,51 | 2,80 | 36 790 |
| Fiche, 0 exemplaire direct, 418 bulletins | 5 | 8 | 22,19 | 1,48 | 113 873 |
| Fiche, 15 exemplaires, 0 bulletin | 10 | 13 | 12,06 | 2,23 | 64 944 |
| Exemplaires, tri par code | 6 | 9 | 12,27 | 1,38 | 107 494 |
| Exemplaires, tri par cote | 6 | 9 | 12,41 | 1,36 | 106 856 |
| Exemplaires, tri par titre | 6 | 9 | 225,34 | 212,92 | 108 073 |
| Exemplaires, tri par statut | 7 | 10 | 28,22 | 17,69 | 107 681 |
| Exemplaires, tri par site | 7 | 10 | 29,80 | 18,62 | 106 278 |
| Exemplaires, tri par type | 7 | 10 | 31,36 | 19,18 | 105 833 |
| Exemplaires, filtre site | 6 | 9 | 13,93 | 2,10 | 106 530 |
| Exemplaires, filtre site et fragment | 6 | 9 | 36,55 | 16,58 | 106 296 |
| Exemplaires, fragment seul | 6 | 9 | 30,56 | 17,88 | 107 890 |
| Exemplaires, fragment sans correspondance | 5 | 8 | 23,10 | 15,61 | 47 377 |
| Exemplaires, tri par code, page 4 200 | 6 | 9 | 468,84 | 457,43 | 106 618 |
| Exemplaires, tri par site, page 4 200 | 7 | 10 | 83,66 | 72,03 | 104 568 |

Avec une et vingt lignes, les trois modes des notices font **4** requêtes catalogue. Les exemplaires en font **6** par code et **7** par statut ou site. La mesure exclut un N+1 sur ces listes. Sur le tri par code, SQLite a cependant changé de plan avec `LIMIT 1`. Le scan et tri complet donnent 196 ms côté client, tandis que `LIMIT 20` parcourt l’index de code et n’effectue qu’un tri partiel. La taille utilisée par l’application est 20.

## Comparaison des schémas

| SQL de liste | Schéma 0003 | Schéma courant | Plan dominant |
| --- | ---: | ---: | --- |
| Cote, première page | 190,95 ms | 0,36 ms | Scan et tri temporaire, puis parcours de `ex_cote_idx` |
| Filtre site, par code, première page | 92,42 ms | 0,45 ms | Tri complet, puis `ex_site_cb_idx` et tri partiel |
| Filtre site, par code, offset 20 000 | 456,76 ms | 86,98 ms | `ex_site_cb_idx` réduit le tri, mais les lignes antérieures restent parcourues |
| Fragment, par code, sélection de 20 lignes | 0,58 ms | 0,56 ms | Parcours de l’index du code avec filtre résiduel, comptage exclu |
| Par code, offset 87 440 | 451,39 ms | 448,68 ms | Parcours de l’index unique du code et tri partiel avec jointures |
| Par titre, première page | 194,83 ms | 186,69 ms | Scan, jointures et tri temporaire |

### Extraits des plans du schéma courant

- **Notices**. Le comptage touche l’index virtuel FTS5 seul. La liste lit les candidats dans FTS5, retrouve les notices par clé primaire, compte les exemplaires via l’index couvrant sur `notice_id` puis trie sur un B-tree temporaire. En mode cartes, une autre sous-requête corrélée joint le type et utilise des tris temporaires pour le regroupement et le classement. Les responsabilités et auteurs sont chargés en lots.
- **Exemplaires par titre**. Le plan joint la notice directe, le bulletin et sa notice, le site, la section, le statut et le type avant `USE TEMP B-TREE FOR ORDER BY`. Le tri par site utilise deux requêtes. La première ne joint que le site pour trier les identifiants. La seconde enrichit les lignes sélectionnées.
- **Exemplaires par fragment**. Le `COUNT(*)` sans résultat fait `SCAN catalogue_exemplaire`. Un B-tree ordinaire ne résout pas la recherche interne `%fragment%`. Le filtre site conserve l’intérêt de son index.
- **Fiche de périodique**. Le chargement de 418 bulletins porte le HTML à environ 114 ko avec cinq requêtes catalogue. Les 410 exemplaires rattachés exclusivement par un bulletin n’entrent pas dans la collection d’exemplaires directs affichée.

Les valeurs servent à comparer les parcours sur le même poste. [Documentation Django sur le profilage SQL](https://docs.djangoproject.com/en/6.1/topics/db/optimization/)
