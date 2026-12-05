# 032 — Optimisations complémentaires de la page d'accueil

## Demande

Poursuivre l'analyse de la page d'accueil et appliquer les optimisations
restantes : suppression de l'agrégat SQL pour le staff, cache des lectures de
contexte, compression HTTP et cache des fichiers statiques en production.

Cette demande s'appuie sur la branche `031-optimisation-accueil`, qui contient
déjà l'agrégat initial et l'allègement de l'annuaire.

## Objectif

- Réutiliser l'annuaire déjà chargé pour calculer les statistiques du staff,
  et ne compter que le total pour les non-staff.
- Éviter de relire `workflow/` et `VERSION` à chaque requête grâce à un cache
  invalidé par le `mtime`.
- Compresser les réponses HTML/CSS et préparer le cache long des fichiers
  statiques versionnés en production.
- Conserver le comportement visuel et les tests existants.

## Todolist

- [x] Créer la branche `032-optimisations-accueil` et ce plan.
- [x] Écrire les tests A (statistiques sans requête supplémentaire), vérifier
      l'échec, puis implémenter.
- [x] Écrire les tests B (cache `mtime`), vérifier l'échec, puis implémenter.
- [x] Écrire le test C (gzip), vérifier l'échec, puis implémenter.
- [x] Configurer `STATIC_ROOT` et le stockage statique versionné de production.
- [x] Documenter l'activation dans `.env.example` et `COMMANDES.md`.
- [x] Vérifier : tests, `check`, Ruff, mesure des requêtes.
- [x] Renseigner « Fait » et « Vérification ».

## Fait

### A — Statistiques depuis l'annuaire (`home/views.py`)

- Pour le staff, les statistiques sont calculées depuis la liste de comptes
  déjà chargée : plus d'agrégat SQL supplémentaire.
- Pour les non-staff, seul `Compte.objects.count()` est exécuté : le template
  n'affiche que le total.
- Les tests `AccueilRequetesTest` ont été adaptés :
  - staff : 2 requêtes sur `accounts_compte` (authentification + annuaire),
    aucune requête `COUNT` ;
  - non-staff : 2 requêtes sur `accounts_compte` (authentification + total),
    dont un seul `COUNT` ;
  - l'annuaire ne charge toujours pas `password`.

### B — Cache des lectures de contexte

- `changelog/services.py` : `_dernier_nom_plan_cache(dossier, mtime_ns)` est
  mémoïsé avec `lru_cache(maxsize=8)`. Le cache est invalidé dès que le
  `mtime` du dossier `workflow/` change (ajout, suppression ou renommage).
- `app/version.py` : `_lire_version_cache(chemin, mtime_ns)` suit le même
  principe ; le fichier `VERSION` n'est relu que s'il a été modifié.
- L'identité du réseau n'est pas mise en cache : le gain est faible et
  l'invalidation multi-workers avec le cache local poserait problème.

### C — Compression et fichiers statiques

- `app/settings.py` : ajout de `GZipMiddleware` après `SecurityMiddleware`.
- `STATIC_ROOT = BASE_DIR / "staticfiles"`.
- `STORAGES` : `StaticFilesStorage` par défaut ; `ManifestStaticFilesStorage`
  si `DJANGO_MANIFEST_STATIC=True` (à activer après `collectstatic` en
  production).
- `.env.example`, `COMMANDES.md` et `AGENTS.md` documentent la procédure
  `collectstatic` + `DJANGO_MANIFEST_STATIC=True`.

## Vérification

- Tests écrits avant code et échecs observés :
  - A : `3 != 2` requêtes sur `accounts_compte`, statistiques non-staff
    encore complètes ;
  - B : `2 != 1` relecture du dossier et du fichier inchangés ;
  - C : absence de `Content-Encoding` sans le middleware.
- `./env/bin/python manage.py test` : 245 tests OK.
- `./env/bin/python manage.py check` : 0 problème.
- `./env/bin/python manage.py makemigrations --check --dry-run` :
  « No changes detected ».
- `ruff check .` : « All checks passed! ».
- `./env/bin/python manage.py check --deploy` avec un secret aléatoire de 50+
  caractères, `DJANGO_SECURE_SSL_REDIRECT=True`,
  `DJANGO_SECURE_HSTS_PRELOAD=True` et `DJANGO_MANIFEST_STATIC=True` :
  0 problème.
- Mesure sur la base de développement (staff, client de test) :
  - avant : 5 requêtes SQL (session, auth, annuaire, agrégat, identité) ;
  - après : **4 requêtes SQL** (session, auth, annuaire, identité) ;
  - réponse gzip : **90 279 octets → 6 366 octets**.
- Vérification HTTP réelle sur la page de connexion :
  `Content-Encoding: gzip` et `Vary: Cookie, Accept-Encoding`.
- `collectstatic` temporaire avec `DJANGO_MANIFEST_STATIC=True` :
  133 fichiers collectés ; en `DEBUG=False`, l'URL devient
  `/static/css/app.3683eb01b915.css`. Artefact `staticfiles/` supprimé après
  vérification (dossier déjà ignoré par Git).

## Suites possibles

- Cache de l'identité du réseau avec cache partagé (Redis/Memcached) si le
  déploiement devient multi-workers.
- Pagination ou limite de l'annuaire si le nombre de comptes augmente.
- Réglages SQLite globaux (WAL, taille de cache) pour les pages catalogue.

