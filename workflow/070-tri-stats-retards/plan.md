# 070 — Statistiques filtrées et tri par en-têtes sur les prêts en retard

## Demande

Sur `/prets/retards/`, lorsqu'un superadmin choisit une localisation (ou une
recherche), les indicateurs doivent afficher le nombre total de documents en
retard correspondant à cette sélection. Les en-têtes du tableau (Adhérent,
Document, Exemplaire, Prêté le, Retour prévu, Retard) doivent permettre de
trier au clic par ordre croissant ou décroissant.

## Objectif

- Calculer les trois indicateurs de `/prets/retards/` sur le queryset filtré
  par la recherche, la localisation et la localisation imposée au compte, au
  lieu des chiffres globaux indépendants des critères.
- Conserver le widget de la sidebar sur le périmètre global du compte
  (`widget_retards`), distinct des indicateurs filtrés de la page.
- Rendre triables les en-têtes de colonnes des listes de prêts (page retards et
  prêts en cours) avec `tri` + `sens=asc|desc` : lien GET conservant les
  critères, pagination remise à zéro, `aria-sort`, flèche et texte sr-only,
  lien d'inverse sur la colonne active.
- Supporter les tris `adherent`, `titre`, `exemplaire`, `date_pret`,
  `echeance` et `retard` (retard croissant = plus court d'abord) ; conserver
  les valeurs `tri` existantes et le tri par défaut `echeance` asc.
- Retirer le sélecteur « Trier par » devenu redondant et guider l'utilisateur
  par un texte « Cliquez sur un en-tête de colonne… ».
- Aucun changement de modèle ni de permission.

## Todolist

- [x] Étendre `prets/services.py` : `TRIS` par sens, `SENS_DEFAUT`,
  `liens_tri`, `sens` dans `RecherchePrets`/`lire_recherche`, tri
  `exemplaire`/`retard`, `chiffres_retards(queryset)`.
- [x] Adapter `prets/views.py` pour calculer `stats_retards` sur le queryset
  filtré et exposer `sens`/`liens_tri`.
- [x] Adapter `templates/base.html` pour utiliser `widget_retards` sans écraser
  les statistiques filtrées de la page.
- [x] Mettre à jour `prets/templates/prets/liste.html` (indicateurs filtrés,
  suppression du sélecteur de tri, liens de réinitialisation) et créer
  `prets/templates/prets/partials/entete_colonne.html` + adaptation de
  `table_prets.html`.
- [x] Mettre à jour et compléter `prets/tests.py` : statistiques filtrées
  (site, recherche, superadmin), tris asc/desc par colonne, tri retard, liens
  d'en-tête conservant les critères et pagination, en-têtes non triables sur
  l'historique adhérent, contexte widget séparé.
- [x] Mettre à jour `AGENTS.md`, `README.md`, la version (`0.14.0`) et ce plan.
- [x] Vérifier check, migrations, Ruff, suite complète, build CSS, navigateur
  bureau/mobile et Axe WCAG 2.2 AA.

## Fait

- `prets/services.py` : `TRIS` indexé par sens (`asc`/`desc`) pour
  `echeance`, `adherent`, `titre`, `exemplaire`, `date_pret`, `retard` ;
  `SENS_DEFAUT` (`date_pret` desc pour retrouver l'ancien comportement) ;
  `lire_recherche` valide `sens` ; `liens_tri` produit cible, `aria-sort` et
  sens suivant ; `chiffres_retards(prets)` agrège un queryset déjà filtré et
  `statistiques_retards` l'utilise.
- `prets/views.py` : `stats_retards = chiffres_retards(prets)` en mode retard
  sur le queryset filtré ; contexte `sens` et `liens_tri`.
- `templates/base.html` : le tag `stats_retards user` alimente `widget_retards`
  (périmètre du compte, inchangé) ; les statistiques de page ne sont plus
  écrasées.
- `prets/templates/prets/liste.html` : paragraphe d'explication selon les
  critères actifs, grille de formulaire adaptée sans « Trier par », textes
  d'aide au tri, réinitialisation incluant `sens`, inclusion du tableau avec
  `triable=True`.
- `prets/templates/prets/partials/entete_colonne.html` : `<th scope="col">`
  avec `aria-sort`, lien `{% querystring tri=... sens=... page=None %}`, flèche
  selon l'état et texte sr-only explicite ; `table_prets.html` l'utilise pour
  Adhérent, Document, Exemplaire, Prêté le, Retour prévu et Retard (mode
  retard), statique sur l'historique adhérent.
- Tests `prets/tests.py` : mise à jour des tests widget/localisation/état vide
  et nouveaux tests `test_tri_retard_croissant_decroissant`,
  `test_entetes_triables_et_liens`, extensions de `test_tris` et des tests de
  statistiques filtrées.
- Ajustement suite contrôle mobile : `class="relative"` sur les `<th>` triables
  pour que le texte `.sr-only` reste confiné au conteneur de défilement du
  tableau et ne crée pas de débordement horizontal de page à 320 px.

## Vérification

- [x] `manage.py check` sans erreur ; `makemigrations --check --dry-run` :
      aucun changement.
- [x] `ruff check .` : tout passe.
- [x] `manage.py test` : 682 tests réussis.
- [x] `npm run build:css` : `static/css/app.css` reconstruit.
- [x] Navigateur (Playwright) sur `/prets/retards/?site=3` (Glageon, superadmin) :
      indicateurs filtrés `23` prêts en retard, `11` adhérents concernés,
      `1323 jours`, barre `Prêts 1 à 20 sur 23`, widget sidebar toujours global
      (`1242`, « Tous sites ») ; plus de sélecteur « Trier par » ; en-têtes
      `aria-sort="ascending"` sur Retour prévu au chargement, clic Adhérent →
      `tri=adherent&sens=asc` et lien suivant `?site=3&tri=adherent&sens=desc`,
      première ligne réordonnée ; 320 px : `scrollWidth == innerWidth == 320` ;
      Axe WCAG 2.2 AA : 0 violation (1 440 px et 320 px).
- [ ] Non vérifié : lecteur d'écran réel, appareil tactile physique, rendu
      `forced-colors` en conditions réelles.
