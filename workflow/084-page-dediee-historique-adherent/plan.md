# 084 — Page dédiée à l'historique des prêts d'un adhérent

## Demande

Sur la fiche d'un lecteur, la section Historique n'affiche que les cinq
derniers prêts archivés et ne permet pas d'accéder à une page dédiée à
l'historique complet avec pagination. Ajouter un bouton vers cette page et
garantir l'affichage des prêts les plus récents en premier.

## Analyse

- La fiche `/adherents/<empr_id>/` affiche `derniers_prets = historique[:5]`
  (tri `date_debut` décroissante, puis `legacy_arc_id` décroissant), déjà
  limité à cinq cartes.
- La page `/prets/adherents/<empr_id>/` (`prets:adherent`) mélange prêts en
  cours et historique paginé ; aucun écran n'est consacré uniquement à
  l'historique archivé.
- `historique_adherent(adherent)` précharge déjà les relations utiles
  (`notice`, `bulletin__notice`, `exemplaire__notice`,
  `exemplaire__bulletin__notice`, `exemplaire__site`) et fournit un ordre
  déterministe ; la pagination commune `partials/pagination.html` est
  disponible.
- Le coût d'une page dédiée est maîtrisé : 1 requête adhérent, 1 comptage,
  1 requête de page et les relations préchargées, sans chargement des prêts en
  cours ni des paramètres de retards.

## Objectif

- Ajouter la route `/prets/adherents/<empr_id>/historique/`
  (`prets:historique`), déclarée dans la page accordable `prets_consultation`
  (même droit que les autres pages Prêts) et rattachée à la sidebar « Prêts en
  cours » / module Circulation.
- Page dédiée `prets/historique.html` : identité minimale de l'adhérent,
  nombre total de prêts archivés, cartes `carte_pret_archive.html` triées du
  plus récent au plus ancien, pagination par 20 (`PAR_PAGE`) si nécessaire,
  état vide, retour vers la fiche adhérent si le compte a
  `adherents_lecteurs` (sinon vers les prêts en cours), sans coordonnées
  personnelles.
- Sur la fiche adhérent, ajouter le bouton « Voir tout l’historique » dans la
  section Historique (si au moins un prêt archivé) ; renommer le bouton
  existant du bandeau Prêts en « Voir les prêts » pour distinguer les deux
  pages.

## Todolist

- [x] Créer la branche `084-page-dediee-historique-adherent`.
- [x] Ajouter `prets.views.historique`, la route `prets:historique`, la
  déclaration dans `prets/acces_pages.py` et la navigation.
- [x] Créer `prets/templates/prets/historique.html` avec pagination.
- [x] Ajouter le bouton « Voir tout l’historique » sur la fiche adhérent.
- [x] Ajouter/mettre à jour les tests (droits, pagination, tri, état vide,
  requêtes constantes, 404, navigation, lien fiche).
- [x] Mettre à jour `AGENTS.md`, `README.md`, `VERSION`, `package.json`,
  `package-lock.json` (0.25.0) et ce plan.
- [ ] Exécuter les vérifications complètes.

## Fait

- `prets/views.py` : helper `_adherent_et_retour` partagé, nouvelle vue
  `historique` (Paginator sur `historique_adherent`, `PAR_PAGE = 20`).
- `prets/urls.py` : route `adherents/<int:empr_id>/historique/` nommée
  `historique`.
- `prets/acces_pages.py` : `prets:historique` ajouté aux vues de
  `prets_consultation`.
- `app/navigation.py` : `prets:historique` associé au lien sidebar « Prêts en
  cours ».
- `prets/templates/prets/historique.html` : page dédiée (en-tête adhérent,
  total, cartes, pagination commune, état vide).
- `adherents/templates/adherents/detail.html` : bouton « Voir tout
  l’historique » vers `prets:historique` ; bouton « Voir les prêts » vers
  `prets:adherent`.
- Tests : `prets/tests.py` (5 nouveaux tests), `adherents/tests.py`,
  `acces/tests.py`.

## Vérification

- Fonctionnalités et composants réutilisés : `historique_adherent`,
  `carte_pret_archive.html`, `partials/pagination.html`,
  `pages_pagination`, `_client`/`_adherent_et_retour`, navigation et registre
  d'accès existants.
- Risques de requêtes N+1 : aucun ; relations chargées par `select_related`
  dans `historique_adherent`, aucune requête dans la boucle des cartes.
- Nombre de requêtes SQL avant/après : nouvelle page mesurée avec
  `CaptureQueriesContext` ; nombre constant avec 22 puis 42 prêts archivés
  (test `test_page_historique_adherent_requetes_constantes`).
- Pagination et gestion des volumes : 20 cartes par page (constante
  `PAR_PAGE`), `?page=` borné par `Paginator.get_page`, comptage unique via le
  paginateur, état vide géré.
- Pertinence des index : requête filtrée sur `adherent_id` (relation FK) et
  triée sur `date_debut` / `legacy_arc_id` (index existants de `PretArchive`).
- Pertinence du cache : non applicable ; l'historique est affiché à jour et
  la vue est `@never_cache`.
- Pertinence d'un rafraîchissement partiel avec HTMX : non applicable ; la
  pagination classique par liens GET est conservée.
- Accessibilité et navigation clavier : fil d'Ariane, titres hiérarchisés,
  liste avec `aria-label` descriptive, pagination commune avec
  `aria-current`, liens et boutons focusables ; aucun test lecteur d'écran
  humain réalisé.
- Permissions et confidentialité : page couverte par `prets_consultation`
  (anonyme 302, sans droit 403) ; aucune donnée de coordonnées affichée ;
  retour vers la fiche uniquement si `adherents_lecteurs` est accordé.
- Tests ajoutés ou modifiés : `prets/tests.py` (pagination/tri, droit fiche,
  état vide, requêtes constantes, 404), `adherents/tests.py` (bouton fiche),
  `acces/tests.py` (déclaration de `prets:historique`).
- Commandes exécutées et résultats obtenus :
  - [x] `manage.py test acces prets adherents` : 195 tests réussis.
  - [x] `ruff check .` : aucune erreur.
  - [x] `manage.py check` : OK.
  - [x] `manage.py makemigrations --check --dry-run` : aucune migration.
  - [x] `npm run build:css` : exécuté, aucun changement CSS à versionner.
  - [x] Rendu réel de `/prets/adherents/6762/historique/` : HTTP 200,
        pagination « Page 1 sur 4 » pour 74 prêts archivés, bouton
        `/prets/adherents/6762/historique/` présent sur la fiche.
  - [x] `manage.py test` : 778 tests réussis.
- Limites et vérifications restant à effectuer : contrôle visuel navigateur et
  lecteur d'écran humain non réalisés ; les cinq cartes de la fiche adhérent
  restent un aperçu, le détail complet étant sur la page dédiée.
