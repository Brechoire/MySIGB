# MySIGB — notes agent

Django 6.1 (Python 3.12 à 3.14). SIGB : catalogue, emprunts, adhérents, rôles, API (en construction — pages existantes : `/` (home), `/catalogue/` (catalogue : notices, exemplaires, référentiels en lecture seule), `/suivi/` (changelog : suivi workflow + lecteur markdown), `/comptes/` (accounts : connexion, mot de passe forcé à la 1re connexion), `/administration/` (accueil admin staff), `/administration/personnalisation/` (identité du réseau, superusers)).

## Commandes

- Référence complète et ordonnée : `COMMANDES.md` (installation, dev, imports PMB, tests, dépannage).
- Toujours utiliser le venv du projet : `./env/bin/python ...` (pas `python3` système, pas de nouveau venv).
- Vérifier : `./env/bin/python manage.py check`
- Lint : `ruff check .` (configuration `ruff.toml`, Ruff installé par `requirements-dev.txt`).
- Tests : `./env/bin/python manage.py test` (`accounts`, `catalogue`, `changelog`, `home`, `identite`).
- CI : `.github/workflows/ci.yml` (Python 3.12/3.14, Ruff, check, migrations, `check --deploy`, tests, CSS), plus Gitleaks et dependency review. `main` doit rester protégée : PR obligatoire, checks requis.
- Lancer : `./env/bin/python manage.py runserver` → http://127.0.0.1:8000/
- Après modif de modèles : `./env/bin/python manage.py makemigrations && ./env/bin/python manage.py migrate` (`db.sqlite3` est gitignoré).
- Après modif de `requirements.txt` : `./env/bin/pip install -r requirements-dev.txt`.
- Front-end : `npm install` à la racine, puis `npm run build:css` après toute modification de template (ou `npm run watch:css` en développement). Le CSS compilé `static/css/app.css` est versionné. En production : `manage.py collectstatic` puis `DJANGO_MANIFEST_STATIC=True` pour des URLs statiques versionnées (cache long).
- Imports PMB (dump local `sql/`, jamais commité) : `./env/bin/python manage.py import_pmb_users --source=... [--apply]` (comptes) et `./env/bin/python manage.py import_pmb_catalogue --source=... [--apply] [--limite=N]` (catalogue ; simulation par défaut, `--rejets` pour le journal local).

## Conventions du repo

- `app/` = config Django uniquement ; chaque fonctionnalité = une app Django dédiée (ex : `home/`).
- URLs : `app/urls.py` fait `include()` des `home.urls` à la racine ; `home/urls.py` définit `app_name = "home"` → référencer avec `{% url 'home:index' %}`, jamais en dur.
- Templates : `templates/base.html` global (via `TEMPLATES['DIRS']`) + `APP_DIRS=True` ; ex : `home/templates/home/index.html` fait `{% extends "base.html" %}` avec les blocs `title` / `content`. Header, footer, sidebar et messages sont des partials réutilisables : `templates/partials/header.html`, `footer.html`, `sidebar.html`, `messages.html`.
- UI : Tailwind CSS v4 + Preline UI v5 en build local (`assets/css/input.css` → `static/css/app.css`). Pas de CDN ni de `<style>`/`style=` ad hoc. Preline en composants statiques uniquement pour l'instant (aucun JS Preline chargé). L'accueil (`/`) sert de référence visuelle.
- Accessibilité (RGAA 4.1.2 AA / WCAG 2.2 AA) : le socle est dans `assets/css/input.css` (corps 17 px, `text-sm` 16 px, minimum 14 px, focus visible, `prefers-reduced-motion`). Les liens de contenu sont soulignés par défaut ; ajouter `no-underline` aux liens de navigation/cartes. Les formulaires réutilisent `templates/partials/champ_formulaire.html` et `required_css_class = "required"`. Les tableaux ont `caption`, `th scope` et un conteneur `overflow-x-auto` focusable. Pages d'erreur : `403.html`, `403_csrf.html`, `404.html`, `500.html`. Déclaration : `/accessibilite/` (accessible sans connexion). `/admin/` reste hors périmètre.
- Navigation par modules : `app/navigation.py` décrit les onglets du header et les groupes de la sidebar contextuelle (ajouter un module/lien là, pas dans le header). Header = onglets de modules ; la sidebar (`templates/partials/sidebar.html`) change selon l'onglet actif, groupes repliables en `<details>` sans JS ; footer = liens Accueil/Catalogue/Suivi (Suivi obligatoire header + footer). `Administration` est réservé au staff (`home:administration`) ; les liens `superuser_only` (ex. Personnalisation) ne sont visibles que pour les superusers.
- `identite/` : identité du réseau (singleton `IdentiteReseau`) exposée par le context processor `identite` ; page `/administration/personnalisation/` réservée aux superusers (403 pour le staff non-superuser). Logo `ImageField` (Pillow) stocké dans `media/identite/` ; `/media/identite/` est exempté des middlewares de connexion et de changement de mot de passe. Les gabarits utilisent `{{ identite.nom }}`, `{{ identite.accroche }}`, `{{ identite.description }}` et `{{ identite.logo.url }}`, jamais « MySIGB » en dur. Formats acceptés : PNG/JPEG/WebP, 2 Mo max.
- Suivi : dossier versionné `workflow/`, un sous-dossier `NNN-slug/plan.md` par demande, numéro incrémenté (`001-...`, `002-...`), rubriques demande / objectif / todolist / fait / vérification. À chaque demande, créer le dossier suivant.
- Version : fichier `VERSION` à la racine (`MAJOR.MINOR.PATCH`), lu par `app/version.py` et affiché dans le footer via le context processor `version_projet`, avec le dernier plan (`changelog.context_processors.dernier_plan`) et `DEPOT_URL` (env `DJANGO_DEPOT_URL`, http/https uniquement). Bumper `VERSION` et `package.json` ensemble.
- Git : une branche `NNN-slug` par demande (même numéro que `workflow/`), PR vers `main` avec le modèle `.github/pull_request_template.md` ; pas de commit direct sur `main`.
- `changelog/` : app lecture seule, sans modèle ni DB, lit uniquement `workflow/` via `services.py` (`list_plans`, `get_plan`, `rendre_markdown` avec `Markdown==3.8`, extensions `fenced_code`, `tables`). Vues `index` (dernier plan + historique) / `detail` (404 si inexistant), anti-traversée (`^[0-9]{3}-[a-z0-9-]+$` + `is_relative_to`). `|safe` uniquement sur le HTML généré depuis `workflow/` (fichiers versionnés de confiance).
- `catalogue/` : modèles miroirs PMB en lecture seule (`Notice`, `Exemplaire`, `Bulletin`, `Auteur`, `Responsabilite`, `NoticeCategorie` + référentiels). Vues `/catalogue/` (liste + recherche titre/code), `/catalogue/<legacy_notice_id>/` (fiche), `/catalogue/exemplaires/` (recherche CB/cote). Identifiants source conservés en `legacy_*` ; exclus `index_*`, `map_*`, `opac_*`, `thumbnail_url`. Import : `import_pmb_catalogue` (extraction en flux, lots, dry-run par défaut, idempotent).
- UI en français.
- Settings (`app/settings.py`) : `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS` viennent de l'env (`DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, stdlib `os.environ`, sans dépendance). Modèle : `.env.example`. Ne jamais committer `.env` ni de vrai secret (fallback insecure présent uniquement pour le dev local). `MEDIA_URL = "media/"` et `MEDIA_ROOT = BASE_DIR / "media"` pour le logo ; en `DEBUG`, `app/urls.py` sert les médias.
- Dépôt propre pour push GitHub : `env/`, `node_modules/`, `__pycache__/`, `*.pyc`, `db.sqlite3`, `.env`, `media/` ignorés. Le tooling front se limite à `package.json`, `package-lock.json`, `assets/css/` et `static/css/` ; ne pas ajouter d'autre dossier d'outillage sans demander.
- CI : workflow Gitleaks (`.github/workflows/secret-scanning.yml`) sur push/PR vers `main` — un secret commité fait échouer la CI.

## Skills sécu (global, `~/.agents/skills/`)

11 skills pentest/sécu web installées en global (pentest WSTG, XSS, SQLi, CSRF, IDOR, BFLA, OWASP API Top 10, audit security-headers, hardening Docker, Trivy, Gitleaks). Les activer sur demande langage naturel ou `@id` quand on audite ou durcit l'app.
