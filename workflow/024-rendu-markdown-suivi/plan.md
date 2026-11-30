# 024 — Améliorer le rendu Markdown des plans (/suivi/)

## Demande

Améliorer le visuel de la page détail du suivi : les todolists `- [x]` / `- [ ]`
s'affichent en texte brut, les sections `h2` se suivent sans respiration et il n'y a
aucun sommaire ni ancre pour naviguer dans les longs plans.

## Objectif

Rendre la page détail plus lisible et navigable à partir du HTML déjà produit depuis
`workflow/NNN-slug/plan.md`, sans toucher aux sources `.md` ni au pipeline de sécurité
(`nh3`), et sans JavaScript : cases à cocher, sommaire + ancres, cartes par section,
rythme typographique.

## Todolist

- [x] `changelog/services.py` : treeprocessors `_CasesACocher` (pastilles CSS + mention
  d'état pour lecteurs d'écran) et `_SectionsPlans` (conteneur carte labellisé),
  extension `toc` (ancres stables), `rendre_markdown_avec_sommaire()` (HTML + sommaire),
  allowlist `nh3` étendue a minima (`id`, `aria-labelledby`, classes `li`/`span`/`div`).
- [x] `changelog/views.py` : le détail utilise la variante avec sommaire.
- [x] `changelog/templates/changelog/detail.html` : bloc `<details>` « Sommaire du plan ».
- [x] `assets/css/input.css` + rebuild `static/css/app.css` : cartes de section, pastilles,
  puces, espacements, replis `forced-colors` / `prefers-reduced-motion` hérités du socle.
- [x] `changelog/tests.py` : cases cochée/non cochée, sommaire, cartes, sécurité des
  nouvelles constructions + plans réels, assertions `h2` mises à jour (ajout des `id`).
- [x] Vérifier : `check` + `test` + `build:css` + `git diff --check` + contrôle de rendu.
- [ ] Relecture visuelle navigateur (zoom 200 %, lecteur d'écran) — à la charge du demandeur.

## Fait

- `rendre_markdown()` garde sa signature (utilisée par les tests) ; le détail passe par
  `rendre_markdown_avec_sommaire()`.
- Pas de `<input>` ni `<section>` émis : `nh3` les supprimerait (vérifié empiriquement).
  Les cases sont des `span` + CSS maison, les cartes des `div role="region"`.
- `toc` enregistré avant l'extension maison pour que les `id` existent au découpage ;
  processeurs maison en priorités 3 et 2 (après `toc`=5, avant `unescape`=0).
- Le `h1` dupliqué reste retiré côté vue ; le sommaire reflète les titres affichés.
- 10 nouveaux tests (28 au total dans `changelog/tests.py`) ; suite complète OK.

## Vérification

- `./env/Scripts/python manage.py check` : OK.
- `./env/Scripts/python manage.py test` : OK (204 tests).
- `npm run build:css` : OK.
- `git diff --check` : propre.
- Contrôle de rendu via shell (ALLOWED_HOSTS avec `testserver`) : détail 200, un seul
  `h1`, `<h2 id="demande">`, sommaire à 8 entrées, pastilles (`span`, pas de `<input>`),
  sections présentes, plus aucun `[x]` / `[ ]` brut hors code.
