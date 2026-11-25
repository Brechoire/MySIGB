# 016 — Référence des commandes (COMMANDES.md)

## Demande

Disposer d'un fichier unique donnant les commandes du projet dans l'ordre :
installation, lancement, développement, imports PMB, tests et dépannage.
Mettre à jour les README concernés puis committer.

## Objectif

- `COMMANDES.md` à la racine : mode opératoire ordonné et options utiles.
- README : séquence d'installation complète, avec `createsuperuser`, et lien
  vers la référence.
- `AGENTS.md` : lien vers la référence.
- `scripts/README.md` : ne plus prétendre qu'aucun import n'existe ; pointer
  vers les commandes Django et `COMMANDES.md`.

## Todolist

- [x] Rédiger `COMMANDES.md` (installation, quotidien, front, modèles, imports, reset, dépannage)
- [x] Mettre à jour `README.md` (séquence complète + lien)
- [x] Mettre à jour `AGENTS.md` (lien vers la référence)
- [x] Mettre à jour `scripts/README.md` (commandes Django, plus d'état obsolète)
- [x] Vérifier : `check`, `test`, `git diff --check`
- [x] Commit dédié
- [ ] Prochaine demande : créer `workflow/017-...`

## Fait

- `COMMANDES.md` créé avec 9 sections : installation ordonnée, lancement
  quotidien, développement CSS, vérifications avant commit, modifications de
  modèles, imports PMB (dry-run puis `--apply`, ordre comptes → catalogue),
  reset destructif, dépannage, fichiers utiles.
- `README.md` : installation en `./env/bin/...` avec `createsuperuser`, lien
  vers `COMMANDES.md`, entrée dans la structure.
- `AGENTS.md` : la référence ordonnée est pointée en tête de la section
  « Commandes ».
- `scripts/README.md` : distinction claire entre scripts autonomes et
  commandes Django `import_pmb_users` / `import_pmb_catalogue` ; état obsolète
  supprimé.
- Notes importantes documentées : `createsuperuser` impose un changement de
  mot de passe à la première connexion, les comptes importés ont un mot de
  passe inutilisable, le dump `sql/` reste ignoré, le fallback de `SECRET_KEY`
  est réservé au dev.

## Vérification

- `./env/bin/python manage.py check` : 0 problème.
- `./env/bin/python manage.py test` : 92/92 OK.
- `git diff --check` : aucun problème d'espace.
- Commit dédié à la documentation des commandes.
