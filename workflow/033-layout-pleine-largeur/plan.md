# 033 - Pages avec sidebar en pleine largeur

## Demande

Sur toutes les pages qui affichent la sidebar contextuelle, placer la sidebar contre la
gouttière gauche et faire occuper au bloc de contenu toute la largeur restante, jusqu'à la
gouttière droite. Le header, les onglets et le footer doivent suivre la même largeur pour
rester alignés.

## Numérotation et branche

La demande devait initialement être numérotée 032, mais ce numéro a été pris par
l'optimisation de la recherche catalogue. Elle est donc traitée en 033.

- Branche : `033-layout-pleine-largeur`, créée depuis le commit `9f21a6c` qui contient les
  travaux 030/031/032 déjà commités.
- `main` ayant avancé entre-temps, la branche a été mise à jour par un merge de `main` :
  les changements accueil (#6, #7) sont conservés et la refonte catalogue de la branche
  remplace l'implémentation 030 mergée via #5.
- PR : #10, empilée sur #9 (catalogue). Après merge de #9, rebaser #10 sur `main` pour ne
  garder que les changements de layout.
- Aucun bump de `VERSION` : changement de mise en page, pas une release.

## Objectif

- Supprimer le plafond `max-w-[96rem]` et le centrage `mx-auto` du shell.
- Positionner la sidebar à gauche dans la gouttière, sous le header.
- Laisser la colonne `min-w-0 flex-1` occuper tout l'espace restant.
- Aligner header, onglets et footer sur les mêmes gouttières.
- Conserver la sidebar sticky et le menu mobile `<details>`.
- Conserver les largeurs de lecture internes (`max-w-5xl`, `max-w-2xl/4xl`,
  `max-w-prose`).

## Todolist

- [x] Retirer `mx-auto max-w-[96rem]` de `templates/base.html`.
- [x] Retirer `mx-auto max-w-[96rem]` des deux conteneurs de `header.html`.
- [x] Retirer `mx-auto max-w-[96rem]` des deux conteneurs de `footer.html`.
- [x] Ajuster l'offset sticky de la sidebar.
- [x] Ajouter `home/tests_layout.py`.
- [x] Reconstruire `static/css/app.css`.
- [x] Vérifier `check`, migrations, tests et Ruff.
- [x] Contrôler le rendu Chrome headless (desktop, ultra-large, mobile).

## Fait

### Shell pleine largeur

- `templates/base.html` :
  - conteneur principal : `mx-auto flex w-full max-w-[96rem] ...` devient
    `flex w-full gap-6 px-4 py-6 sm:px-6 lg:px-8` ;
  - la sidebar reste le premier élément du flex (`hidden w-64 shrink-0 lg:block`) ;
  - la colonne de contenu reste `min-w-0 flex-1`.
- `templates/partials/header.html` : les conteneurs de la barre supérieure et des onglets
  perdent `mx-auto max-w-[96rem]`.
- `templates/partials/footer.html` : les deux conteneurs perdent `mx-auto max-w-[96rem]`.

Résultat : header, onglets, zone sidebar + contenu et footer partagent les mêmes
gouttières (`px-4` / `sm:px-6` / `lg:px-8`) sur toute la largeur de la fenêtre.

### Offset sticky de la sidebar

Le header sticky mesure 134 px de haut. L'ancien `top-28` (112 px) laissait la sidebar
glisser 22 px sous le header au défilement et masquait le haut de la carte.

- `top-28` devient `top-36` (144 px), soit 10 px sous le header.
- `max-h-[calc(100vh-8rem)]` devient `max-h-[calc(100vh-10rem)]` pour conserver une marge
  basse et un défilement interne correct.

### Test de garde

`home/tests_layout.py` (2 tests) vérifie sur `/` :

- la présence du conteneur `flex w-full gap-6 ...` et l'absence de `max-w-[96rem]` ;
- la présence de l'`<aside>` et de la colonne `min-w-0 flex-1`.

### CSS

`npm run build:css` : `static/css/app.css` est reconstruit. Le diff ajoute `top-36` et
`max-h-[calc(100vh-10rem)]`. L'utilitaire `.max-w-[96rem]` reste présent car le plan 014
mentionne encore la classe et Tailwind scanne aussi les fichiers Markdown ; il est sans
effet sur le rendu.

### Merge de `main`

- Merge de `origin/main` dans la branche 031 (PR #9) puis dans 033, sans conflit sur le
  layout.
- Résolution côté catalogue : la version 030/031/032 de la branche est conservée ; les
  changements accueil #6/#7 sont pris en compte.
- CSS reconstruit après merge. Suite complète : 276 tests OK.

### Non modifié

- Largeurs de lecture internes : fiche compte (`max-w-5xl`), formulaires
  (`max-w-2xl`/`max-w-4xl`), accessibilité (`max-w-prose`).
- Navigation, libellés, fonctionnalités, données.
- `/admin/` (hors périmètre).

## Vérification

- `./env/Scripts/python.exe manage.py check` : 0 problème.
- `./env/Scripts/python.exe manage.py makemigrations --check --dry-run` : aucune migration.
- `./env/Scripts/python.exe manage.py test` : 276 tests OK après merge de `main`.
- `ruff check .` : « All checks passed! ».
- `npm run build:css` : OK ; CSS versionné à jour.

Contrôles visuels Chrome headless sur pages rendues avec la base de développement :

| Scénario | Résultat |
|---|---|
| Exemplaires 1920 × 1080 | sidebar à 32 px, contenu de 312 px à 1888 px, header/footer alignés |
| Exemplaires 2560 × 1440 | contenu jusqu'à 2528 px, pas de plafond |
| Exemplaires 1280 × 900 et 1024 × 900 | sidebar visible, contenu fluide, filtres repliés correctement |
| Exemplaires 390 px et 320 px (CDP) | sidebar remplacée par « Menu Catalogue », `scrollWidth = innerWidth` (aucun débordement) |
| Défilement 1920 × 1080 | sidebar sticky à 144 px, 10 px sous le header de 134 px |
| Accueil et Administration 1920 | cartes et footer pleine largeur, sidebar à gauche |
| Connexion 1920 | formulaire toujours centré (`max-w-md`), header/footer pleine largeur |
