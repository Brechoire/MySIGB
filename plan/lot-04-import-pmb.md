# Lot 4 — Reprise PMB et attribution

Phase 1 — Exemplaires · **Prérequis** — 3

Lire les [consignes du dépôt](../AGENTS.md), le [cahier des charges](cahier-des-charges.md) et les [critères communs](plan-technique.md#critères-communs-à-chaque-lot). Vérifier les prérequis dans le code avant de commencer.

Après 3, réutiliser `catalogue/parsing.py` pour une commande `import_pmb_paniers` en simulation par défaut avec validation explicite, limite et journal de rejets sans données personnelles. Lire après les comptes et le catalogue. Confirmer sur des cas connus les liens EXPL vers `legacy_expl_id` et les marqueurs de pointage. Signaler les références introuvables sans valider comme complet un panier incomplet.

**Administration.** Isoler les paniers en attente. Proposer les rapprochements de propriétaires, retrouver les comptes autorisés par identifiant PMB et proposer Contributeur. Un superadministrateur corrige et valide. Enregistrer transactionnellement la provenance unique pour empêcher les doublons et les réapparitions.

**Réception.** Tester simulation sans écriture, propriétaire ambigu ou inactif, oubli d’une référence, reprise après échec et double import après changements locaux. Rapprocher les totaux de la simulation des compteurs source par type. Ne pas importer les autres types avant leur phase.

## Fin du lot

Documenter les contrôles exécutés, leurs résultats et les limites dans le plan de suivi du dépôt. Signaler les dépendances restantes avant toute mise en service.

[Sommaire](README.md) · [Lot 5 — Listes, fichiers et étiquettes](lot-05-editions.md)
