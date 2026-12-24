# Lot 15 — Sélections de lecteurs et confidentialité

Phase 4 — Adhérents · **Prérequis** — 1 à 5, 6 et 7

Lire les [consignes du dépôt](../AGENTS.md), le [cahier des charges](cahier-des-charges.md) et les [critères communs](plan-technique.md#critères-communs-à-chaque-lot). Vérifier les prérequis dans le code avant de commencer.

Réutiliser les lots 1 à 5 avec les droits Adhérents et les règles de confidentialité de la fiche. Rapprocher `empr_caddie` et ses lignes via `legacy_empr_id`. Prévoir recherche, sélection, partage, pointage et contrôle des accès après révocation.

**Écritures par lot.** Réutiliser les contrôles de `ModifierAdherentForm` sur les seuls champs retenus, avec les droits de consultation et de modification des adhérents et une permission spécifique de traitement collectif. Adapter le lot 7 à ces champs. Conserver les données de restauration sous accès restreint. Ne jamais copier le texte des messages dans les journaux techniques.

**Exports et impressions.** Déclarer trois permissions de groupe distinctes pour Standard, Étendu et Coordonnées. Appliquer la liste de colonnes du niveau demandé côté serveur avant toute lecture de données, y compris pour les aperçus et les téléchargements directs. Vérifier de nouveau les droits à la remise d’un fichier différé. Journaliser les métadonnées prévues au cadrage, jamais les valeurs exportées.

**Réception.** Tester deux paniers de sources différentes ayant le même numéro, le retrait du droit Adhérents et les accès directs. Aucune coordonnée dans les listes, suggestions ou journaux. Aucun secret OPAC ni détail de prêt dans les paniers. Tester les autorisations d’export avec des données exclusivement fictives. Vérifier la prolongation d’adhésion, la levée de blocage et le refus des champs protégés par POST. Après une correction individuelle de statut, annuler les autres changements sans modifier ce statut.

**Contrôles des sorties.** Comparer les colonnes de chaque niveau sur les impressions, PDF, CSV et XLSX. Tester un lecteur sans permission d’export, une demande de courriel au niveau Standard, un lien direct après révocation et une colonne interdite même au niveau Coordonnées. Vérifier que les fichiers ne sont pas publiquement accessibles.

## Fin du lot

Documenter les contrôles exécutés, leurs résultats et les limites dans le plan de suivi du dépôt. Signaler les dépendances restantes avant toute mise en service.

[Sommaire](README.md)
