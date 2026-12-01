# 028 — CI GitHub et workflow de contribution

## Demande

Améliorer le workflow GitHub du projet : vérifications automatiques, mises à
jour des dépendances et contribution par pull request.

## Objectif

Pour un développeur solo, mettre en place le minimum qui empêche `main` de
casser :

- une CI unique (tests Django, migrations, configuration de production, lint,
  CSS compilé) ;
- Gitleaks modernisé et Dependabot + dependency review ;
- une PR par changement de code, sans approbation obligatoire, avec des checks
  requis.

Hors périmètre pour l'instant : CD, CodeQL, seuil de couverture, release
automatique, modèles d'issues.

## Todolist

- [x] Créer `workflow/028-ci-github/plan.md`.
- [x] Ajouter `requirements-dev.txt` (Ruff) et `ruff.toml`.
- [x] Corriger les signalements Ruff de base.
- [x] Ajouter `.ruff_cache/` au `.gitignore`.
- [x] Créer `.github/workflows/ci.yml` (Django 3.12/3.14 + CSS).
- [x] Moderniser `.github/workflows/secret-scanning.yml`.
- [x] Créer `.github/workflows/dependency-review.yml`.
- [x] Créer `.github/dependabot.yml`.
- [x] Créer `.github/pull_request_template.md`.
- [x] Mettre à jour README, COMMANDES et AGENTS.
- [x] Vérifier localement : Ruff, check, migrations, tests, deploy check, CSS.
- [ ] Configurer la protection de `main` et les réglages GitHub après le
      premier run CI (hors dépôt).

## Fait

- `requirements-dev.txt` : `-r requirements.txt` + `ruff==0.17.6`.
- `ruff.toml` : cible `py312`, règles `E4/E7/E9/F/I/UP/B`, migrations exclues.
- Nettoyage Ruff : 28 signalements corrigés, dont imports triés/inutilisés,
  `datetime.UTC`, littéraux bytes, 10 lambdas `l` renommés en `ligne`,
  `zip(..., strict=True)` et une variable inutilisée.
- `.github/workflows/ci.yml` : matrice Python 3.12/3.14, Ruff, `check`,
  contrôle des migrations, `check --deploy` avec clé générée, tests ; job CSS
  avec `npm ci` et contrôle que `static/css/app.css` est à jour.
- `.github/workflows/secret-scanning.yml` : `gitleaks/gitleaks-action@v3`,
  checkout v7, permissions en lecture seule, concurrence et déclenchement
  manuel.
- `.github/workflows/dependency-review.yml` : action v5, seuil `high`, PR
  uniquement.
- `.github/dependabot.yml` : pip, npm et GitHub Actions, hebdomadaire, groupes
  minor/patch.
- `.github/pull_request_template.md` : résumé, type de changement, checklist.
- README (badge CI, prérequis, section Qualité et CI), COMMANDES (§1, §4, §5)
  et AGENTS (Ruff, CI, convention de branche/PR).
- Le changement local en cours dans `workflow/020-mot-de-passe-dynamique/plan.md`
  n'a pas été touché.

## Vérification

- `ruff check .` : OK.
- `manage.py check` : 0 problème.
- `manage.py makemigrations --check --dry-run` : « No changes detected ».
- `manage.py test` : 212 tests OK.
- `manage.py check --deploy --fail-level WARNING` avec clé générée et HSTS
  preload : 0 problème.
- `npm ci` : 0 vulnérabilité ; `npm run build:css` puis
  `git diff --exit-code -- static/css/app.css` : aucun diff.
- Validation YAML contre les schémas SchemaStore GitHub Actions et Dependabot :
  OK.
- Reste à faire côté GitHub : activer la protection de `main`, Dependabot
  alerts/security updates, secret scanning + push protection et private
  vulnerability reporting ; vérifier le premier run CI sur la PR.
