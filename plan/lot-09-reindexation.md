# Lot 9 — Réindexation ciblée

Phase 1 — Exemplaires · **Prérequis** — 7

Lire les [consignes du dépôt](../AGENTS.md), le [cahier des charges](cahier-des-charges.md) et les [critères communs](plan-technique.md#critères-communs-à-chaque-lot). Vérifier les prérequis dans le code avant de commencer.

Après 7, identifier les notices liées aux exemplaires, y compris via les bulletins. Dédupliquer les notices et utiliser les mécanismes de recherche existants. L’index FTS5 actuel porte sur les notices. Vérifier les déclencheurs SQLite après chaque migration qui reconstruit leur table.

**Réception.** Comparer les résultats de recherche avant et après correction d’un index de test. Vérifier une notice commune à plusieurs exemplaires, une relation absente, le refus sans droit et la stabilité des résultats hors sélection.

## Fin du lot

Documenter les contrôles exécutés, leurs résultats et les limites dans le plan de suivi du dépôt. Signaler les dépendances restantes avant toute mise en service.

[Sommaire](README.md) · [Lot 10 — Préparation et expédition](lot-10-expedition.md)
