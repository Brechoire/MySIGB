# 068 — Widget « Retards » sous la sidebar du module Circulation

## Demande

Dans le module Circulation (y compris la page « Recherche emprunteur »),
afficher un petit module sous la sidebar indiquant combien de prêts sont
actuellement en retard, cliquable vers une page détaillant les adhérents
concernés, les documents et le nombre de jours de retard.

Précision : lorsqu'un compte est lié à une localisation (`Compte.site`), il ne
doit voir que les prêts en retard de cette localisation.

## Objectif

- Ajouter un widget compact de synthèse sous la sidebar, uniquement dans le
  module Circulation et uniquement si le compte peut consulter les prêts
  (`prets_consultation` ou superuser) : nombre de prêts en retard, adhérents
  distincts concernés, retard le plus long, lien « Voir les retards ».
- Lorsqu'un compte non-superuser est lié à une localisation (`Compte.site`),
  limiter strictement le widget, les statistiques et la page `/prets/retards/`
  aux prêts dont l'exemplaire dépend de cette localisation ; superusers et
  comptes sans localisation voient tous les sites.
- Réutiliser la page existante `/prets/retards/` (pas de nouvelle page ni de
  nouvelle permission) et l'enrichir d'un résumé chiffré.
- Lecture seule, sans modèle ni migration ; aucune donnée nominative dans le
  widget ; état « Aucun prêt en retard » quand tout est dans les délais.
- Hors périmètre : saisie de retours/relances/amendes, restriction par
  `Compte.site` des autres pages Prêts (`/prets/` en cours, historique par
  adhérent), notifications ou export.

## Todolist

- [x] Ajouter `statistiques_retards()` dans `prets/services.py` (une requête
      agrégée : nombre de retards, adhérents distincts, échéance la plus
      ancienne).
- [x] Ajouter le tag `stats_retards` (`prets/templatetags/prets_ui.py`) et le
      gabarit `prets/templates/prets/partials/widget_retards.html` (accessible,
      contrastes AA, icône + texte, lien `min-h-11`).
- [x] Intégrer le widget dans `templates/base.html` : calcul unique conditionné
      par module Circulation + droit `prets:retards` ; sous la sidebar en
      bureau, sous le menu repliable en mobile.
- [x] Restreindre widget et page Retards à la localisation du compte
      (`Compte.site`) pour les comptes non-superusers reliés : site imposé,
      paramètre d'URL ignoré, sélecteur remplacé par l'indication du compte,
      mention de périmètre dans le widget.
- [x] Enrichir `/prets/retards/` : trois indicateurs (périmètre du compte), tri
      par défaut « Retard le plus long », en-têtes de tableau adaptés ;
      conserver recherche, filtres, tris, pagination et droits.
- [x] Ajouter `@source "../../prets/templates";` dans `assets/css/input.css` et
      reconstruire `static/css/app.css`.
- [x] Écrire les tests service, widget (visible/absent, droits, requêtes,
      restriction par localisation), états vides et page retards.
- [x] Mettre à jour `AGENTS.md`, `README.md`, `VERSION`, `package.json`,
      `package-lock.json` (0.12.0) et ce plan.
- [x] Vérifier check, migrations, Ruff, suite complète, build CSS, navigateur
      (bureau/mobile) et Axe WCAG 2.2 AA.

## Fait

- `prets/services.py` : `statistiques_retards(aujourdhui=None, site_id=None)`
  agrège en une requête `Count("id")`, `Count("legacy_idempr", distinct=True)`
  et `Min("date_retour_prevue")` sur les échéances strictement antérieures au
  jour (échéance du jour, future ou nulle exclue), éventuellement filtrées sur
  `exemplaire__site_id`, et calcule `retard_max_jours`. `site_impose_pour(compte)`
  retourne le site du compte non-superuser authentifié, sinon `None` (superuser
  ou compte sans site). `lire_recherche` accepte `site_impose` et force alors
  la localisation (paramètre d'URL ignoré, non compté comme filtre actif).
- `prets/templatetags/prets_ui.py` : simple tag `stats_retards(compte)` limité
  au site imposé et filtre `localisation_restreinte`.
- `prets/templates/prets/partials/widget_retards.html` : carte sous la sidebar
  (rouge si retards, verte sinon), compteur, adhérents concernés, retard le plus
  long, mention de périmètre (« Tous sites », « Localisation du compte » ou
  « Localisation : Site »), lien vers `prets:retards` ; icône décorative
  `alerte`/`coche`, textes explicites, jamais la couleur seule.
- `templates/base.html` : chargement `acces`/`prets_ui`, calcul unique de
  `stats_retards` si module actif `circulation` et `user|peut_voir:"prets:retards"`
  (réutilise les stats de la vue retards) ; carte sous la sidebar en bureau,
  sous le menu repliable en mobile.
- `prets/views.py`, `prets/templates/prets/liste.html`,
  `prets/templates/prets/partials/table_prets.html` : `/prets/retards/` affiche
  prêts en retard, adhérents concernés et retard le plus long (périmètre du
  compte : tous sites ou localisation imposée), libellé de tri « Retard le plus
  long », colonne « Retard », légendes de tableau « prêts en retard » ; pour un
  compte lié à une localisation, le sélecteur de site est remplacé par
  l'indication du site du compte et les résultats sont limités à ce site.
- `assets/css/input.css` : source `prets/templates` ; `static/css/app.css`
  reconstruit.
- Tests `prets/tests.py` : 7 nouveaux tests (statistiques globales et par site,
  widget visible dans Circulation, absent sans droit Prêts, absent hors
  Circulation avec contrôle qu'aucune requête `prets_pret` n'est exécutée,
  restriction d'un compte lié à sa localisation avec tentative de
  contournement par l'URL/recherche, périmètre tous sites pour un compte sans
  localisation ou un superuser), complétés par les mises à jour des tests
  d'état vide et de la page retards enrichie ; suite complète à 668 tests.
- Documentation et version : `AGENTS.md`, `README.md`, `VERSION`,
  `package.json`, `package-lock.json` portés à 0.12.0.

## Vérification

- [x] `manage.py check` sans erreur ; `makemigrations --check --dry-run` :
      aucun changement.
- [x] `ruff check .` : tout passe.
- [x] `manage.py test` : 668 tests réussis.
- [x] `npm run build:css` : `static/css/app.css` reconstruit.
- [x] Navigateur (Playwright) à 1 440 px et 320 px sur `/adherents/`,
      `/prets/`, `/prets/retards/` : widget visible une fois (bureau sous la
      sidebar, mobile sous le menu), valeurs 1 242 prêts / 405 adhérents /
      3 979 jours pour un compte non lié, lien `/prets/retards/`, aucun
      débordement horizontal (`scrollWidth == innerWidth == 320`), widget
      au-dessus du contenu principal en mobile ; absent sur `/catalogue/` et
      pour un compte limité à `adherents_lecteurs` (aucun lien
      Prêts/Retards) ; avec un compte non-superuser lié à une localisation
      (`LE 36 - ANOR` : 218 prêts, 83 adhérents, 2 209 jours), widget et
      `/prets/retards/` limités à ce site, sélecteur remplacé par l'indication
      du compte, paramètre `site` ignoré.
- [x] Axe WCAG 2.2 AA (`wcag2a`, `wcag2aa`, `wcag21a`, `wcag21aa`, `wcag22a`,
      `wcag22aa`, `section508`) : 0 violation sur `/adherents/` (1 440 px et
      320 px), `/prets/` (1 440 px), `/prets/retards/` (1 440 px et 320 px),
      y compris `/prets/retards/?site=2` avec un compte lié à une localisation.
- [ ] Non vérifié : lecteur d'écran réel, appareil tactile physique, rendu
      `forced-colors` en conditions réelles.
