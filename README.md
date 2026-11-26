# MySIGB

Système intégré de gestion de bibliothèque (Django).

## Prérequis

- Python 3.12
- Node.js 20+ (build CSS Tailwind / Preline)

## Installation

```bash
# Si le venv n'existe pas encore (Python 3.12)
python3.12 -m venv env

./env/bin/pip install -r requirements.txt
npm install
npm run build:css
cp .env.example .env
./env/bin/python manage.py migrate
./env/bin/python manage.py createsuperuser
./env/bin/python manage.py runserver
```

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

## Personnalisation du réseau

L'identité du réseau (nom, accroche, description, logo) est modifiable depuis
`/administration/personnalisation/`, réservé aux superusers. Ces valeurs
remplacent « MySIGB » dans le titre, le header, le footer et les titres de
pages. Le logo est uploadé dans `media/identite/` (ignoré par Git) ; `Pillow`
est requis. Sans logo, l'icône livre actuelle est utilisée. En production, ne
servir que `/media/identite/`, pas tout le dossier `media/`.

## Structure

- `COMMANDES.md` : référence des commandes (installation, dev, imports, dépannage)
- `app/` : configuration Django (settings, urls, navigation)
- `home/` : page d'accueil (`/`) et accueil administration (`/administration/`)
- `accounts/` : connexion et comptes agents
- `catalogue/` : consultation du catalogue
- `changelog/` : suivi des travaux (`/suivi/`)
- `identite/` : identité du réseau et page de personnalisation superuser
- `templates/` : gabarit `base.html` + partials (`header`, `sidebar`, `footer`, `messages`)
- `assets/css/` : source Tailwind
- `static/css/` : CSS compilé
- `media/identite/` : logos uploadés (ignoré par Git)
