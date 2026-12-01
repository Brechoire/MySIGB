# 030 — Refonte design et UX du catalogue

## Demande

Améliorer le design et l'UX de la page Catalogue (capture : titre nu, champ de
recherche brut, bouton sous le champ, état vide pauvre, lien exemplaires
isolé).

## Objectif

- Aligner `/catalogue/`, `/catalogue/exemplaires/` et la fiche notice sur le
  système visuel de l'accueil et du suivi (hero, cartes, badges, états vides).
- Clarifier le parcours : ce que l'on cherche, où l'on est, ce qui se passe
  (compte de résultats, rappel de requête, effacer, pagination lisible).
- Distinguer « aucun résultat pour cette recherche » de « catalogue vide ».
- Ne rien casser : mêmes URLs, mêmes données, mêmes requêtes, tests verts.

## Todolist

- [ ] Refonte `catalogue/index.html` (hero, recherche, résultats, pagination, état vide).
- [ ] Refonte `catalogue/exemplaires.html` (même langage).
- [ ] Refonte `catalogue/notice_detail.html` (fil d'Ariane, hero, cartes).
- [ ] Tests design dans `catalogue/tests.py`.
- [ ] Vérifier : check, tests, Ruff, build CSS, captures 1440/390.

## Fait

### `catalogue/index.html`

- Hero bleu (même langage que l'accueil et le suivi) : badge de comptage,
  rappel de la requête, titre, description, formulaire de recherche en ligne
  (champ + bouton avec icône, lien « Effacer » quand une recherche est
  active), aide `aria-describedby`, accès secondaire « Consulter les
  exemplaires ».
- Section « Résultats » : rappel du nombre et de la requête, badge de page,
  tableau enrichi (complément sous le titre, code en `<code>`, année
  insécable, pastille de comptage d'exemplaires), pagination en boutons.
- États vides distingués : « Aucun résultat pour … » avec actions (Effacer,
  Exemplaires) vs « Catalogue vide ». Le libellé historique
  (« Aucune notice… ») est conservé.

### `catalogue/exemplaires.html`

- Même structure : fil d'Ariane « Catalogue / Exemplaires », hero,
  recherche code-barres/cote, tableau (codes en `<code>`), pagination,
  états vides avec actions (« Effacer la recherche », « Retour au
  catalogue »).

### `catalogue/notice_detail.html`

- Fil d'Ariane, hero avec badges (année, code, type, nombre d'exemplaires),
  compléments de titre, extrait du résumé avec ancre vers le complet.
- Cartes « Notice » (descriptif en grille 2 colonnes), « Résumé »,
  « Auteurs », « Catégories » (pastilles), « Exemplaires » (avec compteur),
  « Bulletins » si présents. Aucune information supprimée, tous les libellés
  d'état vide conservés.
- Actions de bas de page : « Retour au catalogue » + lien exemplaires.

### Tests et garde-fous

- `catalogue/tests.py` : nouvelle classe `CatalogueDesignTest` (6 tests :
  hero, rappel/effacer, états vides avec/sans recherche, exemplaires,
  fiche). Test existant du comptage adapté à la pastille (`>2</span>`).
- Placeholders génériques (sans titre ni code-barres réels) pour ne pas
  fausser les `assertNotContains` des tests de recherche.

## Vérification

- `manage.py check` : 0 problème.
- `makemigrations --check --dry-run` : « No changes detected ».
- `manage.py test catalogue` : 41 tests OK.
- `manage.py test accounts` : 69 tests OK.
- `manage.py test` (suite complète) : 237 tests OK au 2e passage (un 1er
  passage a montré un échec isolé de
  `test_mot_de_passe_bloque_apres_trop_de_tentatives`, non reproductible :
  passe seul, passe avec `test accounts`, passe sur la suite complète
  relancée, et touche un middleware sans lien avec les gabarits — flake de
  fenêtre de rate-limit, à surveiller).
- `ruff check .` : OK.
- `npm run build:css` : OK ; `static/css/app.css` régénéré.
- `git diff --check` : propre.
- Rendu réel (client `force_login`, base de dev, données temporaires puis
  supprimées) : `/catalogue/`, `/catalogue/exemplaires/` et
  `/catalogue/900001/` répondent 200 avec la hiérarchie attendue
  (h1 + h2 « Résultats » / sections Notice-Auteurs-Catégories-Exemplaires).
- Non vérifié manuellement (à faire au `runserver`) : captures 1440/390,
  navigation clavier complète, lecteur d'écran, zoom 200 %.
