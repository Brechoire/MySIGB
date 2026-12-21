# Performance de la recherche et des fiches adhérents

## Demande
Optimiser les trois pages et vérifier leur comportement sur de grands volumes.

## Objectif
Réduire le travail SQL et préserver les résultats, les filtres et les droits des agents.

## Todolist
- [x] Limiter les données lues et les écritures.
- [x] Comparer les index et simuler quatre agents.
- [x] Contrôler le clavier et les budgets de requêtes.

## Fait
La version 0.11.2 sélectionne 12 colonnes pour les suggestions et 17 pour la liste, contre 51 auparavant. Les suggestions attendent 150 ms et Échap annule aussi une saisie en attente. Les filtres explicites sont validés en une requête sans cache. La recherche exacte de carte est disponible comme service pour les futurs prêts, avec filtrage par site et gestion des doublons. La recherche habituelle reste partielle.

La migration adhérents 0003 remplace l’index site et nom et ajoute les tris par date d’adhésion et d’expiration avec départage stable. Sur une autre installation, appliquer `manage.py migrate` avec le Python du projet avant de servir la version. Prévoir une fenêtre sans import pour la création des index SQLite.

La modification évite quatre jointures et limite les écritures aux champs modifiés et à la date. Un envoi identique ne déclenche aucune écriture. Les changements sur d’autres champs entre validation et sauvegarde sont préservés. Deux formulaires ouverts avant la première sauvegarde peuvent encore entrer en conflit, faute de contrôle de version de la fiche.

## Vérification

624 tests Django réussis, Ruff et contrôles Django réussis. Vérification Playwright avec suggestions fictives, saisie rapide, Échap, flèches et Entrée. Aucune violation détectée par axe sur la recherche ouverte.

### Vues locales

Médianes en millisecondes sur 3 987 fiches, avant et après, hors réseau, authentification et middleware. Dernière série de 41 mesures après échauffement avec un administrateur simulé. Ces séries séparées donnent des ordres de grandeur.

| Vue | Avant | Après |
|---|---:|---:|
| Liste avec résultats | 7,96 | 7,80 |
| Suggestions | 1,32 | 1,09 |
| Suggestions avec trois filtres | 2,87 | 2,19 |
| Fiche | 3,13 | 3,20 |
| Formulaire | 8,75 | 8,84 |

Pas de gain significatif établi sur la fiche et le formulaire. Les suggestions avec trois filtres passent de quatre à deux requêtes métier et une saisie trop courte de trois à zéro.

### Montée en charge sur SQLite

Base temporaire fictive répartie sur 12 sites, 21 mesures par scénario après échauffement. Chaque case indique la médiane puis le 95e centile en millisecondes. Requêtes ORM uniquement, première page de 20 avec comptage ou huit suggestions au maximum. Le terme courant correspond à environ une fiche sur sept.

| Fiches | Liste courante | Suggestions courantes | Suggestions sans résultat | Filtre site seul | Tri expiration seul |
|---:|---:|---:|---:|---:|---:|
| 10 000 | 3,24 / 3,43 | 0,59 / 0,63 | 4,82 / 6,52 | 0,95 / 0,99 | 0,92 / 0,95 |
| 25 000 | 6,27 / 6,68 | 0,61 / 0,73 | 13,98 / 15,18 | 1,00 / 1,08 | 0,93 / 0,97 |
| 50 000 | 11,31 / 12,40 | 0,58 / 0,75 | 30,69 / 37,86 | 0,99 / 1,15 | 0,92 / 0,96 |
| 100 000 | 22,39 / 25,17 | 0,62 / 0,89 | 64,27 / 67,55 | 1,19 / 1,47 | 1,03 / 1,43 |

Comparaison sur une même base fictive de 100 000 fiches avant puis après ajout des index candidats, projections identiques. Le filtre site passe de 14,94 à 1,08 ms, le tri expiration de 70,08 à 0,96 ms et le tri adhésion de 69,85 à 0,99 ms. Les gains sont propres à ces tris. Avec quatre lecteurs simultanés sur quatre sites, recherche textuelle et comptage, les médianes vont de 33,27 à 33,96 ms et les 95es centiles de 35,46 à 36,47 ms.

La recherche partielle sans correspondance reste linéaire. Un essai FTS5 avec trigrammes sur une copie fictive a ramené un comptage sans résultat de 21,94 à 0,11 ms. Ce prototype ne couvre ni les termes de deux caractères ni toutes les règles de recherche, notamment l’ancien numéro exact. Son intégration demanderait une synchronisation à chaque import et modification. Il reste hors du chemin de production.
