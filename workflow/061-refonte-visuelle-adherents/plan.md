# 061 — Refonte visuelle de la recherche emprunteur

## Demande

Améliorer le visuel de `/adherents/` en respectant RGAA 4.1.2 AA, WCAG 2.2 AA
et le responsive.

## Objectif

Rendre la recherche emprunteur plus lisible et plus compacte : rapprocher le
bouton du champ, aligner localisation et recherche, placer les aides sous leurs
champs et remplacer le grand état vide par une carte guidée.

## Todolist

- [x] Recomposer le formulaire : ordre champ de recherche → liste de
  localisation → bouton « Rechercher », sélecteur de localisation au même
  rayon/bordure que le champ (8 px), empilement mobile.
- [x] Raccourcir et déplacer les aides sous leur champ respectif ; conserver
  les `label for` et `aria-describedby`.
- [x] Transformer « Effacer la recherche » en bouton secondaire contour.
- [x] Remplacer l'état vide par une carte compacte avec icône, titre et deux
  repères accessibles ; harmoniser l'état « Aucun résultat ».
- [x] Renforcer le contraste des placeholders (`gray-600`) dans
  `assets/css/input.css` et reconstruire `static/css/app.css`.
- [x] Tester clavier, axe WCAG 2.2 AA et responsive 320/1 440 px.

## Fait

- `adherents/templates/adherents/index.html` :
  - carte de recherche avec grille `lg:grid-cols-[minmax(0,1fr)_minmax(15rem,19rem)_auto]` :
    champ de recherche, puis « Localisation », puis bouton « Rechercher » ;
  - bouton aligné sur les champs (`lg:pt-9`), pleine largeur en mobile ;
  - select « Localisation » et liste de suggestions au même rayon de bordure
    (8 px) et même bordure que le champ de recherche ;
  - label raccourci « Rechercher un adhérent », aides en `text-gray-700`
    directement sous les champs ;
  - lien secondaire « Effacer la recherche » en bouton contour ;
  - état vide en carte blanche compacte, icône `aria-hidden`, titre `h2`,
    deux repères en liste ; état sans résultat harmonisé ;
  - cibles principales à 48 px de hauteur.
- `assets/css/input.css` : placeholder en `gray-600` avec opacité 1 ; CSS
  versionné reconstruit.
- `VERSION`, `package.json` et `package-lock.json` portés à 0.9.0.

## Vérification

- [x] Tests ciblés `adherents` + registre : 64 tests réussis.
- [x] Suite complète : 610 tests réussis.
- [x] `ruff check .`, `manage.py check` et `makemigrations --check --dry-run`
  sans erreur.
- [x] `npm run build:css` et contrôle du rendu desktop 1 440 px et mobile 320 px :
  ordre champ → localisation → bouton, aucun débordement horizontal,
  champ/select/bouton à 48 px et rayon 8 px, liste de suggestions dans la
  largeur du champ.
- [x] Axe WCAG 2.2 AA (wcag2a/2aa/21a/21aa/22aa) sur la page initiale :
  aucune violation.
- [ ] Non vérifié : lecteur d'écran réel et appareil tactile physique.
