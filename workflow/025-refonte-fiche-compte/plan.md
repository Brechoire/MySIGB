# 025 — Refonte UI/UX fiche compte /comptes/<username>/ (+ cohérence accueil)

## Demande

Refaire l'UI/UX de `http://localhost:8000/comptes/XXXXX/` pour une belle présentation
(toujours RGAA 4.1.2 / WCAG 2.2 AA). Ajouter des tooltips dynamiques si besoin.
Objectif : intuitif et simple à prendre en main.

Choix validés : périmètre fiche + accueil (harmonisation légère) ;
tooltips = aide contextuelle accessible (bouton clavier + survol/focus/clic,
refermable Echap) ; préférences = 3 accordéons `<details>` avec résumé lisible.

## Objectif

Fiche staff lisible en 10 secondes : qui (identité + rôle + statut), quoi surveiller
(activité, mot de passe à changer), détails techniques repliés mais accessibles.
Zéro secret affiché. Cohérence visuelle avec l'accueil (cartes, badges, tableaux).

## Todolist

- [x] `accounts/views.detail` : contexte enrichi (valeurs affichables Oui/Non/—, aides claires, résumés), aucun secret
- [x] `accounts/templates/accounts/detail.html` : fil d'Ariane, carte profil, carte infos, 3 `<details>`, tooltips, retour `#comptes`
- [x] `static/js/infobulle.js` : vanilla `defer`, clic/Echap/clic extérieur, une seule ouverte, `hidden + aria-expanded`
- [x] `assets/css/input.css` + rebuild `static/css/app.css` : `.infobulle`, `.bouton-aide`, `[role="tooltip"]`, variante bloc pour tableaux, `forced-colors` / `reduced-motion`
- [x] `home/templates/home/index.html` : vérifié cohérent (badges + lien « Voir la fiche »), sans restructuration
- [x] `accounts/tests_acces.py` : mise à jour + nouveaux tests fiche (structure, tooltips, détails, fragment, secrets)
- [x] Vérifier : `check` + `test` + `build:css` + `git diff --check` + contrôles de rendu

## Fait

- En-tête : fil d'Ariane Accueil → Comptes (`/#comptes`) → `@username` ; carte profil
  (avatar `initiales`, `h1` nom complet ou `@username`, badges rôle/statut/MDP, méta
  dates formatées `d/m/Y`, actions « Retour à l'annuaire » + « Gérer dans l'admin »).
- Infos compte : grille `dl` 2 colonnes, badges texte (jamais couleur seule), aides
  `?` pour droits PMB, forçage, langue, références (sans effet Django rappelé).
- Préférences : 3 `<details>` natifs (Pagination ouverte par défaut), résumé lisible
  (« 4 / 10 / 20 par page », « N options activées », « N réglages »), tableaux
  `caption sr-only + th scope`, booléens en badges Oui/Non, vides en « — ».
- Tooltips : `button[aria-expanded][aria-describedby]` + `span[role=tooltip][hidden]`,
  texte présent dans le DOM ; CSS `:hover/:focus-within` sans JS, JS pour clic/Echap.
  Variante bloc dans les tableaux (pas de découpe par `overflow-x-auto`).
- Accueil inchangé : badges et lien déjà cohérents ; seule la fiche pointe retour vers `/#comptes`.
- Pas de modèle/migration, pas de Preline JS, pas de `<style>` inline, pas d'exposition `password`.

## Vérification

- `./env/Scripts/python manage.py check` : OK (0 problème).
- `./env/Scripts/python manage.py test` : OK (209 tests, dont 10 `CompteDetailTest`).
- `npm run build:css` : OK (classes `.infobulle` / `.bouton-aide` présentes dans le CSS compilé).
- `git diff --check` : propre.
- Contrôles de rendu : fiche 200 staff (fil d'Ariane, carte, 3 `details`, tooltips,
  retour `#comptes`), 404 inconnu, non-staff redirigé, aucun hash dans le HTML.
- À la charge du demandeur : relecture visuelle navigateur (320/768/1280, zoom 200 %,
  clavier seul, lecteur d'écran) et audit RGAA chiffré.
