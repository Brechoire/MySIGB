# 015 — Notes de version : catalogue, UI Tailwind/Preline, navigation par modules

## Demande

Consigner de façon détaillée les ajouts et modifications des lots 011 à 014
dans le suivi/changelog, puis committer l'ensemble.

## Objectif

Donner une vue d'ensemble lisible dans `/suivi/` : fonctionnalités livrées,
fichiers touchés, décisions et vérifications, pour accompagner le commit.

## Todolist

- [x] Relire et compléter les plans 011, 012, 013 et 014
- [x] Rédiger les notes de version détaillées (ce plan)
- [x] Vérifier le rendu `/suivi/` et la suite de tests
- [x] Committer l'ensemble du lot

## Ajouts

### Catalogue PMB (plan 011)

- App `catalogue` : 16 modèles miroirs en lecture seule (11 référentiels +
  5 modèles bibliographiques), identifiants PMB conservés en `legacy_*`,
  contraintes métier et libellés FR.
- Vues `/catalogue/` (pagination 20 + recherche titre/complément/code),
  `/catalogue/<legacy_notice_id>/` (notice, auteurs, catégories, bulletins,
  exemplaires), `/catalogue/exemplaires/` (recherche code-barres/cote).
- Admin Django enregistré pour corrections manuelles.
- Templates et tests sur jeu synthétique ; garde-fou anti-N+1 sur les
  catégories.

### Import du catalogue (plan 013)

- `catalogue/parsing.py` : lecture en flux du dump, tuples SQL, décodage
  utf-8 → cp1252 → latin-1.
- Commande `import_pmb_catalogue` : extraction JSONL temporaire, chargement
  ordonné par lots de 1 000, auto-références en `bulk_update`, simulation par
  défaut, `--apply`, `--rejets`, `--limite`, `--garder-extraction`.
- Import réel : 71 313 notices, 87 457 exemplaires, 5 478 bulletins,
  59 638 auteurs, 135 214 responsabilités, 40 768 liaisons catégories.
- Migration `0002` : `Bulletin.code_barres` non unique, perte silencieuse
  supprimée.

### Socle UI Tailwind/Preline (plan 012)

- Build local Tailwind CSS 4.3.5 + Preline UI 5.1.0 + `@tailwindcss/forms` :
  `package.json`, `package-lock.json`, `assets/css/input.css`,
  `static/css/app.css` versionné, scripts `build:css` / `watch:css`.
- `STATICFILES_DIRS` et chargement du CSS dans `base.html`.
- Partials `header`, `footer`, `messages` + lien d'évitement.
- Accueil : hero, cartes de fonctionnalités, indicateurs (total, actifs,
  staff, mot de passe à changer), annuaire en cartes (initiales, rôles,
  statuts, dernière connexion, date de création), lien fiche réservé au staff,
  état vide.
- `Compte.initiales` et statistiques dans la vue d'accueil.
- Pages de connexion / mot de passe / déconnexion en cartes centrées.
- Styles de base pour les pages non encore refondues (typo, listes, `dl`,
  tableaux, formulaires, `pre`/`code`, `.errorlist`, `.helptext`).
- Aucun JS Preline chargé.

### Navigation par modules (plan 014)

- `app/navigation.py` : registre des modules (Accueil, Catalogue, Suivi,
  Administration staff), groupes, liens actifs, liens « à venir » et liens
  externes admin ; context processor `navigation`.
- Header à deux niveaux : marque/utilisateur, puis onglets de modules avec
  soulignement actif et `aria-current`.
- Sidebar contextuelle `templates/partials/sidebar.html` : groupes repliables
  en `<details>` sans JS, groupe actif ouvert, entrées futures non cliquables.
- Desktop : sidebar sticky sous le header ; mobile : menu repliable
  « Menu <module> ».
- Page `/administration/` (staff) : accès aux comptes, groupes, admin Django
  et commandes d'import PMB.
- Ancres `#comptes`, `#fonctionnalites`, `#dernier`, `#historique` avec offset
  sous le header sticky.
- Responsive : header en `flex-wrap`, nom complet et sous-titre masqués sur
  mobile, onglets scrollables sans barre visible.

## Modifications

- `app/settings.py` : app `catalogue`, `STATICFILES_DIRS`, context processor
  `app.navigation.navigation`.
- `app/urls.py` : inclusion des URLs catalogue.
- `accounts/models.py` : propriété `initiales`.
- `accounts/templates/accounts/*.html` : cartes de connexion, mot de passe,
  déconnexion et confirmation.
- `accounts/tests.py` : tests des initiales.
- `home/views.py` : statistiques de l'annuaire ; vue `administration`.
- `home/urls.py` : route `/administration/`.
- `home/templates/home/index.html` : refonte complète de l'accueil + ancres.
- `home/templates/home/administration.html` : nouveau tableau de bord staff.
- `home/tests.py` et `home/tests_navigation.py` : annuaire, stats, partials,
  onglets et sidebars.
- `templates/base.html` : shell responsive avec sidebar desktop/mobile.
- `templates/partials/header.html`, `footer.html`, `messages.html`,
  `sidebar.html` : navigation et messages réutilisables.
- `changelog/templates/changelog/index.html` : ancres `#dernier` et
  `#historique`.
- `docs/sql/MAPPING_IMPORT.md`, `docs/sql/MEMO_SQL.md` : mapping et mesures
  de la reprise catalogue.
- `README.md`, `AGENTS.md` : build front, structure, navigation par modules,
  commandes d'import.
- `workflow/011` à `workflow/015` : traçabilité des lots.

## Vérification

- `npm run build:css` : OK, `static/css/app.css` ≈ 69 Ko.
- `./env/bin/python manage.py check` : 0 problème.
- `./env/bin/python manage.py test` : 92/92 OK (dont 10 tests de navigation).
- Rendu Chrome headless : accueil, catalogue, administration et connexion en
  desktop 1440 px ; accueil et catalogue en mobile 390 px.
- `git diff --check` : aucun problème d'espace.
- Dump `sql/`, `db.sqlite3`, `node_modules/`, `env/` et `.env` restent ignorés.

## Commit

Commit unique regroupant les lots 011 à 015 : catalogue PMB, import,
socle UI Tailwind/Preline, navigation par modules et mise à jour du suivi.
