# 076 — Visuel enrichi des cinq derniers prêts archivés

## Demande

Sur la fiche d'un adhérent, le visuel de l'historique des cinq derniers livres
est trop simple. Le rendre plus travaillé et ajouter des informations
supplémentaires, par exemple la cote et la localisation de l'exemplaire prêté.

## Objectif

- Présenter chaque prêt archivé sous forme de fiche lisible plutôt qu'une
  simple ligne titre + dates.
- Afficher la cote, la localisation (site de l'exemplaire) et le code-barres
  de l'exemplaire lorsqu'ils sont connus, avec des valeurs de repli sinon.
- Afficher les dates sous forme de période, la durée du prêt et les
  prolongations éventuelles.
- Précharger le site de l'exemplaire dans `prets.services.historique_adherent`
  pour éviter les requêtes supplémentaires.

## Todolist

- [x] Ajouter `exemplaire__site` au `select_related` de `historique_adherent`.
- [x] Refondre la liste `derniers_prets` dans
      `adherents/templates/adherents/detail.html` : cartes avec icône, titre,
      cote, localisation, exemplaire, période, durée et prolongations.
- [x] Compléter les tests `adherents/tests.py` avec un prêt archivé localisé
      (cote, site, code-barres, durée, prolongations).
- [x] Mettre à jour `AGENTS.md`, `README.md`, `VERSION`, `package.json`,
      `package-lock.json` (0.20.0) et ce plan.
- [x] Vérifier check, migrations, Ruff, tests complets et build CSS.

## Fait

- `prets/services.py` : `historique_adherent` sélectionne aussi
  `exemplaire__site`.
- `adherents/templates/adherents/detail.html` : chaque prêt archivé est une
  carte `rounded-lg` avec icône livre, titre, métadonnées `Cote`,
  `Localisation`, `Exemplaire` (code-barres), période avec icône horloge,
  durée en jours et prolongations ; la mention « Cote et localisation de
  l’exemplaire emprunté. Les cinq prêts archivés les plus récents. » précise
  le contenu.
- Tests `adherents/tests.py` :
  `test_fiche_historique_affiche_cote_localisation_et_duree` vérifie cote,
  site, code-barres, durée et prolongations.

## Vérification

- [x] `manage.py check` : aucun problème.
- [x] `makemigrations --check --dry-run` : aucune migration manquante.
- [x] `ruff check .` : aucune erreur.
- [x] `npm run build:css` : `static/css/app.css` reconstruit.
- [x] `manage.py test` : 732 tests réussis, dont 72 dans `adherents`.
- [ ] Non vérifié : rendu visuel manuel dans un navigateur réel.
