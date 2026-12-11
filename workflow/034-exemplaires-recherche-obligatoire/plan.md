# 034 - Exemplaires : recherche ou filtre obligatoire

## Demande

Comme pour les notices (`/catalogue/`), la page `/catalogue/exemplaires/` ne doit plus
afficher tous les exemplaires dès son ouverture. Les résultats doivent nécessiter une
action de recherche.

Choix retenu avec l'utilisateur : les résultats s'affichent si un terme `q` est saisi ou si
au moins un filtre (site, section, type de document, statut) est appliqué. Un simple
changement de tri ne déclenche rien. Les filtres restent visibles sans recherche, pour
permettre de parcourir les exemplaires par site ou section.

## Objectif

- Ne plus exécuter la requête sur `Exemplaire` à l'ouverture de la page.
- Afficher un état « Commencez par une recherche » sans tableau.
- Conserver la recherche (code-barres/cote) et les filtres comme déclencheurs.
- Ignorer le tri seul et les filtres invalides comme déclencheurs.
- Conserver la pagination, les libellés et l'accessibilité existants.

## Todolist

- [x] Conditionner la requête et la pagination des exemplaires à `q` ou un filtre actif.
- [x] Adapter le gabarit : état de démarrage, en-tête et formulaire de filtres visibles.
- [x] Mettre à jour les tests existants qui supposaient un chargement direct.
- [x] Ajouter des tests de garde (aucune requête, tri seul sans résultat).
- [x] Vérifier `check`, migrations, tests, Ruff et rebuild CSS.

## Fait

### Vue `exemplaires`

- `catalogue/views.py` : `nb_filtres_actifs` est calculé avant la requête et
  `requete_lancee = bool(q) or nb_filtres_actifs > 0`.
- La requête `Exemplaire` (filtres, tri, pagination) n'est exécutée que si
  `requete_lancee` est vrai ; sinon `page` reste `None`.
- Les filtres invalides ne comptent pas comme actifs ; le tri seul non plus.
- Aucune migration : seuls la vue, le gabarit et les tests changent.

### Gabarit `exemplaires.html`

- Le formulaire de recherche et le formulaire de filtres/tri restent visibles en
  permanence.
- En-tête conditionnel : « Résultats pour “q” », « Exemplaires filtrés » (filtre sans
  terme) ou « Rechercher un exemplaire ».
- Sans critère : carte « Commencez par une recherche » à la place du tableau, sans
  requête sur les exemplaires.
- Avec critère et zéro résultat : carte « Aucun exemplaire ne correspond à ces
  critères » et lien de réinitialisation.
- Le test de présence utilise `page is not None` : un `Page` Django vide est faux
  (`__len__ == 0`) et aurait masqué l'état « aucun résultat ».

### Tests

- `catalogue/tests.py` : nouveau test de garde sans recherche ni filtre (aucune
  requête `catalogue_exemplaire`, pas de tableau, message de démarrage).
- `catalogue/tests_ui.py` : les tests de tri, d'icônes et d'infobulles fournissent
  désormais un terme `q` ; ajout d'un test « tri seul sans résultat ».
- `test_filtre_invalide_ignore` vérifie qu'un filtre invalide est ignoré quand une
  recherche est lancée.

## Vérification

- `./env/Scripts/python.exe manage.py test catalogue` : 72 tests OK.
- `./env/Scripts/python.exe manage.py test` : 278 tests OK.
- `./env/Scripts/python.exe manage.py check` : 0 problème.
- `./env/Scripts/python.exe manage.py makemigrations --check --dry-run` : aucune
  migration.
- `ruff check .` : « All checks passed! ».
- `npm run build:css` : OK, CSS inchangé (aucun nouvel utilitaire).
- Pas de bump de `VERSION` : changement de comportement local, pas une release.

