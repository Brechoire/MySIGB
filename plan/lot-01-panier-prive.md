# Lot 1 — Panier privé utilisable

Phase 1 — Exemplaires · **Prérequis** — Aucun

Lire les [consignes du dépôt](../AGENTS.md), le [cahier des charges](cahier-des-charges.md) et les [critères communs](plan-technique.md#critères-communs-à-chaque-lot). Vérifier les prérequis dans le code avant de commencer.

Créer l’application Django `paniers`, les migrations et les vues nommées de liste, création, détail et modification. Activer « Voir le panier » dans `app/navigation.py`. Depuis le catalogue, ajouter un exemplaire et retrouver sa fiche depuis le panier. Ne proposer que les types déjà livrés.

**Modèles proposés.** `Panier` porte le type, le propriétaire, le nom, le commentaire et les dates. Une table de lignes par type relie le panier à une vraie clé étrangère, avec unicité du couple, pointage, agent et horodatage. Vérifier la concordance du type à chaque écriture. Conserver les identifiants PMB séparément des clés locales.

**Réception.** Un agent retrouve son panier après reconnexion. Deux ajouts du même exemplaire produisent une ligne. Un autre agent ne peut ni ouvrir le panier privé par son URL ni en deviner le contenu via les compteurs. Supprimer le panier laisse la fiche intacte.

## Fin du lot

Documenter les contrôles exécutés, leurs résultats et les limites dans le plan de suivi du dépôt. Signaler les dépendances restantes avant toute mise en service.

[Sommaire](README.md) · [Lot 2 — Partages et autorisations](lot-02-partages.md)
