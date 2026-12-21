# 050 — Autocomplétion des champs de recherche avancée

## Demande

Étendre l'autocomplétion aux champs texte de la recherche avancée : titre,
auteur, catégorie, éditeur, collection, sous-collection, série, code-barres et
cote, avec les mêmes optimisations que le champ « Tous les champs ».

## Objectif

- Endpoint `/catalogue/suggestions/` paramétré par `champ` avec liste blanche.
- Index en mémoire par champ, construits paresseusement et mis en cache par
  état de base : valeurs normalisées, libellés d'origine, fréquences, tri et
  recherche par préfixe via `bisect`.
- Repli orthographique sur les champs nommés en l'absence de préfixe
  (distance de Damerau-Levenshtein) ; pas de correction sur codes-barres/cotes.
- Généralisation de la combobox JS à tous les champs texte ; sélection dans un
  champ avancé = remplissage sans soumission, `q` conserve remplissage +
  soumission.
- Tests et mesures de performance.

## Todolist

- [x] Index de suggestions par champ et fonction de recherche.
- [x] Endpoint `catalogue:suggestions` avec paramètre `champ`.
- [x] Gabarit : conteneurs et attributs `data-suggestions-champ`.
- [x] JS multi-champs avec listes ARIA uniques et comportement de sélection.
- [x] Tests dédiés et vérifications complètes.

## Fait

- Nouveau module `catalogue/autocompletion.py` :
  - index `_IndexChamp` (clés normalisées, libellés d'origine, fréquences)
    construits à la demande pour `titre`, `auteur`, `categorie`, `editeur`,
    `collection`, `sous_collection`, `serie`, `code_barres` et `cote` ;
  - recherche par préfixe via `bisect` puis tri par fréquence décroissante,
    libellé croissant, limité à 8 suggestions ;
  - repli orthographique sur les champs nommés (requête ≥ 4 caractères,
    initiale filtrée par `bisect` puis balayage complet si besoin) ;
  - cache invalidé par état de base (`_etat_base`) et sur nouvelle connexion.
- Vue `catalogue:suggestions` : paramètre `champ` borné à 50 caractères,
  liste blanche via `suggerer_champ`, comportement historique conservé sans
  `champ` ou avec `champ=q` ; réponse JSON vide pour un champ inconnu.
- Gabarit : `champ_recherche.html` enveloppe les champs concernés dans
  `[data-suggestions-conteneur][data-suggestions-champ=...]` ; le champ `q`
  porte `data-suggestions-champ="q"`. Les listes déroulantes Site, Section,
  Statut et Type d'exemplaire restent natives.
- JS `suggestions-catalogue.js` : initialisation de tous les conteneurs,
  identifiants de listes et d'options uniques, `aria-label` contextualisé,
  requêtes `/catalogue/suggestions/?q=...&champ=...`, fermeture des autres
  listes au clic extérieur ; `q` soumet toujours, les champs avancés
  remplissent leur valeur et annoncent la sélection sans soumettre.
- Mesures sur la base locale (71 313 notices, 87 457 exemplaires) : première
  construction des index entre ~4 ms et ~640 ms selon le champ, requêtes de
  préfixe suivantes ~0,1 ms, repli orthographique titres ~80 ms.

## Vérification

- [x] `manage.py check` : aucun problème.
- [x] `manage.py makemigrations --check --dry-run` : aucune migration.
- [x] `ruff check .` : aucune erreur.
- [x] `node --check static/js/suggestions-catalogue.js` : syntaxe valide.
- [x] `npm run build:css` : CSS reconstruit sans changement nécessaire.
- [x] `manage.py test` : 504 tests réussis (dont 17 nouveaux dans
      `catalogue/tests_autocompletion.py`).
