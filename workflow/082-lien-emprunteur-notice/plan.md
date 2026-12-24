# 082 — Lien vers la fiche de l'emprunteur depuis « Emprunté »

## Demande

Depuis la fiche notice (et la liste des exemplaires), pouvoir cliquer sur le
libellé « Emprunté » d'un exemplaire en prêt pour ouvrir la fiche de la
personne qui l'a emprunté, en veillant à l'optimisation des requêtes.

## Analyse

- Le partial `catalogue/partials/statut_exemplaire.html` affiche « Emprunté »
  lorsque `exemplaire.pret_en_cours` existe ; le prêt est déjà chargé par
  `select_related("pret_en_cours")` sur la fiche notice et les lignes de la
  page exemplaires.
- `Pret` porte déjà `legacy_idempr` et `adherent_id` (FK nullable) : le lien
  peut être construit sans charger la relation `adherent` ni ses données
  personnelles.
- La fiche adhérent `/adherents/<empr_id>/` exige `adherents_lecteurs` ; la
  page des prêts d'un adhérent `/prets/adherents/<empr_id>/` exige
  `prets_consultation`. Les données de prêt ne doivent pas être exposées aux
  comptes sans `prets_consultation`.

## Objectif

- Lorsque `peut_voir_prets` est vrai et que le prêt a un adhérent associé
  (`adherent_id` non nul), le libellé « Emprunté » devient un lien :
  - vers `adherents:detail` avec `?next=<page d'origine>` si le compte a aussi
    `adherents_lecteurs` ;
  - sinon vers `prets:adherent` (`prets_consultation` requis).
- Sans `prets_consultation` ou sans adhérent associé : « Emprunté » reste un
  simple texte, sans lien.
- Aucune requête supplémentaire : pas de `select_related("...__adherent")`,
  uniquement lecture de `legacy_idempr` / `adherent_id` du `Pret` déjà chargé.
- Le lien « Retour » de la fiche adhérent s'adapte à la page d'origine
  (`Retour à la notice` / `Retour aux exemplaires` / `Retour au catalogue`).

## Todolist

- [x] Ajouter `peut_voir_fiche_adherent` dans
  `_contexte_situation_exemplaires` (calculé une fois par page).
- [x] Transformer « Emprunté » en lien conditionnel dans
  `catalogue/partials/statut_exemplaire.html` avec contexte accessible
  (`sr-only`) et conservation de la page d'origine via `next`.
- [x] Adapter le libellé de retour de la fiche adhérent selon `next`.
- [x] Ajouter/mettre à jour les tests : lien direct avec les deux droits,
  repli `prets:adherent`, absence de lien sans droit Prêts ou sans adhérent,
  absence de données nominatives, libellé de retour, requêtes constantes avec
  liens.
- [x] Mettre à jour `AGENTS.md`, `README.md`, `VERSION`, `package.json`,
  `package-lock.json` (0.24.0) et ce plan.

## Fait

- `catalogue/views.py` : `_contexte_situation_exemplaires` expose
  `peut_voir_fiche_adherent = peut_voir_prets and
  utilisateur_peut_voir_vue(request.user, "adherents:detail")`.
- `catalogue/templates/catalogue/partials/statut_exemplaire.html` : lien
  `adherents:detail` avec `next={{ request.get_full_path|urlencode }}` si les
  deux droits existent, sinon lien `prets:adherent`, sinon texte. Ajout d'un
  texte `sr-only` de contexte (« voir la fiche de l’adhérent » / « voir les
  prêts de l’adhérent »).
- `adherents/views.py` + `adherents/templates/adherents/detail.html` :
  `_libelle_retour(retour_url)` et `retour_libelle` pour afficher « Retour à la
  notice », « Retour aux exemplaires » ou « Retour au catalogue » quand la
  fiche est ouverte depuis le catalogue.
- `catalogue/tests_situation.py` : 15 tests (dont lien direct
  `/adherents/6762/?next=/catalogue/127481/`, repli `/prets/adherents/6762/`,
  absence de lien sans droit Prêts ou sans adhérent, `Retour à la notice`,
  requêtes constantes avec liens rendus).

## Vérification

- Fonctionnalités et composants réutilisés : `pret_en_cours` déjà chargé,
  `utilisateur_peut_voir_vue`, partial `statut_exemplaire.html`, vues et
  templates `prets:adherent` / `adherents:detail`, helper `url_retour_sure`.
- Risques de requêtes N+1 : aucun nouvel accès à la relation `adherent` ;
  `legacy_idempr` et `adherent_id` sont des colonnes de `Pret` déjà chargées
  avec `pret_en_cours`. La permission `adherents:detail` est vérifiée une fois
  par page dans `_contexte_situation_exemplaires`.
- Nombre de requêtes SQL avant/après (mesuré avec `CaptureQueriesContext`,
  `ParametresRetards` déjà initialisé) :
  - fiche notice : 11 requêtes avec `prets_consultation` (11 avec les deux
    droits et liens vers la fiche), 10 sans droit Prêts ; identique avec 1 ou 6
    exemplaires ;
  - liste des exemplaires : 14 requêtes avec `prets_consultation` (14 avec les
    deux droits et liens), 13 sans droit Prêts ; identique avec 1 ou 6
    exemplaires. Aucune requête supplémentaire par rapport à la version sans
    lien.
- Pagination et gestion des volumes : inchangées.
- Pertinence des index : aucune nouvelle requête ni jointure ; pas d'index
  ajouté.
- Pertinence du cache : non applicable (prêts et permissions non mis en cache
  au-delà de la requête).
- Pertinence d'un rafraîchissement partiel avec HTMX : non applicable.
- Accessibilité et navigation clavier : lien souligné par défaut, zone
  cliquable `min-h-6`, texte visible « Emprunté » complété par un texte
  `sr-only` ; le nom accessible contient le libellé visible. Le lien « Retour »
  de la fiche adhérent est contextualisé.
- Permissions et confidentialité : aucun lien ni identifiant d'adhérent dans
  le HTML sans `prets_consultation` ; le lien direct vers la fiche n'est rendu
  qu'avec `adherents_lecteurs` ; aucun nom, prénom, code-barres ni coordonnée
  d'adhérent n'est chargé ou affiché dans le catalogue (test dédié).
- Tests ajoutés ou modifiés : `catalogue/tests_situation.py` (15 tests).
- Commandes exécutées et résultats obtenus :
  - [x] `manage.py test catalogue.tests_situation adherents` : 87 tests
        réussis.
  - [x] `ruff check catalogue adherents` : aucune erreur.
  - [x] `manage.py check` : OK.
  - [x] `manage.py makemigrations --check --dry-run` : aucune migration.
  - [x] `ruff check .` : aucune erreur.
  - [x] `npm run build:css` : `static/css/app.css` reconstruit.
  - [x] `manage.py test` : 772 tests réussis (état 082, avant le retrait de la
        légende de la fiche adhérent de la demande 083).
  - [x] Rendu en lecture seule de `/catalogue/127481/` : HTTP 200, lien
        `/adherents/6762/?next=/catalogue/127481/`, « Emprunté » présent.
- Limites et vérifications restant à effectuer : contrôle visuel navigateur et
  lecteur d'écran humain non réalisés ; le repli `/prets/adherents/<id>/`
  conserve son retour actuel (fiche adhérent ou liste des prêts) sans `next`.
