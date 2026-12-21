# 056 — Affichage et tri des périodiques

## Demande

Afficher les périodiques uniquement après une recherche et permettre le tri
croissant ou décroissant par clic sur chaque en-tête.

## Objectif

Éviter de charger toute la liste à l'ouverture et permettre le classement de
tous les résultats avant pagination, au clavier comme sur écran tactile.

## Todolist

- [x] Masquer la zone de résultats sans titre ni ISSN.
- [x] Trier par titre, ISSN, nombre de numéros et date du dernier numéro.
- [x] Conserver les critères et le tri lors des changements de page et du retour de fiche.
- [x] Contrôler les requêtes, le clavier et la présentation mobile.

## Fait

- La page initiale, le formulaire vide et le lien Effacer ne lancent aucune
  requête sur les notices ou bulletins. Une recherche sans correspondance
  conserve son message dédié.
- Les paramètres GET `tri` et `ordre` sont validés. Le titre croissant est
  le tri par défaut. Un changement de tri repart à la première page.
- Les en-têtes indiquent la direction actuelle et la prochaine action.
  Sur petit écran, un sélecteur et deux boutons permettent de choisir
  directement le sens, sans dépendance JavaScript.
- Le tri SQL place les ISSN et dates absents en dernier et utilise
  l'identifiant PMB pour départager les égalités. Seule l'annotation
  nécessaire au classement est ajoutée avant la pagination.
- Version 0.4.1, sans migration supplémentaire après la 0009.

## Vérification

- [x] Tests des huit tris, pagination, retour, critères vides et valeurs absentes.
- [x] Deux requêtes métier pour une page de résultats non vide, aucune à l'ouverture.
- [x] Rendus Django dans Chrome de 320 à 1 440 px sans débordement horizontal.
  Tri au clavier et effacement vérifiés avec et sans JavaScript.
- [x] Axe sans violation détectée sur les résultats testés. Aucun essai avec
  lecteur d'écran ou appareil tactile physique.
- [x] CSS reconstruit, Ruff et contrôles Django réussis.
