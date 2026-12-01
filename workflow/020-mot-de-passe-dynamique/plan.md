# 020 — Formulaire de mot de passe dynamique et professionnel

## Demande

Rendre le formulaire « Changer le mot de passe » (`/comptes/mot-de-passe/`) dynamique et professionnel : chaque règle (ex. « Votre mot de passe ne peut pas trop ressembler à vos autres informations personnelles. ») passe au vert si respectée, au rouge sinon, pendant la frappe, sans rechargement.

## Objectif

- Checklist vivante des 6 règles (4 validateurs Django + nouveau ≠ ancien + confirmation identique), état neutre au chargement puis vert/rouge après saisie.
- Indicateur de force simple + boutons afficher/masquer par champ.
- Accessibilité RGAA 4.1.2 AA : jamais la couleur seule (icône + texte), résumé `aria-live`, clavier, `prefers-reduced-motion`, `forced-colors`.
- Validation serveur inchangée et arbitre final (heuristiques JS honnêtes pour similarité et mots courants, mention « vérification complète à l'envoi »).
- Sans JS : formulaire actuel fonctionnel à l'identique.

## Todolist

- [x] Créer le dossier de suivi 020.
- [x] Ajouter le bloc `extra_js` à `templates/base.html`.
- [x] Restructurer `accounts/templates/accounts/mot_de_passe.html` (checklist `data-checklist`, résumé `aria-live`, jauge, bascules afficher/masquer, `data-*` utilisateur).
- [x] Créer `static/js/mot-de-passe.js` (vanilla, `defer`, fonctions pures, états attente/valide/invalide).
- [x] Ajouter les styles checklist/jauge dans `assets/css/input.css` puis `npm run build:css`.
- [x] Étendre `accounts/tests.py` (checklist présente, script chargé, erreurs serveur conservées).
- [x] Vérifier : `manage.py check`, `manage.py test accounts`, suite complète, `build:css`, essais manuels avec/sans JS + clavier.

## Fait

- `templates/base.html` : bloc `{% block extra_js %}` avant `</body>` (point d'insertion JS unique).
- `accounts/templates/accounts/mot_de_passe.html` : rendu champ par champ (ancien, nouveau, confirmation), checklist statique à 6 règles (`data-checklist`, `data-regle`, état neutre `regle-attente`, icône ○ + `.sr-only`), résumé `role="status"` + `aria-live="polite"`, jauge de force (`data-jauge`), 3 boutons afficher/masquer (`hidden` par défaut, `aria-pressed`, `aria-controls`), `data-username/prenom/nom/email` échappés, `novalidate` (le serveur tranche, erreurs serveur conservées avec `role="alert"`), chargement `static/js/mot-de-passe.js` avec `defer`.
- `static/js/mot-de-passe.js` (nouveau, vanilla, `defer`) : écouteurs `input`, normalisation minuscules + sans accents, règles longueur ≥ 8, non-numérique, différent de l'ancien, confirmation identique (fiables) + heuristiques ressemblance (fragment ≥ 4 lettres) et mots courants (liste FR/EN ~26 entrées, mention « vérification complète à l'envoi » dans le template), états attente/valide/invalide (○/✓/✕ + texte SR), résumé « X règles sur 6 », jauge faible/moyen/fort, `aria-describedby` posée en JS.
- `assets/css/input.css` + `static/css/app.css` régénéré (`npm run build:css`) : `@layer components` (`.checklist-mot-de-passe`, `.regle-valide/invalide/attente`, `.bascule-mot-de-passe`, `.zone-force/.barre-force/.remplissage-force` + `data-niveau`, `.resume-checklist`, variante `forced-colors`).
- `accounts/tests.py` : nouvelle classe `MotDePasseDynamiqueTest` (5 tests : checklist 6 règles + `aria-live` + jauge, script `defer`, boutons `aria-pressed`, `data-*` utilisateur, serveur arbitre sur mot de passe trop court).

## Vérification

- `env\Scripts\python.exe manage.py check` : 0 problème.
- `env\Scripts\python.exe manage.py test accounts` : 51 tests OK (dont 5 nouveaux).
- `env\Scripts\python.exe manage.py test` : 179 tests OK.
- `npm run build:css` : OK (classes `checklist`, `regle-valide`, `remplissage-force` présentes dans `app.css`).
- `node --check static/js/mot-de-passe.js` : OK + simulation des heuristiques (Jeanne/DUPONT/jdupont détectés, `Nouveau-Secret456!` sain, `AZERTY` courant).
- `git diff --check` : propre (avertissements LF/CRLF Windows habituels uniquement).
- Rendu réel (client de test connecté) : 200, `novalidate` présent, 3 `data-basculer`, 3 ids `id_old/new`, aucun `style=` ad hoc.
- Non vérifié manuellement (à faire au `runserver`) : frappe réelle avec/sans JS, clavier seul, lecteur d'écran (résumé annoncé), zoom 200 %, `prefers-reduced-motion`, `forced-colors` Windows.
