# 052 — Fiche auteur et liens depuis les notices

## Demande

Rendre les noms d'auteurs cliquables pour consulter leur fiche et lister les
documents liés, après vérification qu'aucune vue auteur n'existe encore.

## Objectif

- Nouvelle fiche auteur `/catalogue/auteurs/<legacy_author_id>/` dans l'app
  `catalogue`, rattachée à la permission existante `catalogue_notices`.
- Afficher le nom, les métadonnées utiles (prénom/complément, dates, lieu,
  ville, pays, ISNI, site web, renvoi `see`) et les notices liées.
- Réutiliser les modes Tableau / Cartes / Compacte, la pagination, le
  sélecteur 10/20/50 et les compteurs existants pour les notices liées.
- Rendre les auteurs cliquables dans les résultats et la fiche notice, en
  conservant la page d'origine via `next`.
- Tests d'accès, de rendu et de navigation.

## Todolist

- [x] Route, vue et déclaration d'accès/navigation de la fiche auteur.
- [x] Gabarit fiche auteur et partial des auteurs cliquables.
- [x] Généralisation de la barre de résultats pour la fiche auteur.
- [x] Retour adapté depuis une notice vers la fiche auteur.
- [x] Tests et vérifications complètes.

## Fait

- Route `catalogue:auteur_detail` (`/catalogue/auteurs/<legacy_author_id>/`)
  et vue `auteur_detail` : 404 si auteur inconnu, notices liées dédoublonnées
  via `Responsabilite`, tri titre + identifiant, pagination et préférences de
  taille de page/mode d'affichage réutilisées.
- Fiche `auteur_detail.html` : nom, prénom/complément (`nom_rejete`), dates,
  lieu, ville, pays, ISNI, site web sécurisé (`http(s)` uniquement), renvoi
  « Voir aussi » cliquable et section « Notices liées » avec états vides.
- Partial `lien_auteur.html` avec `relative z-10` pour rester cliquable
  au-dessus des overlays des cartes et de la liste compacte ; partial
  `auteurs_notice.html` utilisé dans le tableau, la liste compacte, les cartes
  et la fiche notice.
- Retour `next` conservé depuis les résultats et la fiche notice ; libellé
  « Retour à la fiche auteur » / « Retour à la notice » adapté.
- `barre_resultats.html` accepte une action d'affichage configurable ;
  `_redirection_resultats` accepte des arguments d'URL pour la fiche auteur.
- Vue ajoutée à `catalogue_notices` dans `acces_pages.py` et aux vues du
  module Catalogue / lien Notices dans `app/navigation.py`.
- CSS reconstruit avec les nouvelles classes (`z-10`, `break-all`).

## Vérification

- [x] `manage.py check` : aucun problème.
- [x] `manage.py makemigrations --check --dry-run` : aucune migration.
- [x] `ruff check .` : aucune erreur.
- [x] `npm run build:css` : CSS reconstruit.
- [x] `manage.py test` : 535 tests réussis (dont 14 tests auteur et 1 test
      de navigation).
