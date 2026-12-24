# 093 — Lot 4 : reprise PMB et attribution

## Demande

Analyser le cadrage `plan/` et réaliser uniquement le lot 4 décrit dans
`plan/lot-04-import-pmb.md` : commande `import_pmb_paniers`, reprise des
paniers d'exemplaires PMB, validation des propriétaires et partages par un
superadministrateur, provenance unique.

## Objectif

Reprendre les paniers d'exemplaires (`caddie.type = EXPL`) du dump PMB sans
importer les autres types, en simulation par défaut, puis les isoler en
attente dans l'administration pour que le superadministrateur corrige le
propriétaire proposé, ajuste les partages proposés au niveau Contributeur et
valide transactionnellement la création du panier local, de ses lignes et de
sa provenance unique.

## Analyse

- Tables PMB observées dans le dump local : `caddie` (idcaddie, name, type,
  comment, autorisations, autorisations_all, creation_user_name, …) et
  `caddie_content` (caddie_id, object_id, content, blob_type, flag). Pour
  `type = EXPL`, `object_id` référence `exemplaires.expl_id` (→
  `Exemplaire.legacy_expl_id`) et `flag = '1'` marque une ligne pointée.
  Les types `NOTI` et `BULL` sont comptés mais ignorés.
- Le dump local contient 130 paniers : 50 `EXPL`, 79 `NOTI`, 1 `BULL`.
- Propriétaire proposé : rapprochement du libellé `creation_user_name`
  normalisé (HTML/entités retirés, accents/casse/espaces normalisés) avec le
  nom complet `prénom nom` ou `nom prénom` des comptes non-superusers. Un seul
  compte actif = proposition ; libellé vide, aucun ou plusieurs comptes,
  compte inactif = aucun propriétaire proposé avec motif conservé.
- Partages proposés : identifiants de `autorisations` (séparés par espaces)
  rapprochés de `Compte.legacy_userid` ; chaque compte actif trouvé est
  proposé au niveau Contributeur, hors propriétaire proposé. Les identifiants
  inconnus/inactifs sont comptés.
- Staging : nouveau modèle `PanierPMBEnAttente` (source + identifiant PMB
  uniques, nom/commentaire assainis, lignes JSON `legacy_expl_id`/`pointe`,
  compteurs, complétude, propriétaire proposé, motif, comptes proposés).
  Un panier reste incomplet si des références d'exemplaires sont introuvables ;
  il ne peut pas être validé comme complet.
- Provenance : nouveau modèle `ProvenancePanier` (source, legacy_id uniques,
  lien OneToOne nullable vers `Panier`). Conservée après suppression locale du
  panier pour empêcher toute réapparition ; l'import ignore les paniers déjà
  validés ou déjà en attente (mise à jour de l'attente si réimport avant
  validation).
- Validation superadministrateur : écran `/administration/paniers-pmb/`
  (liste des attentes) et `/administration/paniers-pmb/<id>/` (correction du
  propriétaire actif non-superuser et du rôle de chaque compte proposé).
  La validation crée panier, lignes (pointages conservés, `pointe_le` daté),
  partages et provenance dans une transaction, puis supprime l'attente. En cas
  d'échec, rien n'est créé et l'attente reste disponible.
- Commande `import_pmb_paniers` : réutilise `catalogue/parsing.py` en flux,
  simulation par défaut, `--apply`, `--limite`, `--rejets` (journal local sans
  valeur nominative), sortie limitée à des compteurs par type/lignes/pointage
  et aux motifs de rejet sans nom ni commentaire.
- Version : `0.29.0`.

## Todolist

- [ ] Créer la branche `093-lot-4-reprise-pmb` et ce plan de suivi.
- [ ] Ajouter les modèles `PanierPMBEnAttente`, `ProvenancePanier`, les
  contraintes et la migration.
- [ ] Ajouter le module de préparation/validation (normalisation des noms,
  résolution propriétaire/partages, validation transactionnelle).
- [ ] Créer la commande `import_pmb_paniers` (extraction en flux, simulation,
  `--apply`, `--limite`, `--rejets`).
- [ ] Ajouter les écrans d'administration des paniers PMB en attente et la
  navigation/tableau de bord.
- [ ] Ajouter les tests (commande, modèles, propriétaire ambigu/inactif,
  références manquantes, reprise, double import, validation, permissions,
  confidentialité des sorties).
- [ ] Mettre à jour `AGENTS.md`, `COMMANDES.md`, la page des commandes
  d'import, `VERSION`, `package.json`, `package-lock.json` et le CSS si
  nécessaire.
- [ ] Exécuter les vérifications et consigner les résultats réels.

## Fait

### Modèles et services

- `paniers/models.py` : `SourcePanierPMB` (`caddie`), `MotifProprietairePMB`
  (`propose`, `vide`, `ambigu`, `inactif`, `introuvable`),
  `PanierPMBEnAttente` (source + `legacy_id` uniques, nom/commentaire, lignes
  JSON `legacy_expl_id`/`pointe`, compteurs, complétude, propriétaire proposé,
  motif, comptes proposés) et `ProvenancePanier` (source + `legacy_id` uniques,
  `OneToOneField` nullable vers `Panier` en `SET_NULL`). Migration
  `paniers/migrations/0003_panierpmbenattente_provenancepanier.py`.
- `paniers/import_pmb.py` : nettoyage HTML/entités des noms et commentaires,
  normalisation des noms (accents, casse, espaces, apostrophes), index des noms
  complets `prénom nom` / `nom prénom`, suggestion de propriétaire unique actif
  ou motif, résolution des comptes `autorisations` par `legacy_userid` (activité
  et superusers contrôlés), rôles proposés, et `valider_attente_pmb()` :
  contrôle du propriétaire actif non-superuser, complétude et revalidation des
  exemplaires, création transactionnelle du `Panier`, des `LigneExemplaire`
  (pointages conservés, `pointe_le` daté), des `PartagePanier`, de la
  `ProvenancePanier`, puis suppression de l'attente. Un panier incomplet ou une
  provenance existante est refusé sans écriture partielle.

### Commande d'import

- `paniers/management/commands/import_pmb_paniers.py` : extraction en flux avec
  `catalogue/parsing.py` des tables `caddie` et `caddie_content` uniquement ;
  `type = EXPL` retenu, `NOTI`/`BULL`/autres comptés et ignorés ; `object_id`
  rapproché de `Exemplaire.legacy_expl_id` ; `flag = '1'` = ligne pointée ;
  simulation par défaut, `--apply`, `--limite` (paniers EXPL), `--rejets`
  (journal local sans valeur nominative). Compteurs par type, lignes
  pointées/non pointées, références manquantes, motifs de propriétaire et
  autorisations ; réimport : mise à jour des attentes non validées, ignorance
  des paniers déjà validés ou supprimés localement via la provenance.
- `paniers/templates/paniers/` : aucun changement nécessaire pour les paniers
  utilisateurs ; les nouveaux gabarits d'administration sont dans
  `administration_en_attente.html` et `administration_valider.html`.

### Administration et navigation

- `paniers/views.py`, `paniers/urls_administration.py`, `app/urls.py` :
  `paniers_admin:en_attente` (`/administration/paniers-pmb/`) et
  `paniers_admin:valider` (`/administration/paniers-pmb/<id>/`), réservés aux
  superusers actifs via `superuser_requis`, en `@never_cache` ; la validation
  expose le propriétaire actif, les rôles modifiables des comptes proposés,
  bloque les paniers incomplets et journalise les erreurs de formulaire.
- `paniers/acces_pages.py` : vues ajoutées à `VUES_EXCLUES` (hors `PageAcces`).
- `app/navigation.py`, `home/templates/home/administration.html` : lien sidebar
  « Paniers PMB en attente », carte sur le tableau de bord, commande
  `import_pmb_paniers --apply` ajoutée à la liste ordonnée des imports PMB.
- `acces/tests.py` et `home/tests_navigation.py` : listes attendues actualisées
  (vues exclues et commandes d'import).
- Documentation : `AGENTS.md`, `COMMANDES.md` ; `VERSION`, `package.json`,
  `package-lock.json` passent à `0.29.0` ; CSS reconstruit.

## Vérification

- **Fonctionnalités et composants réutilisés** : `catalogue/parsing.py`,
  `superuser_requis`, modèle `Panier`/`LigneExemplaire`/`PartagePanier`,
  helpers de messages, partial de champ formulaire, navigation et cartes
  d'administration existantes.
- **Risques de requêtes N+1** : la liste des attentes utilise
  `select_related("proprietaire_propose")` ; la commande charge les comptes et
  les exemplaires en une requête par lot (map en mémoire) ; la validation
  charge attente, exemplaires et comptes en requêtes groupées, puis écritures
  en lots (`bulk_create`) dans une transaction ; aucun accès base dans les
  boucles de gabarits.
- **Nombre de requêtes SQL** : aucune requête par ligne dans l'import
  (comptes/exemplaires chargés une fois avant la boucle des paniers) ; la page
  de validation fait une requête attente + une requête comptes proposés, et
  la validation une lecture verrouillée de l'attente, une lecture des
  exemplaires, une lecture des comptes, puis des insertions groupées.
- **Pagination et gestion des volumes** : la liste des attentes est prévue
  pour les volumes du réseau (50 paniers `EXPL` dans le dump local) ; les
  lignes sont stockées en JSON compact et dédupliquées par `legacy_expl_id` ;
  l'extraction en flux ne conserve pas les lignes des types ignorés.
- **Index et contraintes** : contraintes uniques `(source, legacy_id)` sur
  `PanierPMBEnAttente` et `ProvenancePanier`, index de clé étrangère sur
  `proprietaire_propose` ; contraintes de source livrée.
- **Cache** : vues d'administration en `@never_cache` ; aucune mise en cache
  des paniers ou suggestions ; les attentes restent en base jusqu'à validation.
- **Rafraîchissement partiel avec HTMX** : non applicable ; formulaire
  classique de validation avec messages et redirection.
- **Accessibilité et navigation clavier** : cartes de synthèse, liens
  explicites, formulaire de validation avec labels associés aux sélections de
  rôle, erreurs `role="alert"`, navigation Administration active ; contrôle
  manuel navigateur non réalisé dans cette session.
- **Permissions et confidentialité** : écrans d'administration réservés aux
  superusers actifs (anonyme redirigé, staff 403), vues hors `PageAcces` ;
  propriétaire doit être actif et non-superuser ; aucune provenance ni
  validation pour une attente incomplète ; aucune valeur nominative dans la
  sortie de commande ni dans `--rejets` ; les lignes/pointages et partages
  ne sont créés qu'après validation explicite ; la provenance survit à la
  suppression locale du panier sans le recréer.
- **Tests ajoutés ou modifiés** :
  - `paniers/tests_lot4.py` : 15 tests (simulation, compteurs, types ignorés,
    limites, rejets sans valeur, propriétaires proposés/ambigus/inactifs/vides,
    autorisations, validation, références manquantes/correction, avoir
    provenance, réimport après changements locaux et suppression, contraintes,
    accès et écrans d'administration, validation, refus).
  - `home/tests_navigation.py` et `acces/tests.py` : attentes de commandes et
    vues exclues mises à jour.
- **Commandes exécutées et résultats obtenus** :
  - `./env/bin/python manage.py check` : OK.
  - `./env/bin/python manage.py makemigrations --check --dry-run` : « No
    changes detected ».
  - `./env/bin/python manage.py test home.tests_navigation
    paniers.tests_lot4` : 44 tests réussis.
  - `./env/bin/ruff check .` : « All checks passed! ».
  - `npm run build:css` : CSS reconstruit.
  - `./env/bin/python manage.py migrate` : migration `paniers.0003` appliquée
    sur la base locale.
  - Simulation sur dump réel (`import_pmb_paniers --source=sql/...`, sans
    `--apply`) : `caddie` lus=130, `EXPL`=50, `NOTI`=79, `BULL`=1 ; lignes
    EXPL uniques=13786 (pointées=1747, non pointées=12039, brutes=13814,
    invalides=28, références manquantes=28) ; propriétaires proposés=34,
    vides=13, ambigus=0, inactifs=0, introuvables=3 ; autorisations
    proposées=110 ; `a_creer=50`, `crees=0`, mode dry-run sans écriture.
  - Suite complète `./env/bin/python manage.py test` : 902 tests réussis.
- **Limites et vérifications restant à effectuer** :
  - contrôle visuel navigateur (bureau/mobile) non réalisé ;
  - aucun test PostgreSQL ni déploiement réel (SQLite en local/CI) ;
  - les autres types PMB (`NOTI`, `BULL`, adhérents) restent comptés/ignorés
    jusqu'à leurs lots dédiés ;
  - aucun push ni PR réalisé dans cette demande.
