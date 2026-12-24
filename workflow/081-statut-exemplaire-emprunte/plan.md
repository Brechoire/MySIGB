# 081 — Afficher la situation réelle d'un exemplaire emprunté dans le catalogue

## Demande

La notice `127481` est déjà empruntée (prêt en retard visible sur la fiche
adhérent), mais la fiche notice `/catalogue/127481/` affiche encore
« Empruntable » pour son exemplaire. Corriger l'affichage de la situation des
exemplaires.

## Analyse

- La fiche notice et la liste `/catalogue/exemplaires/` affichent
  `exemplaire.statut.libelle`, issu de `docs_statut` PMB : c'est la catégorie
  du statut (« Empruntable », « Consultable sur place », « Perdu »…), pas la
  disponibilité actuelle.
- Les prêts en cours sont dans `prets.Pret`, relié à l'exemplaire par la
  relation inverse `Exemplaire.pret_en_cours` (`OneToOneField`). Le catalogue
  ne consultait jamais cette relation.
- Cas signalé vérifié en lecture seule dans la base locale : notice `127481`
  (« La Forteresse du Chaudron Noir »), exemplaire PMB `133416` / CB
  `5901206977`, statut PMB « Empruntable », mais `Pret` en cours avec retour
  prévu le `15/10/2026`, soit 70 jours de retard au `24/12/2026`.

## Objectif

- Sur la fiche notice et la liste des exemplaires, afficher « Emprunté » à la
  place du libellé PMB lorsqu'un prêt en cours existe.
- Pour les comptes autorisés à consulter les prêts (`prets_consultation`),
  afficher en plus « Retour prévu le JJ/MM/AAAA » (ou « Échéance inconnue »)
  et, si l'échéance est dépassée, le badge « En retard de N jours » avec le code
  couleur `ParametresRetards`.
- Pour les comptes sans `prets_consultation`, n'afficher que « Emprunté », sans
  date ni retard ni donnée d'adhérent.
- Sans prêt en cours, conserver l'affichage actuel du statut PMB (« Empruntable »
  reste affiché pour un exemplaire libre, ainsi que « Perdu », etc.).
- Aucune nouvelle requête par exemplaire ; aucune migration.

## Todolist

- [x] Créer la branche `081-statut-exemplaire-emprunte`.
- [x] Charger `pret_en_cours` par `select_related` dans `notice_detail` et via
  `RELATIONS_EXEMPLAIRE` dans `exemplaires`.
- [x] Ajouter l'aide `_contexte_situation_exemplaires` (permission
  `prets_consultation` + chargement unique de `ParametresRetards` si un retard
  est affiché).
- [x] Créer le partial `catalogue/partials/statut_exemplaire.html` et l'utiliser
  dans `notice_detail.html` et `exemplaires.html`.
- [x] Ajouter les tests de situation, permissions, données d'emprunteur,
  couleurs et requêtes constantes.
- [x] Mettre à jour `AGENTS.md`, `README.md`, `VERSION`, `package.json` et
  `package-lock.json` (0.23.1), reconstruire `static/css/app.css`.
- [x] Vérifier check, migrations, Ruff, tests complets et rendu du cas réel.

## Fait

- `catalogue/views.py` : `select_related("pret_en_cours")` dans `notice_detail`,
  `"pret_en_cours"` ajouté à `RELATIONS_EXEMPLAIRE` pour `exemplaires` ;
  `_contexte_situation_exemplaires(request, exemplaires)` calcule
  `peut_voir_prets` via `utilisateur_peut_voir_vue(request.user, "prets:index")`
  et ne charge `ParametresRetards.charger()` que si ce droit est accordé et
  qu'au moins un exemplaire affiché est en retard.
- `catalogue/templates/catalogue/partials/statut_exemplaire.html` : si
  `exemplaire.pret_en_cours`, badge « Emprunté » (variante attention, icône
  `retour`), puis si `peut_voir_prets` l'échéance et le badge
  `badge-pret[data-variante="retard"]` avec `couleur_retard` ; sinon reprise du
  rendu du statut PMB (`variante_statut` / `icone_statut`, texte conservé).
- `catalogue/templates/catalogue/notice_detail.html` et
  `catalogue/templates/catalogue/exemplaires.html` : inclusion du partial ; la
  colonne Statut s'affiche aussi si un prêt existe sans statut PMB.
- `catalogue/tests_situation.py` : 12 tests (fiche notice et liste,
  avec/sans `prets_consultation`, prêt à jour, échéance inconnue, retard et
  couleur personnalisée, statut PMB conservé sans prêt, statut absent, absence
  de données d'emprunteur, requêtes constantes avec 1 puis 6 exemplaires).
- Documentation et version `0.23.1` ; `static/css/app.css` reconstruit.

## Vérification

- Fonctionnalités et composants réutilisés : partial
  `catalogue/partials/statut_exemplaire.html`, `partials/icone.html`, classes
  `badge-statut` et `badge-pret`, `prets_ui.couleur_retard`,
  `ParametresRetards.charger()`, `utilisateur_peut_voir_vue`, helpers et vues
  catalogue existants.
- Risques de requêtes N+1 : éliminés par `select_related("pret_en_cours")` dans
  la requête de la fiche notice et dans `RELATIONS_EXEMPLAIRE` pour les lignes
  de la page exemplaires ; aucune requête dans la boucle du partial.
- Nombre de requêtes SQL avant/après (mesuré avec `CaptureQueriesContext`,
  `ParametresRetards` déjà initialisé) :
  - fiche notice, compte avec `prets_consultation` : 11 requêtes avec un prêt en
    retard (10 avant la fonctionnalité, +1 requête fixe pour
    `ParametresRetards`) ; 10 requêtes sans droit Prêts (inchangé) ;
  - liste des exemplaires, compte avec `prets_consultation` : 14 requêtes avec
    un prêt en retard (13 avant, +1 fixe) ; 13 requêtes sans droit Prêts
    (inchangé) ;
  - counts identiques avec 1 et 6 exemplaires sur les deux écrans : aucune
    croissance avec le nombre de lignes. Les budgets des tests existants
    (comptes sans droit Prêts : 10 et 13) restent inchangés.
- Pagination et gestion des volumes : inchangées ; seule la page courante est
  chargée et la relation de prêt est jointe à la requête existante.
- Pertinence des index : aucun filtre ni tri ajouté ; la jointure `pret_en_cours`
  utilise l'index unique de la relation `OneToOneField` (`prets_pret.exemplaire_id`).
- Pertinence du cache : non applicable ; disponibilité et prêts ne sont jamais
  mis en cache (données mouvantes).
- Pertinence d'un rafraîchissement partiel avec HTMX : non applicable, aucun
  comportement dynamique ajouté.
- Accessibilité et navigation clavier : les badges portent toujours un texte
  (« Emprunté », « En retard de N jours »), les icônes décoratives restent
  `aria-hidden` ; la sémantique `dl`/tableau existante est conservée et aucun
  contrôle clavier n'est ajouté. Vérification lecteur d'écran humain non
  réalisée.
- Permissions et confidentialité : « Emprunté » est visible avec l'accès
  catalogue ; l'échéance et le retard ne sont rendus que si
  `prets_consultation` est accordée ; aucune relation `adherent` n'est chargée
  ni affichée, et un test vérifie l'absence du nom, du prénom et du code-barres
  de l'emprunteur dans le HTML.
- Tests ajoutés ou modifiés : `catalogue/tests_situation.py` (12 tests) ;
  tests catalogue existants inchangés et toujours verts.
- Commandes exécutées et résultats obtenus :
  - [x] `manage.py check` : OK.
  - [x] `manage.py makemigrations --check --dry-run` : aucune migration.
  - [x] `ruff check .` : aucune erreur.
  - [x] `manage.py test catalogue.tests_situation` : 12 tests réussis.
  - [x] `manage.py test` : 769 tests réussis.
  - [x] `npm run build:css` : `static/css/app.css` reconstruit.
  - [x] Rendu en lecture seule de `/catalogue/127481/` avec le compte
        superuser local : HTTP 200, « Emprunté », « Retour prévu le 15/10/2026 »,
        « En retard de 70 jours », aucune occurrence de « Empruntable ».
- Limites et vérifications restant à effectuer : contrôle visuel navigateur et
  lecteur d'écran réel non réalisés ; le filtre « Statut » de
  `/catalogue/exemplaires/` continue de filtrer le statut PMB, et les résultats
  de recherche ainsi que les périodiques ne sont pas modifiés.
