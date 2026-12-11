# 031 — Enrichissement UI/UX des exemplaires

## Demande

Enrichir la page `/catalogue/exemplaires/` : bibliothèque d'icônes locale,
icônes par type de document, badges de statut, filtres et tri.

## Objectif

- Rendre la table plus lisible et plus rapide à parcourir.
- Distinguer les types de documents et les statuts par des icônes et des
  badges accessibles, sans dépendance externe ni JavaScript.
- Permettre de filtrer les 87 000 exemplaires par site, section, type et
  statut, avec un tri stable et conservé dans la pagination.

## Todolist

- [x] Créer le partial d'icônes et les filtres de mapping.
- [x] Ajouter les styles de badges de statut.
- [x] Étendre la vue `exemplaires` avec les filtres et le tri.
- [x] Mettre à jour les gabarits exemplaires et fiche notice.
- [x] Ajouter les tests de mapping, filtres, tri et pagination.
- [x] Reconstruire le CSS et vérifier l'ensemble.
- [x] Renseigner « Fait » et « Vérification ».

## Fait

### Bibliothèque d'icônes

- `templates/partials/icone.html` : 22 icônes nommées + repli « fichier »
  (Heroicons/Lucide), décoratives (`aria-hidden`, `focusable="false"`), avec
  `data-icone` pour les tests.
- `catalogue/templatetags/catalogue_ui.py` :
  - normalisation des libellés (accents, casse, espaces insécables) ;
  - `icone_type` pour les 20 types PMB ;
  - `icone_statut` et `variante_statut` pour les 12 statuts ;
  - règles ordonnées pour les cas composés (« Livre audio », « Livre CD »,
    « Livre DVD », « CD-Rom »).

### Table des exemplaires

- Colonne Type : tuile bleue avec icône seule.
- Colonne Statut : badge circulaire avec icône seule, variantes `succes`,
  `info`, `accent`, `attention`, `danger`, `neutre`.
- Infobulles accessibles : le libellé du type/statut n'est plus affiché dans la
  cellule mais dans une bulle au survol, au focus et au clic.
  - `role="tooltip"`, `aria-describedby`, `aria-expanded` ;
  - bouton `size-11` focusable pour le tactile et le clavier ;
  - animation d'apparition, fermeture par Échap et clic extérieur ;
  - `static/js/infobulle-icone.js` dédié, sans dépendance.
- Code-barres en monospace semi-gras et `select-all`.
- Cote en style `code`.
- Les styles de badges et d'infobulles sont centralisés dans
  `assets/css/input.css`, avec une bordure de repli en `forced-colors`.
- La fiche notice utilise les mêmes icônes, badges et infobulles pour ses
  exemplaires.

### Filtres et tri

- `catalogue/views.py` accepte `site`, `section`, `type_doc`, `statut` et
  `tri`, avec validation des identifiants (valeur inconnue ignorée).
- Tri par défaut : code-barres (`NULLS LAST`), puis identifiant PMB.
- Tris : code-barres, cote, titre de notice, site, type, statut.
- Carte « Filtrer et trier » : quatre menus, menu de tri, bouton
  « Appliquer les filtres » et réinitialisation.
- Le formulaire de recherche conserve les filtres ; le formulaire de filtres
  conserve `q`.
- Pagination avec `{% querystring %}` : `q`, filtres et tri conservés.
- Barre du tableau : compteur + « N filtres actifs · Réinitialiser ».
- État vide adapté aux filtres avec « Réinitialiser tous les critères ».

### Tests

- `catalogue/tests_ui.py` : 16 tests ajoutés.
  - mapping des 20 types et 12 statuts, accents et replis ;
  - filtres simples, combinés, invalides ;
  - tri par cote, tri invalide ;
  - pagination conservant les filtres ;
  - présence des icônes, badges et infobulles accessibles ;
  - cohérence des infobulles sur la fiche notice ;
  - conservation de `q`/filtres dans les liens de réinitialisation.
- Test existant de l'état vide mis à jour pour le nouveau bouton.

### JavaScript

- `static/js/infobulle-icone.js` : clic tactile, fermeture par Échap, clic
  extérieur, réinitialisation au survol/focus. Le script existant
  `infobulle.js` reste réservé à la fiche compte.

### CSS

- `static/css/app.css` reconstruit avec `npm run build:css`.

## Vérification

- `./env/Scripts/python.exe manage.py check` : 0 problème.
- `ruff check .` : « All checks passed! ».
- `./env/Scripts/python.exe manage.py test catalogue` : 59 tests OK.
- `./env/Scripts/python.exe manage.py test` : 255 tests OK.
- `node --check static/js/infobulle-icone.js` : OK.
- `npm run build:css` : OK ; `static/css/app.css` mis à jour.
- `git diff --check` : aucun problème d'espace.
- Contrôles visuels Chrome headless :
  - 1366 × 1300 : icônes seules dans Statut et Type, table allégée ;
  - infobulle affichée au focus clavier sur le statut et le type ;
  - fermeture par Échap vérifiée (`display` passe de `block` à `none`,
    classe `ferme` appliquée) ;
  - 1366 avec filtres actifs : valeurs sélectionnées, compteur et
    « 2 filtres actifs · Réinitialiser » ;
  - 1024 × 1300 : filtres sur deux lignes, repère de défilement du tableau ;
  - 390 × 1600 : formulaire et filtres empilés, action exemplaires compacte,
    tableau défilant.
- Mesures sur la base réelle (87 457 exemplaires) :
  - ordre par défaut : ~45 ms ;
  - filtre par site : ~66 ms ;
  - filtre par statut : ~3 ms ;
  - tri par titre de notice : ~352 ms (à surveiller, aucun index dédié).
- Aucune migration ni modification de modèle.
