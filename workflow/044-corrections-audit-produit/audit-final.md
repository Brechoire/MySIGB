# Nouvel audit après corrections (044)

Date : 18/12/2026. Périmètre : état du dépôt après les corrections issues de
l'audit produit du même jour, tests et vérifications exécutés, copie locale
`db.sqlite3` rejouée avec l'import catalogue corrigé.

## Corrections vérifiées

| Sujet | État | Preuves principales |
|---|---|---|
| D1 — exemplaires par bulletin | Corrigé | `catalogue/views.py:133-158` (comptage direct + bulletin sans double comptage), `catalogue/views.py:214-249` (liste des exemplaires), `notice_detail.html` (colonne Bulletin) ; tests `catalogue.tests` |
| Accessibilité A1–A3 | Corrigé côté code | `catalogue/templates/catalogue/index.html:43-50` (`min-w-0`, coupure), `notice_detail.html:9` (`break-words`), `assets/css/input.css:91-94` (focus visible `[tabindex="-1"]`), tests `tests_affichage` et `tests.py` |
| Recherche / compléments | Corrigé | migration `catalogue.0006_fts_complements_titre` (FTS5 sur compléments 2 et 3, reconstruction), `catalogue/services.py:1-7`, texte d'accueil `home/templates/home/index.html:57`, tests FTS |
| Navigation contextuelle | Corrigé | `catalogue/views.py:84-98` (`next` interne validé), liens dans les trois modes de résultats et `exemplaires.html`, libellé de retour adapté, tests de conservation et de refus d'URL externe |
| Fiche notice | Enrichie | `catalogue/templates/catalogue/notice_detail.html` : mention de collection, numéro de volume, notes générales/contenu, lien http(s) avec `noopener noreferrer` ; `catalogue/templatetags/catalogue_ui.py` (`est_lien_externe`), test d'échappement |
| Préférences / D6 / mot de passe | Corrigé | `catalogue/views.py:38-58` (pas d'écriture sur GET, préférence de pagination appliquée et bornée à 100), `templates/partials/header.html:28` (lien « Mot de passe »), tests `accounts` et `catalogue.tests_affichage` |
| Import D2–D4 | Corrigé et rejoué | `catalogue/parsing.py:117-168` (filtrage sûr par instruction), `import_pmb_catalogue.py:285-370` (mise à jour des existants, lots bornés sous la limite SQLite), `mis_a_jour` dans le rapport ; tests parser/import |
| D5 / P1 | Corrigé | `catalogue/views.py:126` (`order_by("titre", "legacy_notice_id")`), sélection légère des identifiants d'exemplaires avant chargement (`catalogue/views.py:285-318`) ; tests d'ordre et de requêtes |
| RGPD — traces héritées | Vérifié | Tests garantissant l'absence de `last_empr_legacy`, commentaires de notice et d'exemplaire dans les vues de consultation |

## Vérifications exécutées

- `manage.py check` : aucun problème.
- `manage.py makemigrations --check --dry-run` : aucune migration nécessaire
  (la migration `0006` est déjà créée et appliquée).
- `manage.py test --verbosity 1` : **431 tests réussis**.
- `ruff check .` : aucune erreur.
- `npm run build:css` : CSS reconstruit, stable par rapport à la version déjà
  générée ; `git diff --check` : pas d'erreur (avertissements de fins de ligne
  CRLF préexistants).
- `import_pmb_catalogue --source=sql/base_fourmies_19_03_2026.sql --apply` :
  extraction 0 rejet ; mises à jour des existants avec `mis_a_jour` ; rapport
  final `references_manquantes=15` (`exemplaires`: 2, `notices`: 10,
  `notices_categories`: 3), `notices_categories`: 3 rejets.
  - journal de rejets écrit dans le dossier temporaire local, sans valeurs de
    données.

## Données locales après reprise (lecture seule)

- 71 313 notices, 87 457 exemplaires, 7 567 collections, 3 341 séries.
- **14 482 notices** liées à une série, **66 379 notices** avec éditeur 1,
  **24 221 notices** avec collection, **7 567 / 7 567 collections** liées à un
  éditeur, **564 / 564 sous-collections** avec parent, 12 auteurs avec renvoi.
- 4 330 exemplaires sans notice (dont 4 328 rattachés par bulletin et 2
  orphelins) ; 162 notices sans exemplaire direct mais avec exemplaire par
  bulletin ; 0 exemplaire rattaché aux deux chemins.
- Index FTS : 71 313 lignes ; un mot présent uniquement dans un complément 2
  est retrouvé par `rechercher_notices` (exemple testé : « pédigrée »).

## Constats résiduels et limites

- **Accessibilité** : A1 à A3 corrigés dans le code et couverts par tests ;
  les vérifications A4/A5 (cibles tactiles, contrastes des états) et les essais
  manuels lecteur d'écran (NVDA/VoiceOver) restent à réaliser avant de mettre à
  jour la déclaration d'accessibilité.
- **Sémantique métier** : `pret_flag`, `allow_resa`, `date_retour` et
  `dernier_pret` ne sont pas encore affichés comme règles métier ; ils
  nécessitent une validation (les valeurs observées de `pret_flag` ne
  correspondent pas à un simple « empruntable »).
- **Performance** : P2 (pagination profonde), P3 (préfixes fréquents FTS) et
  P4 (recherche par sous-chaîne des exemplaires) restent à mesurer/optimiser ;
  P1 et D5 sont traités. L'import complet avec mise à jour de tous les
  existants reste long (plusieurs minutes) ; une optimisation par comparaison
  avant écriture pourra être étudiée si nécessaire.
- **Fonctionnalités non lancées** : recherche élargie auteurs/catégories/
  éditeurs (O9), tableau de bord qualité (O10), apps `adherents` et
  `circulation` (O13) restent des sujets de cadrage produit ; ils ne faisaient
  pas partie des corrections directes.
- **Données** : anomalies de qualité déjà signalées (années hétérogènes, dates
  de retour aberrantes, notices sans exemplaire, codes bruts) non corrigées
  automatiquement.
- **Environnement** : vérifications limitées à la copie locale SQLite ; aucun
  test sur une base de production ni sur un parcours lecteur d'écran réel.
