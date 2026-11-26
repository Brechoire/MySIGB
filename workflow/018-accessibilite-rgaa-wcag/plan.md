# 018 — Accessibilité RGAA 4.1.2 AA + WCAG 2.2 AA

## Demande

Rendre l'interface du SIGB accessible et conforme au RGAA 4.1.2 niveau AA
et aux WCAG 2.2 niveau AA, pour tout le site métier. La page d'accueil sert
de lot pilote. L'admin Django est hors périmètre (back-office séparé).

## Objectif

- Cible : RGAA 4.1.2 AA (106 critères, 258 tests) + WCAG 2.2 AA.
- Périmètre : toutes les pages et tous les états de l'interface métier
  (anonyme/connecté, staff/superuser, formulaires, erreurs, pagination).
- Hors périmètre : `/admin/` Django, qui reste un back-office séparé.
- Socle : typographie lisible, contrastes AA, focus visible, cibles
  cliquables, liens identifiables, formulaires étiquetés, tableaux
  accessibles, respect de `prefers-reduced-motion`.
- Accueil : hero compact, accès rapides, comptes en tableau lisible.
- Livrables : code/templates/CSS, tests de non-régression, déclaration
  d'accessibilité et documentation de maintenance.
- Aucun widget d'accessibilité : les réglages par défaut doivent suffire.

## Conception

### Approche retenue

Socle accessible + audit continu (approche B de la discussion) :

1. corriger les problèmes globaux dans `assets/css/input.css` et les
   partials communs ;
2. refondre l'accueil comme pilote ;
3. traiter les pages restantes ;
4. vérifier par audit manuel et tests ;
5. publier la déclaration d'accessibilité.

### Échelle typographique

| Élément | Actuel | Cible |
|---|---|---|
| Corps | 16 px, souvent 14 | 17 px, interligne 1,65 |
| Secondaire | 12–14 px | 15–16 px minimum |
| `text-sm` | 14 px | 16 px |
| `text-xs` | 12 px | 14 px |
| Titres | 30–36 / 24 / 18 | 34–40 / 28 / 20 |
| Navigation, boutons | 14 px | 16 px |
| Badges | 10–12 px | 14–16 px |

### Contrastes

- `gray-400` sur `gray-100` : 2,36:1 → interdit pour du texte.
- `blue-100` sur `blue-600` : 4,31:1 → remplacer par `blue-50` (4,82:1).
- Bordure de champ `gray-300` sur blanc : 1,47:1 → `gray-500` (4,84:1).
- Liens en ligne : soulignement par défaut.
- Focus : contour bleu 3 px, offset 2 px, sur tous les interactifs.

### Structure

- `lang="fr"`, lien d'évitement, `<main id="contenu" tabindex="-1">`.
- Pas de `h2` caché dans la sidebar : le `aria-label` du `nav` suffit.
- Entrées « À venir » regroupées dans un `<details>` replié, jamais
  présentées comme des liens ou des contrôles désactivés.
- Tableaux : `caption`, `scope`, conteneur scrollable focusable.
- Formulaires : champs obligatoires indiqués, erreurs associées
  (`aria-invalid`/`aria-describedby` fournis par Django 6.1), aides
  lisibles.
- Pages d'erreur 403/404/500 habillées et en français.

## Todolist

- [x] Tests de non-régression accessibilité (structure, formulaires, tableaux)
- [x] Socle CSS : échelle typographique, contrastes, focus, cibles, mouvement
- [x] `base.html`, header, footer, sidebar
- [x] Accueil : hero compact, accès rapides, comptes en tableau
- [x] Connexion, changement de mot de passe, fiche compte
- [x] Catalogue : recherche, tableaux, pagination, fiche notice
- [x] Suivi : liens, contenu Markdown, tableaux
- [x] Administration et personnalisation
- [x] Pages d'erreur 403/404/500
- [x] Déclaration d'accessibilité `/accessibilite/` + lien footer
- [ ] Audit final (clavier, zoom 200/400 %, contraste, lecteur d'écran)
- [x] `manage.py check`, `manage.py test`, `npm run build:css`
- [x] Documentation (`AGENTS.md`)

## Fait

- Échelle de texte accessible : corps 17 px, `text-sm` 16 px, `text-xs`
  14 px, titres 34/28/20 px ; interligne 1,65 sur le corps.
- Contrastes corrigés : hero en `blue-50` sur `blue-50`, textes gris
  foncés, bordure de champ `gray-500`, focus bleu 3 px, liens soulignés.
- Cibles cliquables : navigation, sidebar, footer, pagination et boutons
  à 44 px minimum ; soulignement des liens de contenu.
- `base.html` : `main#contenu` focusable et placé après la navigation
  (le lien d'évitement contourne réellement la sidebar), défilement
  compensé pour le header sticky ; respect de `prefers-reduced-motion`.
- Header : navigation qui se replie sur mobile, marque non tronquée,
  initiales décoratives, boutons accessibles.
- Sidebar : suppression du `h2` caché, entrées « À venir » regroupées
  dans un `<details>` replié, plus de `aria-disabled` sur un `span`.
- Accueil : hero compact, trois accès rapides, annuaire des comptes en
  tableau repliable, statistiques compactes.
- Formulaires : champs obligatoires signalés, résumé d'erreur en
  `role="alert"`, errorlists associées par Django, aide de saisie
  lisible, `partials/champ_formulaire.html` réutilisable.
- Tableaux : `caption`, `scope`, conteneurs `overflow-x-auto` focusables
  avec `role="region"` et libellé.
- Markdown : `scope="col"`, légende, wrapper scrollable, titres anglais
  marqués `lang="en"`, liens et code qui ne débordent plus.
- Pages d'erreur 403/404/500 et CSRF habillées, en français.
- Déclaration `/accessibilite/`, accessible sans connexion, liée en footer.
- Tests : `home/tests_accessibilite.py` et tests Markdown ajoutés.

## Vérification

- `./env/bin/python manage.py check` : OK.
- `./env/bin/python manage.py test` : 174 tests OK.
- `npm run build:css` : OK.
- Audit structurel automatisé sur 11 pages (accueil, catalogue,
  exemplaires, notice, suivi, détail de suivi, administration,
  personnalisation, fiche compte, accessibilité, connexion) :
  langue, `main`, un seul `h1`, hiérarchie de titres, IDs uniques,
  images avec `alt`, labels de champs, noms de liens/boutons,
  légendes et `scope` des tableaux, références ARIA : OK.
- Audit de contraste automatisé (texte visible, détails ouverts) :
  aucun écart AA détecté sur ces pages.
- Audit des cibles : aucune cible interactive sous 24 px hors liens
  inline ; les principales sont à 44 px.
- Test de reflow dans une iframe de 320 px : pas de débordement de page
  hors conteneurs de tableaux scrollables.
- Test de zoom texte 200 % (racine 34 px, viewport 640 px) : pas de
  débordement de page sur l'accueil, le catalogue, l'administration et
  la connexion.
- axe-core 4.10.2 (règles WCAG 2.0/2.1/2.2 A et AA) : 0 violation sur
  les 11 pages testées.
- Reste à faire pour une déclaration de conformité complète : audit
  manuel RGAA/WCAG (navigation clavier réelle, NVDA/VoiceOver, zoom
  navigateur 200/400 %, états hover/focus/erreur), vérification de la
  validité HTML, contact d'accessibilité et audit externe éventuel.
- Admin Django : hors périmètre, à traiter séparément si nécessaire.
