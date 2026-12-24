# Lot 13 — Documents numériques

Phase 2 — Notices · **Prérequis** — 12

Lire les [consignes du dépôt](../AGENTS.md), le [cahier des charges](cahier-des-charges.md) et les [critères communs](plan-technique.md#critères-communs-à-chaque-lot). Vérifier les prérequis dans le code avant de commencer.

Après 12, importer les références `explnum` par identifiant source et notice, en distinguant leurs URL des couvertures. Ouvrir les liens autorisés, exporter CSV et XLSX, signaler les anomalies, modifier les URL avec aperçu, historique, annulation et conservation des corrections locales. Remplacer un domaine sur le nom d’hôte exact uniquement.

**Déclenchement.** Partager un service de contrôle entre le bouton du panier, une commande Django de lancement externe et les vérifications récurrentes configurées dans MySIGB. Réserver la configuration des horaires, fréquences et périmètres aux superadministrateurs actifs.

**Exécution proposée.** Enregistrer les demandes et les prochaines échéances en base. Faire appeler régulièrement la commande `verifier_liens_paniers --echeances` par le planificateur du serveur pour traiter les demandes et les échéances en attente. Permettre aussi un lancement direct ciblé. Documenter cette étape de déploiement dans COMMANDES.md. Afficher la progression, la dernière exécution et les rapports selon les droits.

**Vérification de la programmation.** Simuler deux déclenchements simultanés, un changement d’heure, la désactivation d’une programmation et une interruption du serveur. Contrôler qu’une échéance ne produit qu’un rapport et qu’une configuration désactivée ne lance plus de contrôle automatique.

**Réception.** Vérifier plusieurs liens par notice, schéma non autorisé, URL vide, doublon d’import, domaine ressemblant et présence du domaine dans la partie chemin. Simuler les réponses HTTP, redirections, délais dépassés et refus d’accès. Contrôler chaque destination, exclure les adresses internes et limiter les délais et le débit. Comparer les rapports des deux modes sur les mêmes cas simulés.

## Fin du lot

Documenter les contrôles exécutés, leurs résultats et les limites dans le plan de suivi du dépôt. Signaler les dépendances restantes avant toute mise en service.

[Sommaire](README.md) · [Lot 14 — Sélection des numéros de périodiques](lot-14-bulletins.md)
