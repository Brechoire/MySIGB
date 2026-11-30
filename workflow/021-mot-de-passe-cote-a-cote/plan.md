# 021 — Mot de passe : formulaire et vérification côte à côte

## Demande

Afficher le formulaire d'un côté et la force du mot de passe + les vérifications de l'autre côté (côte à côte).

## Objectif

- Bureau (≥ 1024 px) : colonne gauche = ancien / nouveau / confirmation + bouton ; colonne droite = panneau « Force et vérification » (jauge + checklist 6 règles + résumé).
- Mobile : empilé dans l'ordre logique (ancien → nouveau → panneau → confirmation → bouton).
- Ordre DOM = ordre logique (lecteurs d'écran), placement visuel via `grid` + `lg:col-start` / `lg:row-*` uniquement.
- Aucun changement JS/métier : mêmes hooks (`data-checklist`, `data-jauge`, `data-resume`, `data-basculer`), serveur arbitre inchangé.

## Todolist

- [x] Élargir le conteneur (`max-w-md` → `max-w-4xl`) et structurer le `fieldset` en `grid gap-6 lg:grid-cols-2`.
- [x] Placer le panneau à droite (`lg:col-start-2 lg:row-start-1 lg:row-span-3`) avec `aria-labelledby="titre-verification"` + `<h2>`.
- [x] Garder l'ordre DOM ancien → nouveau → panneau → confirmation (mobile et lecteurs d'écran cohérents).
- [x] Reconstruire le CSS (`npm run build:css`) pour les utilitaires `lg:`.
- [x] Vérifier : `check`, tests `accounts`, `git diff --check`.

## Fait

- `accounts/templates/accounts/mot_de_passe.html` : grille 2 colonnes sur `lg`, panneau latéral `Force et vérification` (`<section aria-labelledby>`, `<h2 id="titre-verification">`), indications du champ nouveau mises à jour (« …dans le panneau Force et vérification »).
- `static/css/app.css` : régénéré (nouvelles classes `lg:` détectées via le template).
- JS, validateurs, tests : inchangés (les 51 tests `accounts` passent sans modification).

## Vérification

- `env\Scripts\python.exe manage.py check` : 0 problème.
- `env\Scripts\python.exe manage.py test accounts` : 51 tests OK.
- `npm run build:css` : OK.
- `git diff --check` : propre (avertissements LF/CRLF Windows habituels).
- Non vérifié manuellement : rendu visuel au `runserver` (bureau 2 colonnes, mobile 1 colonne), zoom 200 %, clavier, lecteur d'écran.
