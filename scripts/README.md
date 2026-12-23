# Scripts d'import vers MySIGB

Les imports PMB actuellement utilisés sont des **commandes Django**, pas des
scripts de ce dossier :

- `import_pmb_users` : comptes agents (table PMB `users`) ;
- `import_pmb_catalogue` : notices, exemplaires, référentiels et couvertures
  (`notices.thumbnail_url`).

Voir `COMMANDES.md` (section « Imports PMB ») pour l'ordre d'exécution, les
options et les vérifications.

Ce dossier reste réservé aux éventuels scripts autonomes futurs.

## Conventions obligatoires

- Toujours exécuter avec le venv du projet : `./env/bin/python scripts/<nom>.py`
  (pas de `python3` système, pas de nouveau venv).
- Ne jamais lire `sql/base_fourmies_*.sql` avec des outils qui remontent son contenu
  (lecture, recherche) : seuls les extracteurs locaux en flux, à sorties bornées
  non sensibles, sont autorisés (voir `docs/sql/ANALYSE_SQL.md`).
- Idempotence : réexécution sans doublons (clés stables source conservées,
  `arc_id`, codes-barres en chaînes).
- Lots bornés + checkpoints sans données personnelles + quarantaine locale des rejets.
- Mode simulation (`--dry-run`) par défaut ; aucun écart accepté sans explication.
- Ne jamais recopier mots de passe, hachages, sessions, jetons.
- Séquences et règles métier : voir `docs/sql/PLAN_REPRISE.md` et `MAPPING_IMPORT.md`.

## État

Les imports comptes et catalogue sont implémentés comme commandes Django :

- `accounts/management/commands/import_pmb_users.py`
- `catalogue/management/commands/import_pmb_catalogue.py`

Aucun script autonome n'est encore présent dans ce dossier.
