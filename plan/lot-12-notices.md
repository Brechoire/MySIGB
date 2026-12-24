# Lot 12 — Sélections bibliographiques

Phase 2 — Notices · **Prérequis** — Phase 1

Lire les [consignes du dépôt](../AGENTS.md), le [cahier des charges](cahier-des-charges.md) et les [critères communs](plan-technique.md#critères-communs-à-chaque-lot). Vérifier les prérequis dans le code avant de commencer.

Après la phase 1, créer les lignes de notices, intégrer recherche et fiches, reprendre NOTI par `legacy_notice_id` et réutiliser partages, pointage et éditions.

**Corrections collectives.** Réutiliser les validations de `ModifierNoticeForm` pour les seuls champs retenus dans le cadrage. Exiger les droits de consultation et de modification des notices. Adapter les lots 6 et 7 à la prévisualisation, aux transformations de texte et à l’annulation par champ. Préserver la protection actuelle de la notice entière au réimport PMB.

**Réception.** Une notice ayant trois exemplaires ne figure qu’une fois. Tester les résultats paginés, le refus d’écriture en consultation seule, la protection des notices et la recherche après mise à jour. Vérifier les préfixes de titre, l’effacement d’une note facultative, les valeurs interdites pour les référentiels, le refus d’un ISBN transmis par POST et l’annulation après une correction individuelle.

## Fin du lot

Documenter les contrôles exécutés, leurs résultats et les limites dans le plan de suivi du dépôt. Signaler les dépendances restantes avant toute mise en service.

[Sommaire](README.md) · [Lot 13 — Documents numériques](lot-13-documents-numeriques.md)
