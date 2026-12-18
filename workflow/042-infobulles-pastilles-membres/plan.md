# 042 - Infobulles et animation des pastilles de membres

## Demande

Sur `/administration/groupes/`, animer les pastilles de membres au survol et
afficher une infobulle dynamique avec le nom complet du compte.

## Objectif

- Mettre en avant la pastille survolée ou focusée (premier plan,
  agrandissement léger, contraste renforcé, transition douce).
- Afficher au-dessus une infobulle propre au compte : nom complet, identifiant
  `@…` et mention « Inactif » le cas échéant.
- Rester accessible au clavier et au toucher, sans JavaScript supplémentaire.

## Todolist

- [x] Envelopper chaque pastille dans un conteneur dédié et rendre le
      déclencheur focusable (`tabindex="0"`) avec un `aria-label` complet.
- [x] Ajouter le contenu de l'infobulle (nom complet, `@identifiant`, état
      inactif) dans chaque pastille, en texte décoratif masqué aux lecteurs
      d'écran pour éviter les doublons.
- [x] Ajouter les composants CSS `.pastille-membre*` et `.infobulle-pastille` :
      survol/focus, transformation, couleurs, ombre, apparition progressive,
      position dans la carte, `pointer-events: none`.
- [x] Élever la carte au survol/focus pour que l'infobulle passe au-dessus des
      cartes voisines ; garder les pastilles au-dessus du lien étiré de la
      carte.
- [x] Ajouter le test des pastilles et infobulles dans `acces/tests_ui.py`.
- [x] Reconstruire `static/css/app.css`.

## Fait

- Les pastilles de l'aperçu des membres (3 premières) sont focusables et
  affichent leur infobulle au survol ou au focus ; les initiales restent
  visibles, le nom complet et `@identifiant` sont dans l'infobulle, avec
  « Inactif » pour un compte désactivé.
- L'infobulle est positionnée par rapport au conteneur des pastilles, bord
  gauche, largeur maximale `16rem` : elle reste dans la carte et ne déborde
  pas de l'écran sur mobile.
- Les préférences `prefers-reduced-motion` existantes réduisent les
  transitions ; une déclinaison `forced-colors` est prévue pour l'infobulle.
- Aucun changement de vue, modèle, requête ou JavaScript.

## Vérification

- [x] `manage.py check` : aucun problème.
- [x] `manage.py makemigrations --check --dry-run` : aucune migration nécessaire.
- [x] `manage.py test` : 398 tests réussis.
- [x] `ruff check .` : aucune erreur.
- [x] `npm run build:css` : CSS reconstruit et versionné.
- [x] `git diff --check` : aucune erreur.
- [x] Contrôle headless du DOM et du rendu : au focus, la pastille passe en
      premier plan et grossit, l'infobulle est visible et reste dans la carte
      et dans la fenêtre ; capture visuelle vérifiée.
- [ ] Contrôle manuel dans un navigateur avec souris, tactile et lecteur
      d'écran : non réalisé dans cette session.
