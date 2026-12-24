# Paniers de MySIGB avec OpenCode

Ouvrir OpenCode à la racine de MySIGB, dans une branche qui contient ce dossier. Chaque fiche correspond à un lot de développement. Les numéros de lot sont indépendants des numéros de suivi dans `workflow/`.

## Première demande à copier dans OpenCode

~~~text
Lis AGENTS.md, plan/README.md, plan/cahier-des-charges.md et plan/plan-technique.md.
Réalise uniquement le lot décrit dans plan/lot-01-panier-prive.md.
Vérifie les prérequis et les conventions du dépôt, puis crée la branche et le suivi correspondant à cette demande.
Implémente le lot, ajoute les tests et exécute les contrôles applicables avec le venv du projet.
Documente les résultats réels, les limites et les fichiers modifiés. Arrête-toi à la fin de ce lot.
~~~

Pour le lot suivant, remplacer le chemin de la fiche dans la demande. Partir d’une branche qui contient les prérequis réalisés. Prévoir la livraison conjointe des lots 6 et 7 pour les écritures et des lots 10 et 11 pour les navettes.

## Documents de référence

- [Cahier des charges](cahier-des-charges.md) — décisions fonctionnelles et exemples.
- [Plan technique complet](plan-technique.md) — architecture proposée, dépendances et critères de vérification.
- [Consignes MySIGB](../AGENTS.md) et [commandes du projet](../COMMANDES.md).

## Fiches par lot

| Lot | Prérequis |
| --- | --- |
| [Lot 1 — Panier privé utilisable](lot-01-panier-prive.md) | Aucun |
| [Lot 2 — Partages et autorisations](lot-02-partages.md) | 1 |
| [Lot 3 — Recherche, scan et inventaire](lot-03-inventaire.md) | 2 |
| [Lot 4 — Reprise PMB et attribution](lot-04-import-pmb.md) | 3 |
| [Lot 5 — Listes, fichiers et étiquettes](lot-05-editions.md) | 3 |
| [Lot 6 — Historique et protection des réimports](lot-06-historique.md) | 3 |
| [Lot 7 — Prévisualisation, validation et annulation](lot-07-modifications-en-masse.md) | 6 |
| [Lot 8 — Désherbage et suppression](lot-08-desherbage.md) | 6 et 7 |
| [Lot 9 — Réindexation ciblée](lot-09-reindexation.md) | 7 |
| [Lot 10 — Préparation et expédition](lot-10-expedition.md) | 6 à 8 |
| [Lot 11 — Réception et écarts](lot-11-reception.md) | 10 |
| [Lot 12 — Sélections bibliographiques](lot-12-notices.md) | Phase 1 |
| [Lot 13 — Documents numériques](lot-13-documents-numeriques.md) | 12 |
| [Lot 14 — Sélection des numéros de périodiques](lot-14-bulletins.md) | 1 à 5 et navigation des notices |
| [Lot 15 — Sélections de lecteurs et confidentialité](lot-15-adherents.md) | 1 à 5, 6 et 7 |

## Mise à jour

Ces fichiers sont une copie locale du cadrage et du plan technique. Ils ne sont pas synchronisés automatiquement avec les Pages. Si une décision change, mettre à jour le document de référence et les fiches concernées.
