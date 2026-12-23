# 079 — Stabiliser le test de limitation des tentatives de mot de passe

## Demande

La CI a échoué sur
`accounts.tests_acces.LimitationTentativesTest.test_mot_de_passe_bloque_apres_trop_de_tentatives`
(`AssertionError: 200 != 429`) sur Python 3.14. Corriger le test pour qu'il ne
dépende plus du passage d'une minute.

## Analyse

Le test envoie 4 requêtes avec la limite `3/m` de `django-ratelimit`. La
fenêtre est calculée à partir de `time.time()` : si les requêtes tombent de
part et d'autre d'un changement de minute, le compteur de cache repart à zéro
et la 4e requête répond 200 au lieu de 429. Le comportement applicatif est
correct ; le test est non déterministe.

## Objectif

- Figer la fenêtre de `django_ratelimit.core._get_window` pendant
  `LimitationTentativesTest` pour que les 4 requêtes utilisent la même clé de
  cache ;
- ne modifier aucun comportement de production ;
- couvrir les trois portes (connexion, mot de passe, admin) avec ce cadre
  déterministe.

## Todolist

- [x] Créer la branche `079-stabiliser-test-ratelimit` depuis `origin/main`.
- [x] Patcher `django_ratelimit.core._get_window` dans le `setUp` de
      `LimitationTentativesTest` avec `unittest.mock.patch` et arrêt propre via
      `addCleanup`.
- [x] Recréer le plan `workflow/079-stabiliser-test-ratelimit/plan.md`.
- [x] Vérifier le test ciblé, la suite `accounts` puis la suite complète.
- [x] Bumper `VERSION`, `package.json` et `package-lock.json` en `0.22.1`.

## Fait

- `accounts/tests_acces.py` : `patch("django_ratelimit.core._get_window",
  return_value=1_700_000_060)` activé dans `LimitationTentativesTest.setUp`,
  arrêté dans `addCleanup`.
- Aucun changement de code applicatif.
- Version `0.22.1`.

## Vérification

- Fonctionnalités et composants réutilisés : `django-ratelimit` et les tests
  existants ; aucune abstraction ajoutée.
- Risques de requêtes N+1 : non applicable (test uniquement).
- Nombre de requêtes SQL avant/après : non applicable.
- Pagination et gestion des volumes : non applicable.
- Pertinence des index : non applicable.
- Pertinence du cache : le cache de limitation est vidé dans `setUp` et
  `tearDown`, et la clé de fenêtre est désormais déterministe.
- Pertinence d'un rafraîchissement partiel avec HTMX : non applicable.
- Accessibilité et navigation clavier : non applicable.
- Permissions et confidentialité : aucun changement ; les tests de limitation
  vérifient toujours le blocage des portes et le hash du mot de passe inchangé.
- Tests ajoutés ou modifiés : `accounts/tests_acces.py`
  (`LimitationTentativesTest.setUp`).
- Commandes exécutées et résultats obtenus :
  - [x] `manage.py test accounts.tests_acces.LimitationTentativesTest` : 4 tests
        réussis.
  - [x] `manage.py test accounts` : 96 tests réussis.
  - [x] `manage.py test` : 740 tests réussis.
  - [x] `ruff check .` : aucune erreur.
  - [x] `manage.py check` et `makemigrations --check --dry-run` : OK, aucune
        migration manquante.
- Limites et vérifications restant à effectuer : exécution CI GitHub
  (Python 3.12/3.14) à confirmer après commit/push/PR ; non applicable pour le
  reste.
