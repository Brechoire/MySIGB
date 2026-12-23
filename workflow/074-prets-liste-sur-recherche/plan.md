# 074 — Liste des prêts en cours affichée uniquement sur recherche

## Demande

Sur `http://127.0.0.1:8000/prets/`, ne pas afficher directement tous les
prêts/notices par défaut : il faut faire une recherche pour afficher les
résultats, afin d'éviter de charger toutes les notices d'un coup.

## Objectif

- Étendre aux prêts en cours le comportement déjà appliqué aux retards :
  à l'ouverture de `/prets/` sans paramètre de recherche, présenter le
  formulaire, les compteurs et le panneau « Commencez par une recherche »
  à la place de la liste.
- Afficher la liste après validation du formulaire de recherche (même avec
  des critères vides, le navigateur envoyant au moins `q=`) ou lorsqu'un
  critère ou un tri figure dans l'URL (`q`, `site`, `statut`, `tri`, `sens`).
- Conserver les compteurs globaux, les filtres statut/localisation, les tris,
  la pagination et la localisation imposée des retards.

## Todolist

- [x] Généraliser `prets.services.recherche_demandee` aux deux listes de
      prêts (`PARAMS_RECHERCHE_PRETS`).
- [x] Adapter `prets.views._liste_prets` : `recherche_effectuee` requis pour
      `/prets/` comme pour `/prets/retards/`.
- [x] Adapter `prets/templates/prets/liste.html` : panneau de démarrage et
      textes adaptés aux prêts en cours.
- [x] Mettre à jour les tests `prets/tests.py` : nouveau test de liste masquée
      sans recherche sur `/prets/`, lien de tri conservant `q=`, pagination et
      tests existants simulant la validation de recherche.
- [x] Mettre à jour `AGENTS.md`, `README.md`, `VERSION`, `package.json`,
      `package-lock.json` (0.18.0) et ce plan.
- [x] Vérifier check, migrations, Ruff, tests complets et build CSS.

## Fait

- `prets/services.py` : `PARAMS_RECHERCHE_PRETS = ("q", "site", "statut",
  "tri", "sens")` ; `recherche_demandee(request)` vérifie la présence d'un
  paramètre de recherche ou de tri, pour `/prets/` et `/prets/retards/`.
- `prets/views.py` : `recherche_effectuee = recherche_demandee(request)` pour
  les deux modes ; sans recherche, `page=None` et aucune requête de liste
  (les compteurs `/prets/` restent calculés, les indicateurs retards utilisent
  `statistiques_retards(site_id=...)`).
- `prets/templates/prets/liste.html` : section résultats conditionnée par
  `recherche_effectuee`, panneau « Commencez par une recherche » avec textes
  adaptés au mode (prêts en cours ou retards) et à la localisation imposée.
- Tests : `test_index_sans_recherche_liste_masquee` (page absente, compteurs
  conservés, panneau affiché, recherche vide `q=` affichant la liste et lien
  de tri conservant `q`), pagination et test N+1 sur recherche explicite.

## Vérification

- [x] `manage.py check` : aucun problème.
- [x] `makemigrations --check --dry-run` : aucune migration manquante.
- [x] `ruff check .` : aucune erreur.
- [x] `npm run build:css` : `static/css/app.css` reconstruit sans diff.
- [x] `manage.py test` : 730 tests réussis, dont 56 dans `prets`.
- [ ] Non vérifié : test manuel dans un navigateur réel.
