# 075 — Pourcentage de prêts en retard dans les statistiques

## Demande

Sur `/prets/`, à côté des statistiques « Prêts en cours » et « Dont en
retard », afficher le pourcentage de prêts en retard par rapport aux prêts en
cours.

## Objectif

- Calculer le taux de retard global (`en_retard / total * 100`, arrondi au
  dixième, `0` si aucun prêt en cours) dans `prets.services.compteurs_prets`.
- Afficher une troisième carte « Taux de retard » à côté des deux compteurs
  existants, avec un séparateur décimal français et sans décimale inutile
  (`25 %`, `33,3 %`).

## Todolist

- [x] Ajouter `taux_retard` au dictionnaire renvoyé par `compteurs_prets`.
- [x] Ajouter la carte « Taux de retard » dans
      `prets/templates/prets/liste.html` (grille à trois colonnes sur écran
      large).
- [x] Mettre à jour les tests des compteurs et ajouter les cas 25 %, 33,3 %
      et 0 %.
- [x] Mettre à jour `AGENTS.md`, `README.md`, `VERSION`, `package.json`,
      `package-lock.json` (0.19.0) et ce plan.
- [x] Vérifier check, migrations, Ruff, tests complets et build CSS.

## Fait

- `prets/services.py` : `compteurs_prets` calcule `total`, `en_retard` et
  `taux_retard` (`round(en_retard * 100 / total, 1)` ou `0.0` si total nul).
- `prets/templates/prets/liste.html` : troisième carte `Taux de retard`
  affichée avec `floatformat:"-1"` (virgule française, décimales supprimées
  lorsqu'elles sont nulles), couleur rouge si des retards existent.
- Tests `prets/tests.py` : compteurs mis à jour ; nouveau test
  `test_taux_retard_affiche_dans_les_compteurs` (25 %, puis 33,3 % après
  suppression d'un prêt à jour) ; cas page vide 0 %.

## Vérification

- [x] `manage.py check` : aucun problème.
- [x] `makemigrations --check --dry-run` : aucune migration manquante.
- [x] `ruff check .` : aucune erreur.
- [x] `npm run build:css` : `static/css/app.css` reconstruit.
- [x] `manage.py test` : 731 tests réussis, dont 57 dans `prets`.
- [ ] Non vérifié : test manuel dans un navigateur réel.
