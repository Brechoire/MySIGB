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

## Structure

- `COMMANDES.md` : référence des commandes (installation, dev, imports, dépannage)
- `app/` : configuration Django (settings, urls, navigation)
- `home/` : page d'accueil (`/`) et accueil administration (`/administration/`)
- `accounts/` : connexion et comptes agents
- `catalogue/` : consultation du catalogue
- `changelog/` : suivi des travaux (`/suivi/`)
- `templates/` : gabarit `base.html` + partials (`header`, `sidebar`, `footer`, `messages`)
- `assets/css/` : source Tailwind
- `static/css/` : CSS compilé
