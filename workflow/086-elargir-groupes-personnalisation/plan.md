# 086 — Pages Groupes et Personnalisation en pleine largeur

## Demande

Appliquer le même élargissement qu'à la page Localisations des comptes aux
pages `/administration/groupes/` et `/administration/personnalisation/`.

## Analyse

- `acces/templates/acces/groupes.html` enveloppe son contenu dans
  `<div class="mx-auto max-w-6xl space-y-8">` (largeur plafonnée à 72 rem,
  bloc centré).
- `identite/templates/identite/personnalisation.html` utilise
  `<div class="mx-auto max-w-2xl space-y-6">` (largeur plafonnée à 42 rem).
- `templates/base.html` fournit déjà une zone `main` pleine largeur
  (`min-w-0 flex-1`) à côté de la sidebar ; les autres pages d'administration
  utilisent un simple conteneur `space-y-6` / `space-y-8`.
- Les paragraphes d'introduction conservent `max-w-prose` quand il est présent.

## Objectif

- Retirer les contraintes `mx-auto max-w-6xl` et `mx-auto max-w-2xl` des
  conteneurs principaux de `acces/groupes.html` et
  `identite/personnalisation.html`.

## Todolist

- [x] Créer la branche `086-elargir-groupes-personnalisation`.
- [x] Supprimer les contraintes de largeur dans les deux gabarits.
- [x] Mettre à jour `VERSION`, `package.json`, `package-lock.json` (0.25.2)
  et ce plan.
- [x] Exécuter les vérifications.

## Fait

- `acces/templates/acces/groupes.html` : conteneur racine `space-y-8`.
- `identite/templates/identite/personnalisation.html` : conteneur racine
  `space-y-6`.
- `VERSION`, `package.json`, `package-lock.json` : 0.25.2.

## Vérification

- Fonctionnalités et composants réutilisés : gabarit `base.html` et
  conteneurs existants ; aucune nouvelle classe CSS introduite (`space-y-6`
  et `space-y-8` déjà compilées).
- Risques de requêtes N+1 : non applicable (modification de gabarits seule).
- Nombre de requêtes SQL avant/après : inchangé.
- Pagination et gestion des volumes : non applicable.
- Pertinence des index : non applicable.
- Pertinence du cache : non applicable.
- Pertinence d'un rafraîchissement partiel avec HTMX : non applicable.
- Accessibilité et navigation clavier : structure, titres, formulaires et
  libellés inchangés ; la grille de cartes des groupes et le formulaire de
  personnalisation occupent désormais la largeur disponible, avec les mêmes
  marges du conteneur principal.
- Permissions et confidentialité : non applicable (aucune modification de
  vue, d'URL ou de droit).
- Tests ajoutés ou modifiés : aucun test spécifique (changement de classes
  CSS de gabarits) ; les tests existants de `acces` et `identite` couvrent
  ces pages.
- Commandes exécutées et résultats obtenus :
  - [x] `manage.py test acces identite` : 97 tests réussis.
  - [x] `ruff check .` : aucune erreur.
  - [x] `manage.py check` : OK.
  - [x] `npm run build:css` : exécuté, contenu de `static/css/app.css`
        identique (aucun changement CSS à versionner).
- Limites et vérifications restant à effectuer : contrôle visuel navigateur
  sur bureau et mobile.
