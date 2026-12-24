# 092 — Lot 3 : recherche, scan et inventaire

## Demande

Analyser le cadrage `plan/` et réaliser uniquement le lot 3 décrit dans
`plan/lot-03-inventaire.md` : ajout depuis les résultats et fiches, distinction
Ajouter/Pointer, scan d'inventaire, compteurs, dépointage, remise à zéro,
vidage et déplacement de lignes vers un autre panier.

## Objectif

Permettre aux agents disposant du rôle Contributeur ou supérieur de pointer
manuellement ou par scan les exemplaires d'un panier, d'ajouter un exemplaire
par scan sans risquer qu'un scan d'inventaire ajoute un document inattendu,
et aux Gestionnaires de réinitialiser les pointages, vider le panier ou
déplacer des lignes sélectionnées (même sur plusieurs pages) vers un panier
compatible avec contrôle des droits sur les deux paniers.

## Analyse

- Prérequis : lots 1 et 2 livrés (`Panier`, `LigneExemplaire`, partages et
  rôles recalculés à chaque requête). Aucun nouveau modèle ni migration : les
  champs `pointe`, `pointe_par` et `pointe_le` existent depuis le lot 1.
- Rôles : Contributeur+ peut ajouter/pointer/dépointer/retirer des lignes et
  gérer la sélection ; Gestionnaire+ peut en plus pointer les non-pointés par
  lot, réinitialiser tous les pointages, vider le panier et déplacer des
  lignes ; Propriétaire conserve les droits du lot 2.
- Scan : deux formulaires POST distincts sur le détail du panier — « Pointer
  par scan » (n'ajoute jamais, exige une ligne existante) et « Ajouter par
  scan » (ajoute une ligne non pointée si le code-barres correspond à un seul
  exemplaire du catalogue). Un code inconnu ou ambigu ne modifie rien ; le
  code est conservé en texte pour préserver les zéros initiaux.
- Pointage : mise à jour conditionnelle atomique (`WHERE pointe=False` pour
  pointer, `WHERE pointe=True` pour dépointer) afin qu'un double scan ou deux
  scans concurrents restent idempotents sans écraser le premier auteur.
- Inventaire : compteurs total/pointés/non pointés toujours calculés sur le
  panier entier ; recherche et filtre d'état (`tous`, `pointés`, `non
  pointés`) sur la pagination des lignes.
- Sélection multi-pages : identifiants de lignes mémorisés en session par
  panier, formulaire sans JavaScript ; les actions s'appliquent à la sélection
  mémorisée. Les identifiants sont revalidés contre le panier à chaque usage.
- Déplacement : source Gestionnaire+, destination compatible (`EXEMPLAIRES`)
  et accessible avec au moins Contributeur+ ; les lignes conservent leur
  pointage, les conflits (exemplaire déjà présent à destination) restent dans
  le panier source et sont signalés.
- Catalogue : les liens « Ajouter au panier » et « Pointer au panier » sont
  distincts dans les résultats et la fiche notice ; « Pointer au panier »
  ouvre un écran de choix parmi les paniers contenant déjà l'exemplaire.
- Vues POST distinctes et CSRF pour toutes les actions ; 404 pour panier
  inaccessible, 403 pour rôle insuffisant ; toutes les vues en `@never_cache`.
- Version : `0.28.0`.

## Todolist

- [x] Créer la branche `092-lot-3-inventaire` et ce plan de suivi.
- [x] Ajouter les services de pointage/dépointage atomiques, scans, sélection,
  remise à zéro, vidage, déplacement, filtres et compteurs.
- [x] Ajouter les formulaires de scan, de pointeur depuis le catalogue et de
  déplacement de sélection.
- [x] Étendre les vues et URLs POST distinctes, la sélection en session, le
  détail avec recherche/filtres et l'écran Pointer depuis le catalogue.
- [x] Adapter les gabarits du détail, créer l'écran Pointer et ajouter le lien
  dans les résultats/fiches du catalogue.
- [x] Ajouter les tests (scan 100/75/25, doublon, inconnu, zéros, ambiguïté,
  concurrence idempotente, rôles, déplacement, sélection multi-pages, CSRF,
  filtres, catalogue, accessibilité, SQL).
- [x] Mettre à jour `paniers/acces_pages.py`, `app/navigation.py`,
  `AGENTS.md`, `VERSION`, `package.json`, `package-lock.json` et le CSS si
  nécessaire.
- [x] Exécuter les vérifications et consigner les résultats réels.

## Fait

### Services et formulaires

- `paniers/services.py` : `pointer_ligne`/`depointer_ligne` avec mises à jour
  conditionnelles atomiques, `pointer_lignes`, `depointer_lignes`,
  `pointer_non_pointes`, `retirer_lignes`, `reinitialiser_pointages`,
  `vider_panier`, `deplacer_lignes` (contrôle des types, conservation du
  pointage, conflits laissés dans la source), `pointer_par_scan` et
  `ajouter_par_scan` (statuts `pointe`/`deja_pointe`/`ajoute`/`deja_present`/
  `introuvable`/`ambigu`, code exact avec zéros initiaux),
  `paniers_contenant_exemplaire`, `lignes_panier()` étendu à la recherche
  (`code-barres`, cote, titres de notice/bulletin) et au filtre d'état.
- `paniers/forms.py` : `ScanCodeBarresForm`, `PointerExemplaireForm` et
  `DeplacerSelectionForm` (destination limitée aux paniers compatibles où le
  compte est au moins Contributeur, hors panier source).

### Vues, URLs et accès

- `paniers/views.py` et `paniers/urls.py` :
  - détail : compteurs total/pointés/non pointés, recherche `q`, filtre
    `etat`, pagination, formulaires de scan distincts, sélection multi-pages
    en session par panier, actions par ligne et par sélection ;
  - `pointer_scan` (POST, pointe uniquement une ligne existante, n'ajoute
    jamais), `ajouter_scan` (POST, ajoute une ligne non pointée), `pointer_lignes`,
    `depointer_lignes`, `retirer_lignes`, `deplacer_lignes`,
    `pointer_non_pointes`, `selection_enregistrer`, `selection_effacer`,
    `reinitialiser_pointages`, `vider` : vues POST distinctes, CSRF, rôles
    Contributeur/Gestionnaire, 404/403 ;
  - `pointer_exemplaire` (`/paniers/pointer/?exemplaire=...`, GET/POST) :
    choix restreint aux paniers contenant déjà l'exemplaire avec au moins le
    rôle Contributeur ; ne crée jamais de ligne.
  - Toutes les vues restent en `@never_cache` ; le focus du champ de scan est
    remis par `?scan=1#inventaire` après un scan.
- `paniers/acces_pages.py` et `app/navigation.py` : les nouvelles vues
  rejoignent la page `paniers_consultation` et l'état actif du lien « Voir le
  panier ». `acces/tests.py` : liste des vues mise à jour.

### Interface

- `paniers/templates/paniers/detail.html` : section « Inventaire et scan »
  (deux formulaires explicites Pointer/Ajouter), recherche et filtre d'état,
  colonne Pointage et actions par ligne, colonne de sélection, formulaire de
  mémorisation, actions de sélection (pointer, dépointer, retirer, déplacer),
  actions de panier (pointer les non-pointés, réinitialiser, vider), états
  vides distincts (panier vide / aucun résultat de filtre).
- `paniers/templates/paniers/pointer.html` : écran dédié « Pointer au panier »
  avec rappel de la distinction Ajouter/Pointer.
- `catalogue/templates/catalogue/exemplaires.html` et
  `catalogue/templates/catalogue/notice_detail.html` : liens « Ajouter au
  panier » et « Pointer au panier » distincts.
- Aucun nouveau modèle ni migration ; `VERSION`, `package.json`,
  `package-lock.json` passent à `0.28.0` ; `AGENTS.md` complété ; CSS
  reconstruit (`static/css/app.css`).

## Vérification

- **Fonctionnalités et composants réutilisés** : `base.html`, messages,
  pagination `{% querystring %}`, composants de formulaire, helpers d'accès et
  rôles du lot 2, services `ajouter_exemplaire` et `paniers_accessibles`.
  Aucun JavaScript ni dépendance ajoutés.
- **Risques de requêtes N+1** : lignes paginées et relations préchargées
  comme au lot 2 ; sélection validée par une requête unique ; destinations de
  déplacement chargées uniquement lorsqu'une sélection existe et que le rôle
  le permet ; actions de lot en `UPDATE`/`DELETE` groupés ; aucun accès aux
  fichiers dans les boucles. Le budget SQL du détail sans sélection reste
  constant (1 vs 21 lignes, test `CaptureQueriesContext`, ≤ 8 requêtes).
- **Nombre de requêtes SQL mesuré** : budget du détail vérifié à 8 requêtes
  maximum sans sélection (inchangé par rapport au lot 1) ; les actions
  unitaires de pointage/dépointage/retrait/suppression font une mise à jour
  conditionnelle unique ; `pointer_scan` fait une recherche de lignes
  (index `panier_id`) puis une mise à jour conditionnelle ; le déplacement
  fait deux lectures et une mise à jour groupée.
- **Pagination et gestion des volumes** : détail paginé par 20, ordre stable
  `-ajoute_le, -id`, filtres conservés par `{% querystring %}` ; test sur
  26 lignes (20 + 6) avec sélection mémorisée sur les deux pages et retrait
  de deux lignes de pages différentes ; le scénario de 100 exemplaires
  (75 pointés / 25 restants) est couvert par le test de service.
- **Index** : aucun nouvel index ; les requêtes de lignes filtrent d'abord
  par `panier_id` (clé étrangère indexée existante) et la contrainte unique
  `(panier, exemplaire)` protège le déplacement. La recherche `icontains`
  reste non indexable sur SQLite et s'applique dans un panier à volume borné.
- **Cache** : toutes les vues en `@never_cache` ; aucun cache de rôles ni de
  lignes ; la sélection est stockée en session utilisateur par panier et
  revalidée contre les lignes du panier à chaque action.
- **Rafraîchissement partiel avec HTMX** : non applicable pour ce lot ; les
  scans et actions fonctionnent par formulaire classique avec redirection et
  message, sans JavaScript ; le retour au champ de scan est assuré par
  l'ancre et `autofocus` côté serveur.
- **Accessibilité et navigation clavier** : formulaires de scan avec labels
  distincts, `autocomplete="off"`, `autofocus` après scan, boutons POST
  labellisés, cases de sélection avec `aria-label`, tableau avec `caption`,
  `th scope`, région scrollable focusable ; erreurs et confirmations via les
  messages accessibles existants. Test structurel ajouté ; contrôle manuel
  navigateur/clavier/lecteur d'écran non réalisé dans cette session.
- **Permissions et confidentialité** : Contributeur+ pour scan, pointer,
  dépointer, retirer et sélection ; Gestionnaire+ pour modification du panier,
  déplacement, réinitialisation et vidage ; Propriétaire pour partages et
  suppression ; panier non accessible 404 (superuser compris), rôle
  insuffisant 403, CSRF vérifié sur toutes les actions POST du lot ; aucun
  secret ni donnée personnelle supplémentaire ; le scan inconnu ne modifie
  rien et « Pointer » n'ajoute jamais.
- **Tests ajoutés ou modifiés** :
  - `paniers/tests_lot3.py` : 21 tests (services de pointage/scan/déplacement,
    scénario 100/75/25, doublon, code inconnu, zéros initiaux, rôles, CSRF et
    POST-only, sélection multi-pages, déplacement avec contrôle des deux
    paniers, recherche/filtres, écran Pointer, budget SQL).
  - `acces/tests.py` : liste des vues de `paniers_consultation` actualisée.
- **Commandes exécutées et résultats obtenus** :
  - `./env/bin/python manage.py check` : OK.
  - `./env/bin/python manage.py makemigrations --check --dry-run` : « No
    changes detected ».
  - `./env/bin/python manage.py test paniers.tests_lot3 paniers.tests
    paniers.tests_partages acces.tests acces.tests_ui home.tests_navigation` :
    170 tests réussis.
  - `./env/bin/ruff check .` : « All checks passed! ».
  - `npm run build:css` : CSS reconstruit.
  - `git diff --check` : aucune erreur d'espacement.
  - `./env/bin/python manage.py test` : 887 tests réussis.
- **Limites et vérifications restant à effectuer** :
  - contrôle visuel navigateur (bureau/mobile), clavier, lecteur d'écran et
    test avec une douchette réelle non réalisés dans cette session ;
  - la concurrence est garantie par les `UPDATE` conditionnels et testée par
    idempotence, sans test multi-threads sur SQLite ;
  - reprise PMB, exports/impressions, modifications en masse et navettes :
    lots ultérieurs ;
  - aucun test PostgreSQL ni déploiement réel (CI locale SQLite) ;
  - aucun push ni PR effectué dans cette demande.
