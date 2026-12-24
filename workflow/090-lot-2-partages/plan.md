# 090 — Lot 2 : partages et autorisations

## Demande

Analyser le cadrage `plan/` et réaliser uniquement le lot 2 décrit dans
`plan/lot-02-partages.md` : partages par compte, groupe ou site, rôles
cumulés, contrôle serveur et permission intersites explicite dans les groupes.

## Objectif

Permettre au propriétaire d'un panier d'exemplaires de le partager avec des
comptes, des groupes ou des sites en choisissant un rôle, tout en garantissant
un contrôle d'accès recalculé à chaque requête : un partage n'accorde jamais
de droit sur le catalogue, et les quatre niveaux (Lecteur, Contributeur,
Gestionnaire, Propriétaire) limitent strictement les actions disponibles.

## Analyse

- Prérequis : lot 1 livré (`paniers` avec `Panier`, `LigneExemplaire`, vue
  privée, ajout idempotent). Le cadrage comporte 15 lots ; seuls les partages
  et autorisations sont dans ce lot.
- Un `PartagePanier` vise exactement un destinataire : un compte, un groupe ou
  un site (`CheckConstraint`), avec unicité par couple panier/destinataire
  (`UniqueConstraint` partielles). Une seule ligne par attribution.
- Rôle effectif : le propriétaire a toujours `proprietaire` ; sinon le rôle le
  plus élevé parmi les partages directs du compte, des groupes du compte et du
  site du compte (`Compte.site`). Un compte sans site ne reçoit aucun partage
  par site. Le rôle est recalculé à chaque requête, sans cache.
- Un partage de niveau `proprietaire` délègue la gestion des partages et la
  suppression du panier ; le propriétaire d'origine reste propriétaire. Les
  autres rôles sont strictement limités à leur niveau.
- Les comptes inactifs n'obtiennent aucun rôle. Les superusers ne contournent
  pas la confidentialité des paniers : ils n'accèdent qu'à leurs paniers et
  aux paniers partagés avec eux.
- Accès aux vues : 404 si le panier n'est pas accessible (pour ne pas révéler
  son existence), 403 si le rôle est insuffisant. La permission de page
  `paniers_consultation` reste contrôlée par le middleware ; aucun partage
  n'accorde de permission de page catalogue ni le droit de modifier une fiche.
- Actions existantes : `detail` dès Lecteur ; `modifier` dès Gestionnaire ;
  `ajouter_exemplaire` dès Contributeur ; `supprimer` réservé au rôle
  Propriétaire. Nouvelle gestion des partages réservée au rôle Propriétaire,
  avec vues POST distinctes pour ajouter, modifier le rôle et retirer.
- Permission transversale : permission Django explicite
  `paniers.modifier_exemplaires_intersites` (« Modifier les exemplaires de
  tous les sites ») déclarée sur `Panier`, exposée dans le formulaire Groupes
  via un champ dédié validé contre des permissions strictement autorisées ;
  les permissions étrangères restent préservées. Réservé aux superusers.
- Le formulaire d'ajout de partage exclut le propriétaire, les comptes inactifs
  et les destinataires déjà partagés ; les partages existants vers un compte
  devenu inactif restent visibles et retirables. Toute modification de partage
  actualise `Panier.modifie_le`.
- Interface : index listant aussi les paniers partagés avec le rôle et le
  propriétaire ; détail affichant le rôle et les actions autorisées ; page de
  gestion des partages accessible et sans JavaScript ; ajout au panier
  proposant les paniers où le compte est au moins Contributeur.
- Version : `0.27.0` (nouvelle fonctionnalité après le lot 1 en `0.26.0`).

## Todolist

- [x] Créer la branche `090-lot-2-partages` et ce plan de suivi.
- [x] Ajouter les modèles `RolePanier`, `PartagePanier`, la permission
  `modifier_exemplaires_intersites`, les contraintes et la migration.
- [x] Implémenter les services de rôle effectif, paniers accessibles, rôles
  minimum et gestion des partages, avec requêtes constantes.
- [x] Ajouter les formulaires d'ajout/modification de partage et étendre le
  formulaire Groupes à la permission transversale explicite.
- [x] Étendre les vues et URLs : index partagé, détail avec rôle, actions
  selon le rôle, gestion des partages avec POST distincts et CSRF.
- [x] Ajouter les gabarits de gestion des partages et adapter les gabarits
  index, détail, formulaire et ajout ; mettre à jour la navigation.
- [x] Ajouter et adapter les tests (modèles, rôles, cumul, révocation,
  changement de site, comptes inactifs, personnel sans privilège, CSRF,
  confidentialité, permissions, SQL, accessibilité).
- [x] Mettre à jour `AGENTS.md`, `VERSION`, `package.json`,
  `package-lock.json` et vérifier le CSS.
- [x] Exécuter les vérifications complètes et consigner les résultats réels.

## Fait

### Modèles et services

- `paniers/models.py` :
  - `RolePanier` : `lecteur`, `contributeur`, `gestionnaire`, `proprietaire`.
  - `PartagePanier` : panier, rôle, cible unique nullable (`compte`, `groupe`,
    `site`) avec `CheckConstraint` de cible unique et de rôle livré, unicité
    partielle par `(panier, compte)`, `(panier, groupe)`, `(panier, site)`,
    `clean()/save()` et libellés de cible.
  - `Panier.Meta.permissions` : `modifier_exemplaires_intersites`
    (« Modifier les exemplaires de tous les sites ») ; aucune exposition dans
    l'admin Django.
  - Migration `paniers/migrations/0002_alter_panier_options_partagepanier.py`.
- `paniers/services.py` : `paniers_accessibles()` annote le rôle effectif en
  SQL (sous-requête `Case`/`Subquery` ordonnée par rang, sans cache) ;
  `role_effectif()`, `role_suffisant()`, `roles_au_moins()`,
  `paniers_ajoutables()`, `paniers_modifiables()`, `paniers_supprimables()`,
  `partages_panier()`, `partages_tries_panier()`, `ajouter_partage()`,
  `modifier_role_partage()`, `supprimer_partage()` ; ces trois dernières
  valident en transaction et mettent à jour `Panier.modifie_le`.

### Formulaires, vues et accès

- `paniers/forms.py` : `PanierChoiceField` (libellé du panier partagé avec
  propriétaire et rôle), `AjouterExemplaireForm` limité aux paniers
  `Contributeur` ou plus, `PartagePanierForm` (un seul destinataire par
  `compte:<id>`/`groupe:<id>`/`site:<id>`, rôles validés) et
  `ModifierPartageForm`.
- `paniers/views.py` et `paniers/urls.py` :
  - `index` liste les paniers accessibles avec leur rôle annoté ;
  - `detail` exige Lecteur et expose rôle/actions ;
  - `modifier` exige Gestionnaire ; `supprimer` exige Propriétaire ;
  - `ajouter_exemplaire` exige au moins Contributeur et propose uniquement
    les paniers accessibles correspondants (création d'un panier toujours
    possible) ;
  - `/paniers/<id>/partages/` (`partages`) exige Propriétaire ;
    `ajouter_partage`, `modifier_partage` et `supprimer_partage` sont des vues
    POST distinctes avec CSRF ;
  - panier non accessible : 404 (même pour un superuser) ; rôle insuffisant :
    403 ; toutes les vues sont en `@never_cache`.
- `paniers/acces_pages.py` : les vues de partage rejoignent la page
  `paniers_consultation` ; `PERMISSIONS_TRANSVERSALES` déclare la permission
  intersites. `app/navigation.py` reconnaît les vues de partage pour l'état
  actif du lien « Voir le panier ».

### Permission transversale et groupes

- `acces/services.py` : chargement générique des `PERMISSIONS_TRANSVERSALES`
  déclarées dans les `<app>/acces_pages.py`, résolution des `Permission`
  explicites (`permissions_transversales()`,
  `permissions_transversales_qs()`), sans exposer d'autres droits.
- `acces/forms.py`, `acces/views.py`, gabarits `groupe_form.html` et
  `groupe_detail.html` : champ dédié « Permissions transversales » (services
  validés contre la liste déclarée), préselection à la modification,
  affichage sur la fiche groupe, préservation des permissions étrangères lors
  de l'enregistrement. Les écrans restent réservés aux superusers actifs.

### Interface et documentation

- `paniers/templates/paniers/index.html` : rôle et propriétaire des paniers
  partagés ; `detail.html` : rôle, actions conditionnelles et état vide adapté ;
  `form.html`, `ajouter.html`, `confirmer_suppression.html` : formulations
  mises à jour ; nouveau `partages.html` : formulaire d'ajout, liste avec
  modification/retrait, tableau accessible des niveaux de partage.
- `acces/templates/acces/groupe_form.html` et `groupe_detail.html` : section
  des permissions transversales.
- `AGENTS.md` : conventions `paniers`, `PartagePanier`, rôles et permission
  transversale ; `VERSION`, `package.json`, `package-lock.json` : `0.27.0`.
- `static/css/app.css` : aucun changement pour ce lot (build Tailwind des
  gabarits du lot identique octet pour octet au CSS de `main`).

## Vérification

- **Fonctionnalités et composants réutilisés** : `base.html`, partials
  `messages.html`, `pagination.html`, `icone.html`, helpers d'accès
  (`utilisateur_peut_voir_vue`, `donner_acces`, `superuser_requis`), services
  et formulaires existants des paniers et des groupes. Aucun JavaScript ni
  dépendance ajoutés.
- **Risques de requêtes N+1** : rôle effectif calculé par sous-requête SQL
  dans `paniers_accessibles()` ; cibles des partages chargées par
  `select_related("compte", "groupe", "site")` ; propriétaire des paniers et
  relations d'exemplaires déjà préchargés ; formulaires de rôle par partage
  sans requête ; tests `CaptureQueriesContext` sur 1 vs 13 paniers partagés
  et 1 vs 13 partages : nombre constant.
- **Nombre de requêtes SQL mesuré** (client de test, données synthétiques) :
  - index avec 1 puis 13 paniers accessibles partagés : 7 requêtes dans les
    deux cas (budget ≤ 7) ;
  - détail avec 1 puis 13 partages : 7 requêtes dans les deux cas
    (budget ≤ 7) ;
  - page de gestion des partages avec 1 puis 13 partages : 13 requêtes dans
    les deux cas (budget ≤ 13).
  - Les budgets des tests existants du lot 1 restent verts (`paniers.tests`).
- **Pagination et gestion des volumes** : index et lignes du panier restent
  paginés par 20 avec ordre stable et compteurs agrégés ; la liste des
  partages est volontairement non paginée (volume borné par les comptes,
  groupes et sites destinataires d'un panier, sans requête par ligne).
- **Index** : contraintes uniques partielles par cible et index de clé
  étrangère `panier_id` sur `PartagePanier` ; `QuerySet.explain()` sur
  `paniers_accessibles()` confirme l'utilisation de
  `paniers_partagepanier_panier_id_*` dans la sous-requête de rôle. Aucun
  index supplémentaire non mesuré.
- **Cache** : aucune mise en cache des rôles ni des données ; toutes les vues
  sont en `@never_cache` ; le rôle est recalculé à chaque requête (révocation
  de groupe, changement de site et suppression de partage prises en compte
  immédiatement).
- **Rafraîchissement partiel avec HTMX** : non applicable ; formulaires et
  navigation classiques fonctionnant sans JavaScript.
- **Accessibilité et navigation clavier** : page de partages avec labels
  associés, `aria-describedby`, erreurs `role="alert"`, tableau avec
  `caption`, `th scope`, région scrollable focusable, actions en formulaires
  distincts ; `aria-current` du lien « Voir le panier » actif sur la page de
  partages ; tests structurels ajoutés. Vérification manuelle navigateur,
  clavier et lecteur d'écran non réalisée dans cette session.
- **Permissions et confidentialité** : page `paniers_consultation` requise,
  panier non accessible en 404 (superuser compris), rôle insuffisant en 403,
  comptes inactifs sans rôle, personnel sans page refusé même partagé, CSRF
  testé sur les trois actions de partage, aucune donnée nominative
  supplémentaire, aucun droit de modification de notice accordé par partage,
  permission intersites réservée aux groupes gérés par le superuser et
  permissions étrangères préservées.
- **Tests ajoutés ou modifiés** :
  - `paniers/tests_partages.py` : 41 tests (modèles/contraintes, rôles directs,
    groupe, site, cumul, révocation, changement de site, comptes inactifs,
    superuser, accès direct par les quatre rôles, ajout, gestion des partages,
    CSRF, POST-only, confidentialité, permission, accessibilité, requêtes).
  - `acces/tests_ui.py` : 4 tests ajoutés (création avec permission
    transversale, exposition limitée, refus d'une permission étrangère,
    présélection/retrait/ajout en modification).
  - `acces/tests.py` : liste des vues `paniers_consultation` mise à jour et
    test de résolution des permissions transversales.
- **Commandes exécutées et résultats obtenus** :
  - `./env/bin/python manage.py check` : « System check identified no issues
    (0 silenced). »
  - `./env/bin/python manage.py makemigrations --check --dry-run` : « No
    changes detected ».
  - `./env/bin/python manage.py migrate` : migration
    `paniers.0002_alter_panier_options_partagepanier` appliquée.
  - `./env/bin/python manage.py test paniers.tests_partages` : 41 tests
    réussis.
  - `./env/bin/python manage.py test acces.tests_ui` : 26 tests réussis.
  - `./env/bin/python manage.py test` sur une copie isolée `main` + lot 2
    (sans les modifications concurrentes du module Administration) : 863
    tests réussis.
  - `./env/bin/ruff check .` : « All checks passed! ».
  - `npm run build:css` : build réussi ; copie isolée `main` + gabarits du lot
    comparée octet pour octet au CSS de base : identique (aucun CSS à
    committer pour ce lot).
  - `git diff --check` : aucune erreur d'espacement.
- **Limites et vérifications restant à effectuer** :
  - contrôle visuel réel dans un navigateur (bureau/mobile), parcours clavier
    et lecteur d'écran à effectuer après lancement ;
  - modification en masse des exemplaires, pointage, scan, exports,
    transferts, reprise PMB et autres types de paniers : lots ultérieurs ;
    la permission intersites est déclarée et attribuable mais son contrôle
    métier sera consommé par les lots de modification ;
  - aucun test sur PostgreSQL ni sur un déploiement réel : la CI locale porte
    sur SQLite ;
  - aucun push ni PR n'a été effectué dans cette demande.
