# 073 — Liste des retards affichée uniquement sur recherche

## Demande

Sur `http://127.0.0.1:8000/prets/retards/`, ne pas afficher directement la
liste des prêts en retard : il faut au moins valider la recherche pour
l'obtenir.

## Objectif

- À l'ouverture de `/prets/retards/` sans paramètre de recherche, présenter le
  formulaire et un panneau « Commencez par une recherche » à la place de la
  liste ; les indicateurs de tête restent affichés sur le périmètre du compte.
- Afficher la liste après validation du formulaire de recherche, y compris
  avec des critères vides (le navigateur envoie alors au moins `q=`), ou
  lorsqu'un critère ou un tri figure dans l'URL (`q`, `site`, `statut`, `tri`,
  `sens`).
- Conserver la recherche, les filtres, la localisation imposée, les tris, la
  pagination et le comportement existant de `/prets/` (prêts en cours).

## Todolist

- [x] Ajouter `prets.services.recherche_demandee` et les paramètres reconnus.
- [x] Adapter `prets.views._liste_prets` : pas de pagination ni de requête de
      liste sans recherche sur les retards ; indicateurs via
      `statistiques_retards(site_id=...)` ; contexte `recherche_effectuee`.
- [x] Adapter `prets/templates/prets/liste.html` : panneau de démarrage sans
      recherche sur les retards, liste et tri inchangés après recherche.
- [x] Mettre à jour les tests `prets/tests.py` et ajouter le test de liste
      masquée sans recherche, du lien de tri conservant `q=`, et des cas
      localisation imposée / superuser.
- [x] Mettre à jour `AGENTS.md`, `README.md`, `VERSION`, `package.json`,
      `package-lock.json` (0.17.0) et ce plan.
- [x] Vérifier check, migrations, Ruff, suite complète et build CSS.

## Fait

- `prets/services.py` : `PARAMS_RECHERCHE_RETARDS = ("q", "site", "statut",
  "tri", "sens")` et `recherche_demandee(request)` (présence d'un paramètre de
  recherche ou de tri dans l'URL).
- `prets/views.py` : pour `retards`, quand aucune recherche n'est demandée,
  `page=None`, aucun chargement de la liste et indicateurs calculés par
  `statistiques_retards(site_id=site_impose_id)` ; après recherche,
  comportement existant (`filtrer_prets`, `chiffres_retards`, pagination).
- `prets/templates/prets/liste.html` : section résultats conditionnée par
  `not mode_retard or recherche_effectuee` ; panneau accessible « Commencez
  par une recherche » reprenant les styles de `/adherents/`, adapté aux
  retards et à la localisation imposée.
- Tests : `test_retards_sans_recherche_liste_masquee` (liste absente, panneau
  affiché, indicateurs globaux conservés, recherche vide `q=` affichant la
  liste et lien de tri conservant `q`), mise à jour des tests retards pour
  simuler la validation de recherche.

## Vérification

- [x] `manage.py check` : aucun problème.
- [x] `makemigrations --check --dry-run` : aucune migration manquante.
- [x] `ruff check .` : aucune erreur.
- [x] `npm run build:css` : `static/css/app.css` reconstruit sans diff (0.17.0).
- [x] `manage.py test` : 729 tests réussis, dont 55 dans `prets`.
- [ ] Non vérifié : test manuel dans un navigateur réel (le comportement
      formulaire/lien de tri est couvert par les tests Django).
