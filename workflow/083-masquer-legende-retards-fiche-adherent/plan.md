# 083 — Masquer la légende du code couleur des retards sur la fiche adhérent

## Demande

Sur la fiche d'un lecteur (`/adherents/<id>/`), supprimer le bloc « Code
couleur des retards » affiché au-dessus du tableau des prêts en cours.

## Analyse

- `prets/partials/table_prets.html` inclut `prets/partials/legende_retards.html`
  en tête de tableau lorsque `parametres_retards.code_couleur_actif` et
  `afficher_legende` sont actifs.
- La fiche adhérent (`adherents/templates/adherents/detail.html`) et la page
  des prêts de l'adhérent (`prets/templates/prets/adherent.html`) incluent ce
  partial avec `masquer_adherent=True` ; la légende n'était pas distinguable
  d'une page à l'autre.
- Les badges de retard de la fiche ont toujours besoin de
  `parametres_retards` pour `couleur_retard` : il ne faut pas retirer les
  paramètres du contexte, seulement la légende.

## Objectif

- Ajouter un paramètre d'inclusion `masquer_legende` au partial
  `table_prets.html`, utilisé uniquement par la fiche adhérent.
- Conserver la légende sur `/prets/`, `/prets/retards/` et
  `/prets/adherents/<id>/` ; conserver les couleurs des badges sur la fiche
  adhérent.

## Todolist

- [x] Ajouter `not masquer_legende` à la condition d'affichage de la légende
  dans `prets/partials/table_prets.html`.
- [x] Passer `masquer_legende=True` à l'inclusion dans
  `adherents/templates/adherents/detail.html`.
- [x] Ajouter un test vérifiant l'absence de la légende et la présence du badge
  coloré sur la fiche adhérent.
- [x] Mettre à jour `AGENTS.md`, `README.md`, `VERSION`, `package.json`,
  `package-lock.json` (0.24.1) et ce plan.
- [ ] Exécuter les vérifications complètes (check, migrations, Ruff, tests,
  build CSS).

## Fait

- `prets/templates/prets/partials/table_prets.html` : condition de légende
  `not masquer_legende and ...`.
- `adherents/templates/adherents/detail.html` : inclusion avec
  `masquer_legende=True`.
- `adherents/tests.py` : test `test_fiche_sans_legende_code_couleur_retards`
  (badge « En retard de 2 jours » avec `data-couleur="jaune"`, absence de
  « Code couleur des retards » et de « niveau 1 »).

## Vérification

- Fonctionnalités et composants réutilisés : `table_prets.html`,
  `legende_retards.html`, `ParametresRetards`, filtre `couleur_retard`.
- Risques de requêtes N+1 : aucun changement de requête, seul un paramètre de
  gabarit est ajouté.
- Nombre de requêtes SQL avant/après : identique (aucune requête ajoutée ni
  retirée ; le budget SQL de la fiche adhérent reste inchangé).
- Pagination et gestion des volumes : non applicable.
- Pertinence des index : non applicable.
- Pertinence du cache : non applicable.
- Pertinence d'un rafraîchissement partiel avec HTMX : non applicable.
- Accessibilité et navigation clavier : la légende décorative est retirée de la
  fiche ; le texte « En retard de N jours » et l'icône restent présents sur les
  badges, la couleur n'est jamais le seul indicateur. Aucun changement clavier.
- Permissions et confidentialité : inchangées ; la légende n'est rendue que si
  le compte voit déjà la section Prêts.
- Tests ajoutés ou modifiés : `adherents/tests.py`
  (`test_fiche_sans_legende_code_couleur_retards`).
- Commandes exécutées et résultats obtenus :
  - [x] `manage.py test adherents prets` : 131 tests réussis.
  - [x] `manage.py check` : OK.
  - [x] `manage.py makemigrations --check --dry-run` : aucune migration.
  - [x] `ruff check .` : aucune erreur.
  - [x] `npm run build:css` : `static/css/app.css` reconstruit.
  - [x] `manage.py test` : 773 tests réussis.
- Limites et vérifications restant à effectuer : contrôle visuel navigateur non
  réalisé ; la légende reste volontairement présente sur `/prets/`,
  `/prets/retards/` et `/prets/adherents/<id>/`.
