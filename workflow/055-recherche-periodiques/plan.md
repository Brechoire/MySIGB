# 055 — Recherche de périodiques

## Demande

Ajouter une recherche de périodiques avec autocomplétion, utilisable sur
mobile et au clavier, en limitant les requêtes SQL.

## Objectif

Trouver une notice mère par titre ou ISSN, consulter le nombre de numéros
et le dernier numéro daté, puis revenir de la fiche aux critères et à la page
choisis. Les abonnements et le bulletinage restent hors de cette recherche.

## Todolist

- [x] Intégrer la page et les suggestions au droit Notices.
- [x] Filtrer les titres et les ISSN, y compris les codes PMB incomplets.
- [x] Paginer, résumer les bulletins et indexer les deux parcours SQL.
- [x] Vérifier le formulaire, le clavier et la présentation adaptative.

## Fait

- La rubrique Recherche du Catalogue ouvre `/catalogue/periodiques/`.
  Les notices de niveau bibliographique `s` restent visibles sans bulletin.
- Le titre utilise les préfixes des mots dans les champs de titre FTS5.
  Le filtre ISSN ignore les espaces, points et tirets. Les critères se cumulent.
- Les suggestions réutilisent la liste accessible du catalogue, avec un maximum
  de huit valeurs distinctes par champ. La recherche fonctionne sans JavaScript.
- La migration 0009 ajoute un index partiel des périodiques et un index des
  bulletins par notice, date et identifiant PMB. En cas de date identique,
  le plus grand identifiant départage les numéros.
- La version passe à 0.4.0.

## Vérification

- [x] 549 tests Django réussis, contrôles Django et Ruff sans erreur, CSS reconstruit.
- [x] Retour à la ligne des commandes de l’en-tête et du sélecteur de taille
  de page, y compris à 320 px avec texte à 200 % et espacement augmenté.
- [x] Migration locale et contrôle des plans SQLite avec EXPLAIN QUERY PLAN.
  Le parcours sans filtre et le filtre ISSN utilisent l’index partiel.
  Les recherches par titre passent par FTS5. La recherche du bulletin
  le plus récent utilise l’index par notice et date.
- [x] Deux requêtes métier pour une page non vide, une pour les suggestions.
  La taille de la page ne change pas le nombre de requêtes.
- [x] Rendus Django dans Chrome de 320 à 1 440 px sans débordement horizontal.
  Vérification de l’espacement du texte à 320 px et du formulaire sans JavaScript.
- [x] Flèches, Entrée, Échap et Tabulation dans les suggestions. Axe n’a
  relevé aucune violation sur les vues testées, y compris la liste ouverte.
- [ ] Lecture avec un lecteur d’écran et essai sur appareil tactile réel
  non réalisés. Ces contrôles partiels ne certifient pas la conformité RGAA.
