# 054 — Fiche notice compacte

## Demande

Améliorer la lisibilité de la fiche notice, notamment pour le tome 15 de
Titeuf (notice 91980). Présenter le résumé et les détails avant les exemplaires.

## Objectif

Identifier le document dès l'en-tête et comparer les exemplaires sans
défilement horizontal, tout en conservant les liens de retour.

## Todolist

- [x] Regrouper le titre, la série, le tome et les auteurs.
- [x] Aligner les métadonnées et placer le résumé avant les exemplaires.
- [x] Remplacer les cartes par des lignes adaptées à la largeur disponible.
- [x] Adapter les tests et reconstruire la feuille de style.

## Fait

La fiche affiche le nombre d'exemplaires une seule fois. Chaque ligne associe
site, section et type, cote et code-barres, puis statut. Sur petit écran, les
libellés accompagnent les valeurs. Les données techniques restent repliables
au clavier. La mise en page tient compte de la place occupée par le menu.

## Vérification

- [x] Compilation CSS, contrôles Django et Ruff.
- [x] 540 tests Django réussis.
- [x] Rendus Django des notices 91980 et 129306 dans Chrome à 320, 375,
      768, 1024, 1280 et 1440 px, sans défilement horizontal.
- [x] Sur la notice 91980 à 1280 px, la hauteur du contenu principal passe
      de 1 951 à 832 px et celle des exemplaires de 857 à 345 px.
- [x] Ouverture au clavier des données techniques, contrôle axe automatisé
      sans violation détectée à 1440 px, textes longs et espacement augmenté
      à 320 et 1280 px.
