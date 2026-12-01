# MySIGB

[![CI](https://github.com/Brechoire/MySIGB/actions/workflows/ci.yml/badge.svg)](https://github.com/Brechoire/MySIGB/actions/workflows/ci.yml)

Système intégré de gestion de bibliothèque (Django).

## Prérequis

- Python 3.12 à 3.14 (la CI teste 3.12 et 3.14)
- Node.js 20+ (build CSS Tailwind / Preline ; la CI utilise Node 24)

## Installation

```bash
# Si le venv n'existe pas encore (Python 3.12)
python3.12 -m venv env

./env/bin/pip install -r requirements-dev.txt
npm install
npm run build:css
cp .env.example .env
./env/bin/python manage.py migrate
./env/bin/python manage.py createsuperuser
./env/bin/python manage.py runserver
```

`requirements-dev.txt` inclut `requirements.txt` et Ruff ; en production,
`requirements.txt` suffit.

Ouvrir http://127.0.0.1:8000/

> `.env` est chargé automatiquement par `app/settings.py` s'il existe, sans
> écraser les variables déjà exportées. En production, définir
> `DJANGO_DEBUG=False`, une `DJANGO_SECRET_KEY` aléatoire d'au moins 50
> caractères et `DJANGO_ALLOWED_HOSTS`, puis lancer
> `./env/bin/python manage.py check --deploy`. Restreindre les permissions :
> `chmod 600 .env db.sqlite3`.

> Référence complète et ordonnée (imports PMB, tests, watch CSS, dépannage) :
> [`COMMANDES.md`](COMMANDES.md).

## Front-end

Le CSS est compilé localement avec Tailwind CSS v4 et Preline UI v5 :

- source : `assets/css/input.css`
- sortie versionnée : `static/css/app.css`

Après une modification de template, relancer `npm run build:css` (ou
`npm run watch:css` pendant le développement).

## Navigation

Le header expose des onglets de modules (Accueil, Catalogue, Suivi,
Administration pour le staff). La sidebar est contextuelle : elle change
selon l'onglet actif et ses groupes sont repliables sans JavaScript. Le
registre des modules et des liens se trouve dans `app/navigation.py`.

## Version et dépôt

La version affichée dans le pied de page est lue depuis le fichier `VERSION`
à la racine (format `MAJOR.MINOR.PATCH`). Le pied de page affiche aussi le
dernier plan du suivi (`workflow/`) et un lien vers le dépôt GitHub.

Pour une release, mettre à jour `VERSION` et aligner la version de
`package.json` dans le même commit. L'URL du dépôt est le réglage
`DEPOT_URL` (`app/settings.py`), surchargeable par `DJANGO_DEPOT_URL` ; seules
les URL `http(s)` sont affichées. Le fichier `VERSION` doit être déployé avec
le code.

## Personnalisation du réseau

L'identité du réseau (nom, accroche, description, logo) est modifiable depuis
`/administration/personnalisation/`, réservé aux superusers. Ces valeurs
remplacent « MySIGB » dans le titre, le header, le footer et les titres de
pages. Le logo est uploadé dans `media/identite/` (ignoré par Git) ; `Pillow`
est requis. Sans logo, l'icône livre actuelle est utilisée. En production, ne
servir que `/media/identite/`, pas tout le dossier `media/`.

## Qualité et CI

Les pull requests vers `main` sont vérifiées par GitHub Actions :

- Ruff, `manage.py check`, contrôle des migrations et suite de tests sur
  Python 3.12 et 3.14 ;
- `check --deploy` avec une clé générée à la volée ;
- reconstruction du CSS et contrôle que `static/css/app.css` est à jour ;
- Gitleaks et dependency review.

Les commandes locales équivalentes sont dans [`COMMANDES.md`](COMMANDES.md).
Les changements de code passent par une pull request vers `main` ; la
protection de branche (PR obligatoire + checks requis) est à activer dans les
réglages GitHub.

## Structure

- `COMMANDES.md` : référence des commandes (installation, dev, imports, dépannage)
- `VERSION` : version du projet affichée dans le pied de page
- `app/` : configuration Django (settings, urls, navigation)
- `home/` : page d'accueil (`/`) et accueil administration (`/administration/`)
- `accounts/` : connexion et comptes agents
- `catalogue/` : consultation du catalogue
- `changelog/` : suivi des travaux (`/suivi/`)
- `identite/` : identité du réseau et page de personnalisation superuser
- `.github/` : workflows CI, Dependabot et modèle de PR
- `workflow/` : plans de suivi des demandes
- `templates/` : gabarit `base.html` + partials (`header`, `sidebar`, `footer`, `messages`)
- `assets/css/` : source Tailwind
- `static/css/` : CSS compilé
- `media/identite/` : logos uploadés (ignoré par Git)
