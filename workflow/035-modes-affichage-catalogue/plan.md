# 035 — Modes d'affichage du catalogue

## Demande

Sur la page `/catalogue/` (notices), proposer plusieurs présentations des
résultats, sélectionnables en un clic avec des icônes, comme les modes
d'affichage d'un explorateur de fichiers. Le mode choisi doit rester en
mémoire.

## Objectif

- Ajouter trois modes : `tableau` (défaut), `cartes` et `compacte`.
- Afficher un sélecteur avec icône + libellé visible pour chaque mode.
- Mémoriser le choix dans les préférences du compte (`accounts.Preferences`),
  donc après rechargement, pagination, nouvelle recherche, déconnexion et
  changement de poste.
- Conserver la recherche et la page courante lors du changement de mode.
- Respecter le responsive, le RGAA 4.1.2 AA / WCAG 2.2 AA et les conventions
  UI du dépôt (Tailwind, Preline statique, aucune dépendance JS).
- Tester les trois rendus, la persistance, les cas invalides et
  l'accessibilité du sélecteur.

## Todolist

- [x] Ajouter le champ `affichage_catalogue` à `accounts.Preferences` et sa migration.
- [x] Écrire les tests du sélecteur, des trois modes et de la persistance.
- [x] Ajouter les icônes `tableau`, `cartes` et `compacte`.
- [x] Implémenter la lecture du mode et le POST de changement dans la vue catalogue.
- [x] Découper le gabarit en partials `tableau`, `cartes` et `compacte`.
- [x] Ajouter les styles du sélecteur et reconstruire `static/css/app.css`.
- [x] Vérifier la fiche compte : la préférence reste gérée depuis le catalogue.
- [x] Lancer Ruff, `check`, migrations, tests et build CSS.

## Fait

### Préférence de compte

- `accounts.AffichageCatalogue` (`TextChoices`) : `tableau`, `cartes`,
  `compacte`.
- `Preferences.affichage_catalogue` : `CharField(max_length=10)`, défaut
  `tableau`, avec migration `accounts/0002_preferences_affichage_catalogue`.
- Le choix est donc lié au compte, pas à la session : il survit à la
  déconnexion/reconnexion et à un autre navigateur/poste.

### Vue catalogue

- `catalogue.views.index` accepte désormais un POST : le mode reçu est validé
  contre `AffichageCatalogue`, enregistré si nécessaire, puis redirigé vers
  les mêmes résultats (`q` et `page` conservés, ancre `#resultats`).
- En GET, le mode mémorisé est lu via `request.user.preferences`, avec repli
  sur `tableau` si la préférence est absente ou invalide.
- Le mode est passé au gabarit sous `affichage`.

### Gabarits

- `catalogue/index.html` : barre de résultats commune, puis un partial par
  mode (`tableau`, `cartes`, `compacte`).
- `catalogue/partials/barre_resultats.html` : compteur et sélecteur.
- `catalogue/partials/resultats_tableau.html` : tableau actuel, `caption`,
  `th scope` et zone scrollable focusable conservés.
- `catalogue/partials/resultats_cartes.html` : grille 1/2/3/4 colonnes,
  `article`, titre `h3`, lien étiré sur toute la carte, icône, année, code,
  auteurs et nombre d'exemplaires.
- `catalogue/partials/resultats_compacte.html` : liste sémantique, une ligne
  par notice sur desktop, métadonnées empilées sur mobile.
- `partials/icone.html` : icônes `tableau`, `cartes` et `compacte`.

### Sélecteur et accessibilité

- Formulaire POST avec jeton CSRF, trois boutons `name="affichage"`.
- Icônes + libellés visibles ; sur mobile l'icône est au-dessus du libellé.
- Groupe `role="group"` nommé par `aria-labelledby="affichage-label"`.
- État actif porté par `aria-pressed="true"` et doublé visuellement (fond
  blanc, texte bleu, anneau).
- Cibles ≥ 44 px (`min-h-11` sur desktop, `min-h-14` sur mobile), focus visible
  et règle `forced-colors`.
- Aucun JS ; le formulaire fonctionne sans script.

### Tests

- `catalogue/tests_affichage.py` : mode par défaut, rendu des trois modes,
  persistance sur un autre client, mode invalide, préférence absente,
  conservation de la recherche et de la page, sélecteur absent sans résultat,
  icônes/libellés, état actif annoncé, contenus des cartes et de la liste
  compacte.
- `accounts/tests.py` : valeur par défaut `tableau`.
- Suite complète au vert, y compris le plafond de requêtes de la liste.

### Correctif focus

- L'ancre `#resultats` rend la section focusable (`tabindex="-1"`) pour ramener
  le focus aux résultats après le changement de mode. Le navigateur y affichait
  son anneau de focus bleu par défaut. La section porte désormais
  `focus:outline-none` : le focus est conservé pour les lecteurs d'écran, sans
  bordure visuelle sur une zone non interactive.

### Non modifié

- Aucun changement de données, de modèle de notice ou d'import.
- La préférence n'est pas ajoutée à la fiche compte : elle se règle depuis le
  catalogue et reste visible dans l'admin Django.
- Recherche par auteur et recherche par titre dans les exemplaires : lots
  ultérieurs.
- Aucun bump de `VERSION` : évolution fonctionnelle, pas une release.

## Vérification

- [x] `ruff check .`
- [x] `./env/bin/python manage.py check`
- [x] `./env/bin/python manage.py makemigrations --check --dry-run`
- [x] `./env/bin/python manage.py test` (296 tests)
- [x] `npm run build:css`
- [x] Contrôle visuel Chrome headless : 1440 px et 390 px, modes tableau,
  cartes et compacte ; sélecteur lisible et actif, aucun débordement.
