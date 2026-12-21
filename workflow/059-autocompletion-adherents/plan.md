# 059 — Autocomplétion accessible de la recherche emprunteur

## Demande

Sur `/adherents/`, remplacer le comportement de recherche classique par une
autocomplétion : ne pas afficher les résultats comme les autres moteurs de
recherche, proposer des suggestions pendant la saisie, ouvrir directement la
fiche sélectionnée, avec un rendu responsive et conforme RGAA 4.1.2 AA /
WCAG 2.2 AA.

## Demande complémentaire

Ne pas afficher la liste des adhérents par défaut sur `/adherents/` afin
d'éviter des requêtes inutiles : la liste et les filtres ne sont chargés que
lorsqu'un critère de recherche, un filtre ou un tri explicite est fourni.

## Objectif

Accélérer la recherche d'un emprunteur tout en conservant la liste complète,
les filtres et le tri, ainsi qu'un repli sans JavaScript. Les suggestions ne
doivent exposer aucune coordonnée personnelle ni secret et rester soumises à
la permission `adherents_lecteurs`. La page initiale n'exécute aucune requête
sur les adhérents ni les tables de référentiel.

## Todolist

- [x] Factoriser les critères et le queryset de recherche dans
  `adherents/services.py`.
- [x] Ajouter l'endpoint JSON `adherents:suggestions` (GET, non mis en cache,
  8 résultats maximum, mêmes filtres et tri que la liste).
- [x] Rattacher l'endpoint à la page accordable `adherents_lecteurs`.
- [x] Ajouter la combobox ARIA progressive dans le formulaire et le script
  `static/js/suggestions-adherents.js` (clavier, clic, statut, annulation des
  requêtes obsolètes, ouverture de la fiche avec `next`).
- [x] Ajouter les styles responsive et `forced-colors` puis reconstruire le CSS.
- [x] Ajouter les tests dédiés et mettre à jour le test du registre.
- [x] Documenter dans `AGENTS.md` et mettre à jour `VERSION`, `package.json` et
  `package-lock.json` en 0.7.0.

## Fait

- `adherents/services.py` : lecture validée de `q`, des filtres
  catégorie/site/statut et du tri ; `filtrer_adherents` partagé par la liste et
  les suggestions.
- `adherents/views.py` : vue `suggestions` (`@require_GET`, `@never_cache`),
  saisie vide ou inférieure à 2 caractères → liste vide, maximum 8 suggestions,
  réponse limitée aux champs déjà affichés dans la liste (nom, code-barres,
  site, statut, expiration) et URL de la fiche. Aucune coordonnée ni secret.
- `adherents/urls.py` et `adherents/acces_pages.py` : route
  `/adherents/suggestions/` rattachée à `adherents_lecteurs`.
- `adherents/templates/adherents/index.html` : formulaire marqué
  `data-recherche-adherents`, conteneur de suggestions, aide mise à jour,
  chargement différé du script. Le formulaire GET reste le repli sans JS.
  Sans critère, la page affiche uniquement le champ de recherche et un bloc
  « Commencez par une recherche » (pas de tableau, pas de filtres) ; la section
  résultats, les filtres, le tri et la pagination n'apparaissent que si `q`,
  un filtre valide ou un tri explicite est fourni.
- `adherents/services.py` : `recherche_demandee()` détecte les critères sans
  requête ; `lire_recherche(..., avec_referentiels=...)` ne charge les
  référentiels que pour l'affichage des résultats et ne valide les filtres
  fournis aux suggestions que par un `exists()` ciblé. La page initiale
  `/adherents/` et les suggestions sans filtre ne requêtent donc ni les
  adhérents ni les tables de référentiel inutilement.
- `static/js/suggestions-adherents.js` : combobox ARIA (`role="combobox"`,
  `aria-expanded`, `aria-controls`, `aria-activedescendant`), listbox d'options
  avec nom et détails, flèches/Home/End/Entrée/Échap/Tab, clic extérieur,
  debounce, `AbortController` et compteur de requêtes, zone `role="status"`,
  rendu par `textContent`, navigation vers la fiche avec `?next=`.
- `assets/css/input.css` : styles de la liste sous le champ, hauteur limitée
  avec défilement, cibles tactiles ≥ 44 px, détails sur deux lignes,
  `forced-colors` ; `static/css/app.css` reconstruit.
- Tests : `adherents/tests_suggestions.py` (accès anonyme/sans droit, GET,
  saisie courte/longue, recherche nom/prénom/code/ancien numéro, filtres, tri,
  limite de 8, charge utile sans données personnelles, en-têtes de cache,
  marquage du template) et mise à jour de `acces/tests.py`.

## Vérification

- [x] `manage.py check`, `makemigrations --check --dry-run` et `ruff check .`
  sans erreur.
- [x] `npm run build:css` et `node --check static/js/suggestions-adherents.js`.
- [x] Tests ciblés `adherents` et `acces.tests.RegistreTest` : 60 tests réussis
  (dont page initiale sans liste et sans requête sur les adhérents ni les
  référentiels, suggestions sans filtre sans requête de référentiel).
- [x] Suite complète : 601 tests réussis après mise à jour du registre.
- [x] Contrôle navigateur avec base temporaire (données fictives) : saisie
  « Dup » → 1 suggestion, flèche bas + Entrée → fiche Marie Dupont avec
  `next`, Échap ferme, Entrée sans sélection → résultats filtrés, clic sur une
  suggestion avec filtre site actif → fiche avec `next` conservant le filtre ;
  liste de suggestions accessible nommée, zone de statut « 3 suggestions
  disponibles ».
- [x] Axe WCAG 2.2 AA (wcag2a/2aa/21a/21aa/22aa) avec liste ouverte à 1 280 px
  et 320 px : aucune violation ; liste dans la largeur du champ, pas de
  débordement horizontal du composant.
- [ ] Non vérifié : lecteur d'écran réel (NVDA/VoiceOver), appareil tactile
  physique et JavaScript désactivé dans un navigateur (le repli GET est couvert
  par les tests serveur).
