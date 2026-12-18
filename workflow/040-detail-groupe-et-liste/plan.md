# 040 - Liste des groupes en cartes et fiche détaillée

## Demande

Améliorer le visuel de la liste des groupes et permettre de cliquer sur un
groupe pour ouvrir une page personnalisée avec ses pages autorisées, ses
membres, etc.

## Objectif

- Remplacer le tableau par des cartes responsives cliquables, cohérentes avec
  le reste de l'interface.
- Créer une fiche de groupe réservée aux superusers, accessible depuis chaque
  carte et depuis le fil d'Ariane.
- Conserver les parcours et contrôles existants : création, modification,
  suppression, permissions étrangères préservées, exclusion du catalogue de
  pages et même contrôle d'accès.

## Todolist

- [x] Ajouter la vue et la route de fiche `acces:groupe_detail`
      (`/administration/groupes/<pk>/`) et déplacer la modification vers
      `/administration/groupes/<pk>/modifier/`.
- [x] Factoriser le chargement des pages autorisées et des membres
      non-superusers (préchargement, tri, regroupement par app) pour la liste,
      la fiche et la suppression.
- [x] Réécrire la liste en grille de cartes cliquables (lien étiré sur la
      carte, actions Modifier/Supprimer au premier plan, anneau de focus),
      avec résumé pages/membres, badges de pages et aperçu de 3 membres.
- [x] Créer `groupe_detail.html` : en-tête, compteurs, actions, pages
      autorisées groupées par app avec descriptions, membres avec nom,
      identifiant, état inactif et lien fiche, états vides et retour liste.
- [x] Ajuster le formulaire et la suppression (fil d'Ariane vers la fiche,
      annulation vers la fiche, redirections création/modification vers la
      fiche, suppression vers la liste).
- [x] Déclarer `acces:groupe_detail` dans la navigation du lien Groupes et
      permissions et dans `VUES_EXCLUES`.
- [x] Mettre à jour et compléter les tests (58 tests dans `acces`), dont la
      liste en cartes, la fiche, les états vides, les contrôles d'accès, les
      nouvelles URL et la navigation active.
- [x] Reconstruire le CSS versionné.

## Fait

- La liste utilise des cartes en une colonne sur mobile et deux colonnes à
  partir de `md`, sans tableau ni JavaScript. Le nom du groupe ouvre la fiche
  par un lien étendu à toute la carte ; Modifier et Supprimer restent
  cliquables séparément.
- La fiche groupe présente les pages autorisées par application, les membres
  (superusers exclus), les compteurs et les actions Modifier / Supprimer /
  Retour à la liste.
- Les vues `groupes`, `groupe_detail` et `groupe_supprimer` partagent le même
  chargement préchargé ; la fiche et la suppression sont réservées aux
  superusers.
- Contrôle visuel effectué sur des captures générées localement (liste en
  deux colonnes et fiche à 1440 px) avec des données de démonstration
  temporaires supprimées ensuite.
- Correctif d'ergonomie : le bloc d'actions du pied de carte ne recouvre plus
  le lien étiré de la carte ; « Ouvrir la fiche » est devenu un vrai lien
  explicite et seuls les liens Modifier/Supprimer sont au-dessus du lien
  étiré. Les zones titre, corps et « Ouvrir la fiche » ouvrent tous la fiche
  (vérifié par accroche DOM dans un navigateur headless).

## Vérification

- [x] `manage.py check` : aucun problème.
- [x] `manage.py makemigrations --check --dry-run` : aucune migration nécessaire.
- [x] `manage.py test` : 393 tests réussis.
- [x] `ruff check .` : aucune erreur.
- [x] `npm run build:css` : CSS reconstruit et versionné.
- [x] `git diff --check` : aucune erreur.
- [ ] Contrôle lecteur d'écran et test clavier manuel : non réalisés dans
      cette session ; la structure (titres, liens, focus, textes masqués) est
      couverte par les tests et le contrôle visuel.
