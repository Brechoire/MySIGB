# 043 - Corrections de l'audit accessibilité et responsive des groupes

## Demande

Corriger les constats du rapport d'audit accessibilité et responsive des pages
`/administration/groupes/`, `/administration/groupes/1/` et
`/administration/groupes/1/modifier/`.

## Objectif

- Rendre les pastilles de membres exploitables par les lecteurs d'écran.
- Rendre l'infobulle conforme au contenu au survol/focus (fermable, survolable,
  persistante) et lisible sans masquer durablement le contenu.
- Corriger les contrastes non textuels des cases à cocher et du bouton-lien
  Supprimer.
- Supprimer la coupure des titres de la fiche et le tassement des cartes à
  1024 px.
- Améliorer le focus après erreur de formulaire et l'en-tête sur mobile.

## Todolist

- [x] Donner un rôle `img` aux pastilles focusables et conserver leur
      `aria-label` complet (nom, identifiant, état inactif).
- [x] Ajouter `static/js/pastilles-membres.js` : fermeture de l'infobulle avec
      `Échap` sans déplacer le focus, réouverture au focus ou au survol suivant.
- [x] Rendre l'infobulle survolable (pont invisible entre la pastille et
      l'infobulle, largeur minimale) et ajouter l'état CSS `infobulle-fermee`.
- [x] Passer les bordures des cases à cocher à `border-gray-500` et celle du
      bouton-lien Supprimer à `border-red-700`.
- [x] Passer l'en-tête de la fiche en colonne sous `xl`, empiler l'icône sous
      `sm`, et passer la grille des cartes à une colonne entre `lg` et `xl`.
- [x] Ajouter `static/js/focus-erreur.js` sur le formulaire pour focaliser le
      premier champ `aria-invalid="true"` après une erreur serveur.
- [x] Rendre l'en-tête non collant sous `md` (collant à partir de `md`).
- [x] Mettre à jour les tests d'interface et reconstruire le CSS.
- [x] Rejouer les vérifications navigateur (axe, ARIA, clavier, infobulle,
      contrastes, erreurs, responsive).

## Fait

- Pastilles : `role="img"` + `tabindex="0"` + `aria-label` ; l'arbre
  d'accessibilité expose désormais les trois comptes, axe ne signale plus
  `aria-prohibited-attr`.
- Infobulle : `Échap` la masque (focus conservé), le pointeur peut entrer dans
  l'infobulle sans la fermer, elle réapparaît au focus/survol suivant. Le pont
  invisible et la largeur minimale garantissent l'atteinte depuis les trois
  pastilles.
- Contrastes : cases à cocher **4,84:1** (contre 2,60:1) ; bordure du
  bouton-lien Supprimer **6,42:1** (contre 1,92:1).
- Responsive : titre « Médiathèque » sur une ligne de 320 à 1440 px ; fiche en
  colonne à 1024 px ; liste en une colonne à 1024 px ; aucun débordement
  horizontal de 320 à 1920 px.
- Formulaire : après validation invalide, le focus est placé sur `#id_nom`
  (`aria-invalid="true"`), erreur annoncée par `role="alert"`.
- En-tête : statique sous 768 px, collant à partir de 768 px.
- CSS et JavaScript validés (`npm run build:css`, `node --check`).

## Vérification

- [x] `manage.py check` : aucun problème.
- [x] `manage.py makemigrations --check --dry-run` : aucune migration nécessaire.
- [x] `manage.py test` : 398 tests réussis.
- [x] `ruff check .` : aucune erreur.
- [x] `npm run build:css` : CSS reconstruit et versionné.
- [x] `git diff --check` : aucune erreur.
- [x] Vérification navigateur : axe sans violation sur la liste (y compris le
      formulaire en erreur), le détail et le formulaire ; contrastes, focus
      d'erreur, infobulle et responsive mesurés.
- [ ] Test réel avec lecteur d'écran (NVDA/VoiceOver) et appareil tactile :
      non réalisé dans cette session.
