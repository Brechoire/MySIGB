# 029 — Version du projet et liens dans le pied de page

## Demande

Afficher dans le pied de page la version du projet, un lien vers le système de
suivi (dernier plan) et le lien du dépôt GitHub.

## Objectif

- Disposer d'une source de version simple et fiable : fichier `VERSION` à la
  racine, au format `MAJOR.MINOR.PATCH`.
- Afficher dans le footer : la version, le dernier plan du suivi et le dépôt.
- Rendre l'URL du dépôt configurable sans modification du code.
- Garantir des replis propres (version absente, plan absent, URL invalide) et
  une présentation accessible (clavier, lecteurs d'écran, responsive).

La version sémantique et le numéro de plan restent deux informations
distinctes : `VERSION` décrit le produit, `workflow/` décrit l'historique des
demandes.

## Todolist

- [x] Créer `VERSION` avec `0.1.0`.
- [x] Ajouter `VERSION_FILE` et `DEPOT_URL` dans `app/settings.py`.
- [x] Créer `app/version.py` (lecture/validation de la version, URL du dépôt).
- [x] Ajouter `dernier_nom_plan` dans `changelog/services.py`.
- [x] Créer `changelog/context_processors.py`.
- [x] Mettre à jour `templates/partials/footer.html`.
- [x] Ajouter les tests `home/tests_version.py` et compléter `changelog/tests.py`.
- [x] Adapter le test d'identité qui interdit « MySIGB » dans le rendu.
- [x] Mettre à jour `.env.example`, `README.md`, `COMMANDES.md` et `AGENTS.md`.
- [x] Reconstruire le CSS et vérifier l'ensemble.

## Fait

### Source de version

- `VERSION` (racine) : `0.1.0`, source unique de la version affichée.
- `app/settings.py` : `VERSION_FILE`, `DEPOT_URL` (défaut
  `https://github.com/Brechoire/MySIGB`, surchargeable par
  `DJANGO_DEPOT_URL`), context processors `app.version.version_projet` et
  `changelog.context_processors.dernier_plan`.
- `app/version.py` :
  - `lire_version` lit en UTF-8 (BOM toléré), valide `MAJOR.MINOR.PATCH` et
    renvoie une chaîne vide si le fichier est absent, illisible ou invalide ;
  - `url_depot` n'accepte que les URL `http(s)` avec un hôte, sinon renvoie
    une chaîne vide ;
  - `version_projet` expose `version_projet` et `depot_url` aux gabarits.
- `changelog/services.py` : `dernier_nom_plan` scanne uniquement les noms de
  dossiers valides de `workflow/` et renvoie le plus récent.
- `changelog/context_processors.py` : expose `dernier_plan_suivi` (`nom` et
  `numero`) ou `None`.

### Pied de page

- `templates/partials/footer.html` : barre inférieure responsive ; copyright
  à gauche, liste « Version / Dernier plan / Dépôt GitHub » à droite.
- Le lien « Suivi » reste dans la navigation existante du footer
  (Accueil/Catalogue/Suivi/Accessibilité), sans doublon.
- Replis : « Version non renseignée », lien plan masqué si `workflow/` est
  absent ou vide, lien dépôt masqué si l'URL est vide ou non http(s).
- Accessibilité : `role="list"`, `aria-label`, liens `min-h-11`,
  `target="_blank"` avec `rel="noopener noreferrer"`, icône décorative
  `aria-hidden` et mention `sr-only` « (nouvelle fenêtre) ».

### Tests et documentation

- `home/tests_version.py` : 16 tests (lecture/validation, URL du dépôt,
  affichage du footer, replis).
- `changelog/tests.py` : 3 tests pour `dernier_nom_plan`.
- `identite/tests.py` : test d'identité isolé de l'URL du dépôt
  (`override_settings(DEPOT_URL="")`), car l'URL contient « MySIGB ».
- `.env.example`, `README.md`, `COMMANDES.md` et `AGENTS.md` mis à jour.
- `static/css/app.css` reconstruit.
- `package.json` était déjà en `0.1.0` : aucune modification.

## Vérification

- `./env/Scripts/python.exe manage.py check` : 0 problème.
- `./env/Scripts/python.exe manage.py makemigrations --check --dry-run` :
  « No changes detected ».
- `./env/Scripts/python.exe manage.py test home.tests_version` : 16 tests OK.
- `./env/Scripts/python.exe manage.py test changelog` : 31 tests OK.
- `./env/Scripts/python.exe manage.py test identite` : 38 tests OK.
- `./env/Scripts/python.exe manage.py test` : 231 tests OK.
- `ruff check .` : « All checks passed! ».
- `npm run build:css` : OK ; `static/css/app.css` mis à jour.
- `git diff --check` : aucun problème d'espace.
- Captures Playwright de la page de connexion en 1440×900 et 390×844 :
  footer lisible, version `0.1.0`, lien « Dernier plan 029 » et « Dépôt
  GitHub » affichés.
