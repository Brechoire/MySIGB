# 088 — Lot 1 : panier privé utilisable

## Demande

Analyser le cadrage `plan/` et réaliser uniquement le lot 1 décrit dans
`plan/lot-01-panier-prive.md` : application `paniers`, paniers privés
d'exemplaires, ajout depuis le catalogue et lien vers la fiche de la notice.

## Objectif

Fournir un socle utilisable de paniers privés d'exemplaires : créer, lister,
consulter, modifier et supprimer ses paniers, y ajouter un exemplaire depuis le
catalogue sans doublon, retrouver la fiche de la notice depuis le panier, avec
un contrôle d'accès strict par propriétaire et une base extensible aux lots
suivants (partages, pointage, import PMB).

## Analyse

- Le plan comporte 15 lots en 4 phases. Le lot 1 est le prérequis du lot 2
  (partages et autorisations) ; les lots 6/7 et 10/11 seront livrés
  conjointement. Aucun de ces lots n'est inclus ici.
- État initial : branche `087-plans-paniers-opencode`, `plan/` et
  `workflow/087-plans-paniers-opencode/` non suivis, version `0.25.2`.
- Points d'intégration vérifiés dans le code :
  - `app/navigation.py` contenait déjà le groupe « Panier » et le lien
    « Voir le panier » en `a_venir` ;
  - `acces` découvre les vues nommées et exige une déclaration dans
    `paniers/acces_pages.py` ; les tests du registre comportent des listes
    exactes à mettre à jour ;
  - les exemplaires sont affichés dans `/catalogue/exemplaires/` et sur la
    fiche notice (`#exemplaires`) ; `Exemplaire` conserve `legacy_expl_id` ;
  - `assets/css/input.css` déclare ses sources Tailwind explicitement ;
  - l'admin Django n'est pas utilisé pour les paniers privés.

## Todolist

- [x] Créer la branche `088-lot-1-panier-prive` et ce plan de suivi.
- [x] Créer l'application `paniers`, les modèles `Panier` et
  `LigneExemplaire`, la migration initiale, les formulaires, services, vues,
  URLs et la déclaration de page `paniers_consultation`.
- [x] Ajouter les gabarits accessibles de liste, création/modification, détail,
  confirmation de suppression et ajout d'un exemplaire.
- [x] Intégrer les liens « Ajouter au panier » dans la liste des exemplaires
  et la fiche notice ; ajouter le lien vers la fiche notice depuis le panier.
- [x] Activer « Voir le panier » dans `app/navigation.py` et gérer le cas d'un
  compte limité aux paniers sur l'accueil.
- [x] Ajouter les tests (modèles, vues, droits, CSRF, confidentialité,
  catalogue, pagination, SQL/volumétrie, accessibilité structurelle) et
  adapter les tests existants du registre, de la navigation et de l'UI des
  groupes.
- [x] Mettre à jour `AGENTS.md`, `VERSION`, `package.json`,
  `package-lock.json` et reconstruire `static/css/app.css`.
- [x] Exécuter les vérifications et consigner les résultats réels ci-dessous.

## Fait

### Modèles et services

- `paniers/models.py` :
  - `Panier` : type (`TypePanier.EXEMPLAIRES` uniquement), propriétaire, nom,
    commentaire, dates de création et de modification ; contrainte de type et
    index `(proprietaire, -modifie_le, -id)`.
  - `LigneExemplaire` : FK locales vers `Panier` et `catalogue.Exemplaire`,
    agent et date d'ajout, champs de pointage (`pointe`, `pointe_par`,
    `pointe_le`), unicité `(panier, exemplaire)`, index
    `(panier, -ajoute_le, -id)` et contrôle de concordance du type dans
    `clean()`/`save()`.
- `paniers/services.py` : requêtes filtrées par propriétaire, compteurs
  agrégés, ajout idempotent par `get_or_create`, validation d'URL `next`.
- `paniers/migrations/0001_initial.py` : modèles, contraintes et index.

### Vues, URLs et accès

- `/paniers/` (`paniers:index`), `/paniers/nouveau/` (`paniers:creer`),
  `/paniers/<id>/` (`paniers:detail`), `/paniers/<id>/modifier/`
  (`paniers:modifier`), `/paniers/<id>/supprimer/` (`paniers:supprimer`),
  `/paniers/ajouter/?exemplaire=<id>` (`paniers:ajouter_exemplaire`).
- Page accordable `paniers_consultation` (groupe Catalogue, ordre 30) ;
  toutes les vues partagent ce droit.
- Toutes les vues sont en `@never_cache` ; les paniers étrangers renvoient 404
  y compris pour un superuser ; l'ajout cible uniquement les paniers du compte
  via un `ModelChoiceField` filtré.
- Suppression : confirmation GET puis POST ; les lignes sont supprimées en
  cascade, les exemplaires restent intacts.

### Interface et intégration

- Nouveaux gabarits : `paniers/templates/paniers/index.html`, `detail.html`,
  `form.html`, `confirmer_suppression.html`, `ajouter.html`.
- Liste et détail paginés par 20 ; tableau du détail avec compteurs, lien vers
  la fiche notice (`#exemplaires`) selon les droits, aucune donnée d'emprunteur.
- `catalogue/views.py` calcule `peut_gerer_paniers` une seule fois ; liens
  « Ajouter au panier » ajoutés dans `catalogue/exemplaires.html` (colonne
  conditionnelle) et `catalogue/notice_detail.html` (ligne d'exemplaire).
- `app/navigation.py` : lien « Voir le panier » actif vers `/paniers/`,
  application `paniers` rattachée au module Catalogue.
- `home/templates/home/index.html` : la condition d'absence de pages
  fonctionnelles tient compte des paniers.
- `assets/css/input.css` : source `paniers/templates` ajoutée ; CSS reconstruit.

### Documentation et version

- `AGENTS.md` : page `/paniers/` et conventions de l'application ajoutées.
- `VERSION`, `package.json`, `package-lock.json` : `0.26.0`.
- Tests ajoutés : `paniers/tests.py` (35 tests) ; tests existants adaptés dans
  `acces/tests.py`, `acces/tests_ui.py` et `home/tests_navigation.py`.

## Vérification

- **Fonctionnalités et composants réutilisés** : `base.html`, partials
  `champ_formulaire.html`, `pagination.html`, `messages.html`, `icone.html`,
  `catalogue_ui.icone_type`, helpers d'accès (`utilisateur_peut_voir_vue`,
  `donner_acces`), styles et composants existants. Aucun JavaScript ajouté.
- **Risques de requêtes N+1** : compteurs de liste par annotation sur le
  queryset des paniers du compte ; compteurs de détail par une agrégation
  unique réutilisée par le paginateur ; lignes chargées avec `select_related`
  (notice, bulletin/notice, site, section, type, statut). Aucune requête dans
  les boucles de gabarit. Tests `CaptureQueriesContext` sur 1 panier / 13
  paniers et 1 ligne / 61 lignes pages 1 et 2 : nombre de requêtes constant.
- **Nombre de requêtes SQL mesuré** (données synthétiques, client de test) :
  - liste des paniers : 7 requêtes pour 1 panier comme pour 13 paniers ;
  - détail d'un panier : 8 requêtes pour 1 ligne, 61 lignes page 1 et page 2 ;
  - catalogue exemplaires avec permission paniers (1 exemplaire) : 13 requêtes.
  - Budgets de non-régression ajoutés dans les tests : ≤ 7 pour la liste,
    ≤ 8 pour le détail. Avant/après non applicable pour la nouvelle app ;
    la suite complète existante reste verte.
- **Pagination et gestion des volumes** : listes et lignes paginées par 20,
  ordre stable (`-modifie_le, -id` ; `-ajoute_le, -id`), filtres conservés par
  le partial de pagination. Test synthétique de 25 lignes sur 2 pages et de 61
  lignes sur 4 pages.
- **Index** : `panier_proprietaire_maj_idx` et `ligne_panier_ajout_idx`
  vérifiés par `QuerySet.explain()` dans les tests (utilisation constatée sur
  SQLite) ; contrainte unique `(panier, exemplaire)`.
- **Cache** : `@never_cache` sur toutes les vues des paniers ; aucune mise en
  cache de droits ni de données ; aucun partage entre comptes.
- **HTMX** : non pertinent pour ce lot ; formulaires et navigation classiques
  fonctionnant sans JavaScript. Aucun rafraîchissement partiel n'est proposé.
- **Accessibilité et navigation clavier** : structure de page, `h1` unique,
  formulaires avec labels/erreurs `role="alert"`, tableau avec `caption`,
  `th scope`, région scrollable focusable (`tabindex="0"`), lien de navigation
  actif `aria-current="page"` ; tests structurels ajoutés. Vérification
  manuelle navigateur/clavier/lecteur d'écran non réalisée dans cette session.
- **Permissions et confidentialité** : page `paniers_consultation` requise
  (403 sinon), anonyme redirigé vers la connexion, paniers filtrés par
  propriétaire, 404 sur panier étranger (y compris superuser), compteurs
  limités au compte, ajout dans un panier étranger refusé sans révéler son
  nom, CSRF testé sur création/ajout/suppression, suppression sans effet sur
  `Exemplaire`, aucune inscription dans l'admin Django.
- **Tests ajoutés ou modifiés** :
  - `paniers/tests.py` : 35 tests (modèles, migration/contrainte de type,
    idempotence, accès, confidentialité, CSRF, parcours, catalogue, pagination,
    SQL, accessibilité).
  - `acces/tests.py`, `acces/tests_ui.py`, `home/tests_navigation.py` : attentes
    du registre des pages, du formulaire Groupes et de la navigation adaptées.
- **Commandes exécutées et résultats obtenus** (venv Windows
  `.\env\Scripts\python.exe`, équivalent du venv du projet) :
  - [x] `manage.py check` : « System check identified no issues (0 silenced). »
  - [x] `manage.py makemigrations --check --dry-run` : « No changes detected ».
  - [x] `manage.py migrate` : migration `paniers.0001_initial` appliquée.
  - [x] `manage.py test paniers` : 35 tests réussis.
  - [x] `manage.py test acces.tests home.tests_navigation` : tests réussis.
  - [x] `manage.py test` (suite complète) : 816 tests réussis.
  - [x] `ruff check .` : « All checks passed! ».
  - [x] `npm run build:css` : CSS reconstruit et `static/css/app.css` mis à jour.
  - [x] `git diff --check` : aucune erreur d'espacement.
- **Limites et vérifications restant à effectuer** :
  - contrôle visuel réel dans un navigateur (bureau/mobile), parcours clavier
    et lecteur d'écran à effectuer après lancement de l'application ;
  - partages, rôles, pointage, scan, exports, import PMB et provenance sont
    hors lot 1 (lots 2 à 15) ; la contrainte de type en base devra être
    remplacée lors de l'ajout des futurs types livrés ;
  - aucun test sur PostgreSQL ni sur un déploiement réel : la base et la CI
    locale portent sur SQLite ;
  - aucun push ni PR n'a été effectué sans accord.
