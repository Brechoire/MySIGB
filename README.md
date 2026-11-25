# MySIGB

Système intégré de gestion de bibliothèque (Django).

## Prérequis

- Python 3.12
- Node.js 20+ (build CSS Tailwind / Preline)

## Installation

```bash
python -m venv env
source env/bin/activate
pip install -r requirements.txt
npm install
npm run build:css
cp .env.example .env
python manage.py migrate
python manage.py runserver
```

Ouvrir http://127.0.0.1:8000/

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

- `app/` : configuration Django (settings, urls, navigation)
- `home/` : page d'accueil (`/`) et accueil administration (`/administration/`)
- `accounts/` : connexion et comptes agents
- `catalogue/` : consultation du catalogue
- `changelog/` : suivi des travaux (`/suivi/`)
- `templates/` : gabarit `base.html` + partials (`header`, `sidebar`, `footer`, `messages`)
- `assets/css/` : source Tailwind
- `static/css/` : CSS compilé
