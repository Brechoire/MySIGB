# 031 — Optimisation des requêtes de la page d'accueil

## Demande

Analyser la page d'accueil (`/`) sous l'angle du code, de la vitesse et des
requêtes SQL. Mettre en œuvre les optimisations prioritaires retenues :
agrégat unique pour les statistiques de comptes et limitation des colonnes
chargées pour l'annuaire staff, avec tests de non-régression.

## Objectif

- Remplacer les quatre requêtes de statistiques (dont un `SELECT` complet des
  comptes actifs) par un seul agrégat.
- Ne plus charger les colonnes inutiles de `Compte` (mot de passe, e-mail,
  données PMB) pour l'annuaire staff.
- Verrouiller le nombre et la forme des requêtes par des tests.
- Ne changer ni l'interface, ni les URLs, ni le schéma de base.

## Todolist

- [x] Créer la branche `031-optimisation-accueil` et ce plan.
- [x] Écrire les tests de requêtes et vérifier qu'ils échouent.
- [x] Implémenter l'agrégat de statistiques et `.only()` dans `home/views.py`.
- [x] Vérifier : tests, `check`, Ruff.
- [x] Re-mesurer les requêtes et le temps de réponse.
- [x] Renseigner les sections « Fait » et « Vérification ».

## Fait

### `home/views.py`

- Les quatre requêtes de statistiques (`count` total, `sum` sur tous les
  comptes actifs, `count` staff, `count` mot de passe à changer) sont
  remplacées par un unique `Compte.objects.aggregate(...)` avec
  `Count("id", filter=Q(...))`.
- Le `sum(1 for compte in Compte.objects.filter(is_active=True))` qui
  chargeait toutes les colonnes de tous les comptes actifs a disparu.
- L'annuaire staff utilise `.only(*CHAMPS_ANNUAIRE)` avec les huit champs
  réellement affichés (`username`, `first_name`, `last_name`, `is_superuser`,
  `is_staff`, `is_active`, `force_password_change`, `last_login`).
- Aucun changement d'interface, d'URL ou de schéma.

### `home/tests.py`

- Nouvelle classe `AccueilRequetesTest` :
  - `test_stats_utilisent_une_seule_requete_agregee` vérifie qu'il n'y a
    qu'une requête `COUNT` sur `accounts_compte` (authentification + annuaire
    + agrégat = 3 requêtes sur la table) ;
  - `test_annuaire_ne_charge_pas_les_colonnes_sensibles` vérifie que la
    requête de l'annuaire (`ORDER BY username`) ne sélectionne pas
    `password`.
- Les deux tests ont été écrits avant le code et ont échoué pour la raison
  attendue : `6 != 3` requêtes, puis `"password"` présent dans le `SELECT`.

## Vérification

- Tests ciblés avant correction :
  - `test_stats_utilisent_une_seule_requete_agregee` : échec `6 != 3` ;
  - `test_annuaire_ne_charge_pas_les_colonnes_sensibles` : échec,
    `"password"` présent.
- `./env/bin/python manage.py test home.tests.AccueilRequetesTest` : 2 tests OK.
- `./env/bin/python manage.py test home` : 60 tests OK.
- `./env/bin/python manage.py test` : 239 tests OK.
- `./env/bin/python manage.py check` : 0 problème.
- `./env/bin/python manage.py makemigrations --check --dry-run` :
  « No changes detected ».
- `ruff check home app changelog identite accounts` : « All checks passed! ».
- Mesure sur la base de développement (utilisateur staff, client de test) :
  - avant : 8 requêtes SQL, dont 3 `SELECT` complets sur `accounts_compte` ;
  - après : **5 requêtes SQL**, dont 1 agrégat et 1 annuaire limité aux
    colonnes utiles ;
  - temps mural moyen sur 10 requêtes : ~6,5 ms (dans la variabilité des
    mesures précédentes ; le gain principal est la suppression du
    chargement complet des comptes actifs et des colonnes sensibles).
- `git diff --check` : propre.
- CI PR #6 : le build Tailwind détecte le mot `filter` dans `home/views.py`
  et dans ce plan, ce qui ajoute l'utilitaire `.filter`. `npm run build:css`
  a été relancé et `static/css/app.css` régénéré et commité pour que
  `git diff --exit-code` passe.

## Suites possibles (hors périmètre de cette demande)

- Cache par `mtime` de `dernier_nom_plan` et `lire_version` (P3).
- Compression gzip et cache long des fichiers statiques en production (P4).
- Pagination ou limite de l'annuaire si le nombre de comptes augmente.

