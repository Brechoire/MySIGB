# 022 — Sécurisation page mot de passe : correctifs dev + checklist production

## Demande

Analyser la sécurité de `/comptes/mot-de-passe/` puis corriger au niveau dev local (mot de passe 8 caractères minimum exigé), et consigner les corrections à vérifier/faire en production.

## Objectif

- Dev local : politique 8 caractères explicite et testée, page non mise en cache, `Referrer-Policy: same-origin`, réglage e-mail Django effectif (console en dev).
- Production : checklist de vérification avant mise en ligne (secret, DEBUG, hôtes, TLS/HSTS, cookies, `check --deploy`) + restes à décider (rate-limit, CSP, sessions, MFA).

## Todolist

- [x] Rendre le minimum 8 caractères explicite (`OPTIONS min_length: 8`, tests 7 refusé / 8 accepté).
- [x] `never_cache` sur `MotDePasseChangeView` (test `Cache-Control: no-store`).
- [x] `SECURE_REFERRER_POLICY = "same-origin"` global (test header).
- [x] Corriger le réglage e-mail inopérant (`MAILERS` → `EMAIL_*`, console en dev / SMTP en prod via `DJANGO_EMAIL_*`).
- [x] Vérifier : `check`, suite complète, `git diff --check`.
- [ ] Production : appliquer la checklist ci-dessous avant mise en ligne.

## Fait (dev local)

- `app/settings.py` : `MinimumLengthValidator` avec `OPTIONS: {min_length: 8}` + commentaire ; `SECURE_REFERRER_POLICY = "same-origin"` ; bloc e-mail réécrit en clés Django (`EMAIL_BACKEND/HOST/PORT/USER/PASSWORD/USE_TLS/USE_SSL`, console en `DEBUG`, SMTP sinon avec les mêmes variables `DJANGO_EMAIL_*` que `.env.example`).
- `accounts/views.py` : `@method_decorator(never_cache, name="dispatch")` sur `MotDePasseChangeView` (la vue mère applique déjà `login_required`, `csrf_protect`, `sensitive_post_parameters` + `update_session_auth_hash`).
- `accounts/tests.py` : 5 nouveaux tests (`MotDePasseDynamiqueTest`) — 7 caractères refusé, 8 caractères accepté (302 + hash vérifié), `Cache-Control: no-store`, `Referrer-Policy: same-origin`, clés `EMAIL_*` présentes et `MAILERS` supprimé.
- Aucun changement de template/JS : la checklist affiche déjà « minimum 8 caractères », cohérente avec le serveur.

## Vérification (dev local)

- `env\Scripts\python.exe manage.py check` : 0 problème.
- `env\Scripts\python.exe manage.py test accounts` : 56 tests OK (dont 5 nouveaux).
- `env\Scripts\python.exe manage.py test` : 184 tests OK.
- `git diff --check` : propre.

## Checklist production (à vérifier / faire en production)

Avant toute mise en ligne, avec l'environnement réel (`DJANGO_DEBUG=False`, secret et hôtes définis) :

1. `DJANGO_SECRET_KEY` aléatoire ≥ 50 caractères (le démarrage refuse sinon) ; `DJANGO_DEBUG=False` ; `DJANGO_ALLOWED_HOSTS` = domaine réel ; `chmod 600 .env db.sqlite3`.
2. `./env/bin/python manage.py check --deploy` : seul avertissement toléré `security.W021` (HSTS preload volontairement inactif).
3. TLS actif : `SECURE_SSL_REDIRECT=True` (ou terminaison TLS + `DJANGO_BEHIND_PROXY=True`), `CSRF_TRUSTED_ORIGINS=https://…`, HSTS `31536000` + subdomains, cookies `Secure` (automatiques quand `DEBUG=False`).
4. Rejouer ce plan : POST 7 caractères → 200 « au minimum 8 caractères » ; POST 8 caractères valides → 302 ; headers `Cache-Control: no-store` et `Referrer-Policy: same-origin` sur la page ; aucun secret dans les logs.
5. SMTP réel : renseigner `DJANGO_EMAIL_HOST/PORT/USER/PASSWORD/USE_TLS` et tester l'envoi (le backend console ne sert qu'en dev).

## Reste à décider (non traité ici)

- Limitation de tentatives / verrouillage sur `/comptes/connexion/` et `old_password` (ex. `django-axes` ou `ratelimit`) ; journalisation des accès.
- CSP (`Content-Security-Policy` same-origin d'abord en `Report-Only`, la page s'y prête : un seul script local en `defer`, pas d'inline).
- Durée de session (`SESSION_COOKIE_AGE`, expiration à la fermeture) et MFA, déjà listés au plan 019.
- Renforcement éventuel du minimum (12 caractères pour les comptes staff) — décision politique à arbitrer.
