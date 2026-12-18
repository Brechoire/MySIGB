# 044 — Corrections de l'audit produit

## Demande

Effectuer les corrections issues de l'audit produit du 18/12/2026, une par
une, puis refaire un audit après les corrections.

## Objectif

- Rétablir les exemplaires rattachés par bulletin sur la fiche notice et les
  compteurs de résultats (D1).
- Corriger les constats d'accessibilité A1 à A3 (débordement de recherche
  longue, titre de fiche sans coupure, focus masqué).
- Indexer les compléments de titre 2 et 3 et aligner le texte d'accueil sur le
  périmètre réel de la recherche.
- Préserver le contexte de navigation entre notices et exemplaires.
- Enrichir la fiche notice avec les données importées sûres (mention de
  collection, notes, lien externe contrôlé).
- Appliquer les préférences de pagination ou corriger leur affichage, supprimer
  l'écriture de préférence sur GET (D6) et rendre le changement de mot de passe
  accessible depuis le header.
- Fiabiliser l'import : filtrage sûr des instructions sur une même ligne (D3),
  réexécution avec mise à jour des enregistrements existants (D4), reprise des
  relations séries/collections (D2).
- Stabiliser le tri des notices (D5) et alléger le tri des exemplaires par
  titre (P1).
- Ajouter les tests de non-régression correspondants et vérifier la suite
  complète, le lint et le CSS.

## Todolist

- [x] D1 : exemplaires via bulletin sur la fiche notice et compteur global.
- [x] Accessibilité A1–A3 : gabarits et CSS, tests mis à jour.
- [x] Recherche : compléments 2/3 dans FTS5 (migration + reconstruction),
      texte d'accueil aligné.
- [x] Navigation : conservation recherche/page/filtres via `next` sûr.
- [x] Fiche notice : mention de collection, notes, lien externe contrôlé.
- [x] Préférences : pagination appliquée, D6 corrigé, lien mot de passe.
- [x] Import : D2, D3, D4, rapport de rapprochement, tests synthétiques.
- [x] Performance et stabilité : D5, P1, tests d'ordre et de requêtes.
- [x] RGPD : tests garantissant qu'aucune trace d'emprunteur n'est exposée.
- [x] Vérifications : `check`, `makemigrations --check`, tests, Ruff, CSS.
- [x] Nouvel audit après corrections et rapport final.

## Fait

- D1 : les exemplaires liés par bulletin sont comptés (sans double comptage)
  dans la liste et affichés sur la fiche avec la colonne Bulletin.
- Accessibilité A1–A3 : colonne de résultats réductible et coupable, titres de
  fiche coupables, contour de focus rétabli sur `[tabindex="-1"]` (dont
  `#resultats` et `main`).
- Recherche : migration `catalogue.0006` étendant FTS5 aux compléments 2 et 3
  avec reconstruction ; texte d'accueil aligné sur le périmètre réel.
- Navigation : paramètre `next` interne validé (recherche, page, filtres, tri)
  et libellé de retour adapté ; refus des URL externes et protocole-relatives.
- Fiche notice : mention de collection, numéro de volume, notes générales,
  notes de contenu, lien http(s) contrôlé avec `noopener noreferrer` ; les
  autres liens restent du texte échappé.
- Préférences : pagination de recherche appliquée aux notices et exemplaires
  (bornée à 100), plus de création de préférences sur un GET, lien « Mot de
  passe » dans le header pour les comptes connectés.
- Import : filtrage sûr des instructions sur une même ligne (D3), mise à jour
  des enregistrements existants et des catégories (D4), compteur `mis_a_jour`,
  tests de reprise après échec et de rétablissement des relations
  séries/collections ; lots de mise à jour bornés pour respecter la limite de
  variables SQLite (`too many SQL variables`).
- Performance/stabilité : départage par `legacy_notice_id`, sélection légère
  des identifiants d'exemplaires avant chargement des relations (P1).
- RGPD : tests vérifiant que traces d'emprunteur et commentaires ne sont pas
  rendus dans les vues de consultation.

## Vérification

- [x] `manage.py check` : aucun problème.
- [x] `manage.py makemigrations --check --dry-run` : aucune migration nécessaire.
- [x] `manage.py test --verbosity 1` : 431 tests réussis.
- [x] `ruff check .` : aucune erreur.
- [x] `npm run build:css` : CSS stable ; `git diff --check` : sans erreur
      (avertissements CRLF préexistants).
- [x] Import catalogue complet rejoué sur la copie locale avec sauvegarde
      préalable : extraction 0 rejet, `mis_a_jour` renseigné, 3 rejets de
      liaisons notice-catégorie, 15 références manquantes (2 exemplaires,
      10 notices, 3 liaisons).
- [x] Relations locales rétablies : 14 482 notices avec série,
      7 567 / 7 567 collections liées à un éditeur, 66 379 notices avec
      éditeur 1, 24 221 avec collection, 564 / 564 sous-collections avec parent.
- [x] Recherche FTS vérifiée sur un mot présent uniquement dans un complément 2.
- [ ] Essais manuels lecteur d'écran et contrôles A4/A5 : non réalisés (hors
      session).
- [x] Détail du nouvel audit : `workflow/044-corrections-audit-produit/audit-final.md`.
