# 012 — Refonte UI/UX de l'accueil (Tailwind CSS + Preline UI)

## Demande

Améliorer le design UI/UX de la page d'accueil pour présenter les comptes
enregistrés. Build local Tailwind CSS + Preline UI (pas de CDN). L'accueil
sert de référence visuelle aux autres pages : header, footer et messages
doivent être des partials réutilisables.

## Objectif

- Outillage local Tailwind CSS v4 + Preline UI v5, CSS compilé dans
  `static/css/app.css`, sans dépendance Python supplémentaire.
- `base.html` refondu autour de `partials/header.html`,
  `partials/footer.html` et `partials/messages.html`.
- Accueil : hero, cartes de fonctionnalités, statistiques des comptes et
  annuaire en cartes (avatar/initiales, rôles, statut, dernière connexion).
- Pages existantes maintenues lisibles via les styles de base (typo,
  tableaux, formulaires) en attendant leur refonte.
- Aucun JavaScript Preline dans ce lot : composants statiques uniquement.

## Todolist

- [x] TDD : tests accueil (cartes, stats, header/footer, lien fiche staff) + `Compte.initiales` — RED
- [x] Setup npm : `package.json`, Tailwind CLI v4, Preline v5, `assets/css/input.css`
- [x] `STATICFILES_DIRS`, build `static/css/app.css`, `.gitignore`
- [x] `Compte.initiales` + statistiques de la vue accueil — GREEN
- [x] Partials header/footer/messages + `base.html` + lien d'évitement
- [x] Refonte `home/index.html` (hero, fonctionnalités, stats, cartes comptes, état vide)
- [x] Styles de base pour les pages non encore refondues (typo, tableaux, formulaires, auth en carte)
- [x] Docs : README, AGENTS.md
- [x] Vérifier : `npm run build:css`, `manage.py check`, `manage.py test`, rendu manuel
- [x] Suite documentée dans 013 (import catalogue), 014 (navigation) et 015 (notes de version).

## Fait

- Build local : Tailwind CSS 4.3.5, `@tailwindcss/cli`, `@tailwindcss/forms`
  et Preline UI 5.1.0. Source `assets/css/input.css`, sortie
  `static/css/app.css` (minifiée, versionnée). `node_modules/` ignoré.
- `STATICFILES_DIRS = [BASE_DIR / "static"]`.
- `templates/base.html` : CSS statique, lien d'évitement « Aller au contenu »,
  header/footer/messages en partials, conteneur commun.
- `partials/header.html` : marque, navigation Accueil/Catalogue/Suivi avec état
  actif (`aria-current`), pastille utilisateur (initiales + nom) et déconnexion
  POST. `partials/footer.html` : marque, liens et copyright. `partials/messages.html` :
  alertes colorées.
- `Compte.initiales` : prénom + nom, repli sur les deux premiers caractères de
  l'identifiant.
- Vue accueil : statistiques (total, actifs, staff, mot de passe à changer)
  calculées sur la liste déjà chargée.
- Accueil : hero, 3 cartes de fonctionnalités, 4 indicateurs, cartes comptes
  avec badges rôle/statut/forçage, dates de connexion/création, lien « Voir la
  fiche » réservé au staff, état vide.
- Liens « Catalogue » ajoutés dans header et footer : le test du plan 011 les
  attendait et la navigation est désormais centralisée dans les partials.
- Pages de connexion, changement de mot de passe, déconnexion et confirmation
  en cartes centrées.
- Styles de base pour les pages non refondues : titres, liens, listes, `dl`,
  tableaux, formulaires, `pre`/`code`, `.errorlist`, `.helptext`.
- Aucun script Preline chargé (composants statiques uniquement).
- Aucune migration : seules une propriété de modèle et la vue ont changé.

## Vérification

- `npm run build:css` : OK (Tailwind 4.3.5, `static/css/app.css` ≈ 52 Ko).
- `npm run watch:css` : reste actif (`--watch=always`), vérifié puis arrêté.
- `./env/bin/python manage.py check` : 0 problème.
- `./env/bin/python manage.py test` : 72/72 OK (dont les tests catalogue 011).
- Rendu manuel Chrome headless : accueil desktop 1440 px, accueil mobile
  390 px et page de connexion — header, hero, indicateurs, cartes et footer
  conformes.
