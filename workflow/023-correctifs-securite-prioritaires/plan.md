# 023 — Correctifs sécurité prioritaires (annuaire, rate-limit, Markdown, headers)

## Demande

Appliquer les corrections les plus importantes de l'analyse sécurité du 30/11/2026
(dev local + prod) : restreindre l'annuaire, ralentir le brute-force, neutraliser le HTML
actif du Markdown, compléter les headers, avec tests et checklist production.

## Objectif

- P0 : annuaire des comptes réservé au staff (RGPD) ; 429 anti-brute-force sur les 3 portes
  d'authentification (connexion, mot de passe, `/admin/login/`).
- P1 : HTML des plans assaini (XSS neutralisé, rendu inchangé) ; `X-Robots-Tag` sur toutes
  les réponses du forçage ; dépendances épinglées (`nh3`, `django-ratelimit`).
- Prod : checklist de vérification avant mise en ligne (secret, DEBUG, hôtes, TLS, cache
  partagé, SMTP, `check --deploy`).

## Todolist

- [x] Dépendances : `nh3==0.3.8`, `django-ratelimit==4.1.0` (+ `requirements.txt`, install vérifiée).
- [x] Réglages : `RATELIMIT_CONNEXION/MOT_DE_PASSE/ADMIN` (défauts `5/5m`, `10/5m`, `5/5m`,
  surchargeables par env, documentés dans `.env.example`).
- [x] Middleware `LimitationTentativesMiddleware` (POST, clé IP, 429 FR + `Retry-After` +
  `X-Robots-Tag`) placé après `AuthenticationMiddleware`.
- [x] `ForcePasswordChangeMiddleware` : redirection forcée avec `X-Robots-Tag` (test dédié).
- [x] Gabarit `templates/429.html` (FR, socle `base.html`).
- [x] Annuaire `home:index` réservé au staff (vue + gabarit + message FR) ; non-staff : total
  + mention « réservé aux administrateurs », aucune donnée d'autrui.
- [x] `changelog/services.py` : `nh3.clean` avec allowlist (conserve tableaux scrollables,
  `scope`, `lang`, coloration `language-*`) ; `|safe` inchangé car entrée assainie.
- [x] Tests : 10 nouveaux (rate-limit 3 portes + login normal, robots-tag forçage, annuaire
  staff/non-staff ×2 fichiers, Markdown attaque + non-régression + 22 plans réels).
- [x] Docs : `COMMANDES.md` (conduite 429 + seuils + cache prod), `.env.example`.
- [x] Vérifications : `check`, suite complète, `build:css`, `git diff --check`.

## Fait

- `requirements.txt`, `app/settings.py` (seuils + middleware), `.env.example`,
  `accounts/middleware.py` (nouveau middleware + header forçage + helpers `_delai_renvoi`),
  `templates/429.html`.
- `home/views.py` (requêtes ORM ciblées, plus de chargement systématique),
  `home/templates/home/index.html` (stats + tableau + état vide sous `is_staff`).
- `changelog/services.py` (`_ATTRIBUTS_AUTORISES` documenté), `COMMANDES.md`.
- Tests adaptés au nouveau comportement : `home/tests.py` (stats staff=2, état vide en staff,
  nouveau test de masquage), `home/tests_accessibilite.py` (tableau testé en staff + test
  de masquage), `changelog/tests.py` (assertion `onerror` corrigée en ` onerror=` —
  « ValidationError » contient « onerror »).
- Le `/suivi/` (changelog) pick up automatiquement ce plan : aucune action requise.

## Vérification (dev local)

- `env\Scripts\python.exe manage.py check` : 0 problème.
- `env\Scripts\python.exe manage.py test` : **194 tests OK** (184 avant + 10 nouveaux).
- `npm run build:css` : OK ; `git diff --check` : propre (avertissements LF/CRLF habituels).
- Non vérifié manuellement (à faire au `runserver`) : page 429 en conditions réelles,
  rendu accueil staff vs non-staff, zoom 200 %, lecteur d'écran.

## Checklist production (à faire/vérifier avant mise en ligne)

1. `DJANGO_DEBUG=False`, secret ≥ 50 car., `ALLOWED_HOSTS` réel, `chmod 600 .env db.sqlite3`.
2. `manage.py check --deploy` : seul `security.W021` toléré ; TLS + `CSRF_TRUSTED_ORIGINS`,
   HSTS, cookies `Secure` (automatiques).
3. Seuils rate-limit adaptés au trafic (`DJANGO_RATELIMIT_*`) ; **cache partagé**
   (Redis/Memcached) si plusieurs workers — sinon chaque processus a son compteur.
4. Rejeu : 7 refusé / 8 accepté, 429 après rafale + `Retry-After`, SMTP réel testé.
5. `pip-audit` (ou `osv-scanner`) en CI à côté de Gitleaks.

## Reste à décider

- MFA / captcha / notification de blocage ; verrouillage longue durée vs 429 seul.
- `SESSION_COOKIE_AGE` courte / expiration à la fermeture (postes partagés).
- CSP `Report-Only` puis stricte ; durcissement éventuel du minimum à 12 pour le staff.
