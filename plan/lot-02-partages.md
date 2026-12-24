# Lot 2 — Partages et autorisations

Phase 1 — Exemplaires · **Prérequis** — 1

Lire les [consignes du dépôt](../AGENTS.md), le [cahier des charges](cahier-des-charges.md) et les [critères communs](plan-technique.md#critères-communs-à-chaque-lot). Vérifier les prérequis dans le code avant de commencer.

Après 1, ajouter des partages par compte, groupe ou site, avec un seul destinataire par attribution. Le propriétaire gère les partages. Proposer le rôle applicable le plus élevé si plusieurs attributions coexistent. Recalculer les droits lors de chaque requête, y compris les exports.

**Contrôle côté serveur.** Déclarer les vues dans `paniers/acces_pages.py`. Combiner accès à la page, accès au type de fiche, rôle sur le panier et droit métier. Créer des vues POST distinctes pour les actions sensibles. Pour la permission intersites transversale, étendre le formulaire Groupes à cette permission Django explicite, sans exposer de droits étrangers. Réserver les écrans administratifs aux superadministrateurs actifs.

**Réception.** Tester les quatre rôles en accès direct, le cumul de partages, la révocation d’un groupe, le changement de site, les comptes inactifs et le personnel sans privilège. Vérifier que le partage ne donne jamais le droit de modifier une fiche.

## Fin du lot

Documenter les contrôles exécutés, leurs résultats et les limites dans le plan de suivi du dépôt. Signaler les dépendances restantes avant toute mise en service.

[Sommaire](README.md) · [Lot 3 — Recherche, scan et inventaire](lot-03-inventaire.md)
