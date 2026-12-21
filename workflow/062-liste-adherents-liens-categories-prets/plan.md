# 062 — Liens, catégories colorées et prêts dans la liste des adhérents

## Demande

Dans les résultats de la recherche emprunteur : lien direct sur le nom et le
prénom vers la fiche, code-barres cliquable vers la fiche, suppression de la
colonne « Fiche », remplacement par le nombre de documents prêts (placeholder
visuel en l'absence du module de prêts) et couleurs distinctes par catégorie
d'adhérent.

## Objectif

Simplifier l'accès à la fiche depuis les informations naturelles de la ligne,
rendre les catégories immédiatement lisibles sans reposer sur la couleur seule
et préparer la colonne des prêts en cours.

## Todolist

- [x] Calculer la variante de catégorie dans le gabarit (sans bibliothèque de
  tags personnalisée, pour rester compatible avec un serveur déjà démarré).
- [x] Ajouter les badges colorés `.badge-categorie` accessibles et leur support
  `forced-colors`.
- [x] Rendre le nom/prénom et le code-barres cliquables vers la fiche avec
  `next`, en conservant un nom accessible contextualisé pour le code-barres.
- [x] Supprimer la colonne « Fiche » et la remplacer par « Prêts en cours » avec
  un placeholder visuel `0` et une mention lisible par lecteur d'écran.
- [x] Mettre à jour les tests et la documentation.

## Fait

- `adherents/templates/adherents/index.html` :
  - variante de catégorie calculée via `{% with %}`/conditions du gabarit
    (accents/casse gérés, repli `autre`), sans tag library personnalisée ;
  - nom + prénom dans un lien bleu vers `/adherents/<id>/?next=...` ;
  - code-barres dans un lien vers la même fiche, avec texte masqué
    « — voir la fiche de … » ;
  - badge de catégorie coloré et libellé conservé ;
  - colonne « Prêts en cours » avec icône livre, `0` et mention masquée
    « prêt en cours — module de prêts à venir » ;
  - suppression de l'ancienne colonne « Voir la fiche ».
- `assets/css/input.css` : `.badge-categorie` avec variantes rose (enfant),
  indigo (adulte), ambre (collectivité), violet (hébergement), gris (autre),
  bordure `ButtonText` en `forced-colors`.
- `adherents/tests.py` : tests des liens, de l'absence de l'ancienne colonne,
  du placeholder de prêts, des variantes de catégorie (dont collectivité,
  hébergement et autre).
- `AGENTS.md`, `VERSION`, `package.json` et `package-lock.json` portés à 0.10.0.

## Vérification

- [x] Tests ciblés `adherents` + registre : 66 tests réussis.
- [x] Suite complète : 612 tests réussis.
- [x] `ruff check .`, `manage.py check` et `makemigrations --check --dry-run`
  sans erreur.
- [x] `npm run build:css` et contrôle navigateur : 4 catégories affichées avec
  4 couleurs distinctes, liens nom et code-barres vers la fiche avec `next`,
  colonne « Prêts en cours » visible, tableau défilable à 320 px.
- [x] Axe WCAG 2.2 AA : aucune violation sur la liste avec les quatre badges.
- [ ] Non vérifié : lecteur d'écran réel et appareil tactile physique.
