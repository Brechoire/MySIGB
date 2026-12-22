# 072 — Circulation des périodiques : socle, import et gestion

## Demande

Installer le système de périodique dans MySIGB à partir de la page PMB
« Circulation → Périodiques » (capture fournie) : analyser son fonctionnement
(scan du code-barres, filtres, résultats par localisation, impression), puis
mettre en place la page et la gestion des circulations. Pour la localisation,
appliquer le même principe que dans MySIGB : un superuser voit toutes les
localisations ; un compte de médiathèque est limité à la localisation de son
compte (exemple : compte `anor` / site `LE 36 - ANOR`).

## Analyse de la page PMB

- **Source des lignes** : `serialcirc_expl` (un suivi actif par exemplaire de
  bulletin), joint à `exemplaires` (code-barres `expl_cb`, localisation
  `expl_location`), `bulletins` (numéro, période, notice mère), `serialcirc`
  (liste de circulation rattachée à un abonnement `abts_abts` via
  `num_serialcirc_abt`), et `abts_abts` pour le nom d'abonnement.
- **Listes par classement** : `alert` (liste virtuelle en attente d'alerte),
  `to_be_circ` (à faire circuler), `in_circ` (en circulation), `in_late`
  (retard), `no_ret_circ` (circulation sans retour). Les demandes de
  reproduction (`serialcirc_copy`) et de réservation (`serialcirc_circ` avec
  `hold_asked`) sont des listes séparées.
- **Colonnes affichées** : sélection, Période (`mention_date`), Périodique
  (titre de la notice mère), Numéro, Abonnement, Code-barres exemplaire,
  Destinataire(s) (étape courante ou liste ordonnée), Actions. Tri par défaut
  sur la date de parution décroissante, regroupement par classement.
- **Filtres** : Localisation (`expl_location`, seulement si
  `$pmb_lecteurs_localises`), Abonnements actifs (statut de bulletinage actif),
  Périodiques (notices mères ayant un abonnement). Boutons Appliquer /
  Réinitialiser.
- **Scan** : recherche `serialcirc_expl` par `exemplaires.expl_cb` exact ;
  affiche la ligne et ses actions, sinon « Ce document n'est pas en
  circulation ». Le scan ignore les filtres abonnement/périodique en cours.
- **Actions** : « Imprimer la liste de circulation » (pour `to_be_circ`, elle
  démarre la circulation : `state_circ=1`, date de début, premier destinataire),
  actions par ligne Annuler / Rappeler / Exiger la transmission / Retourner /
  Supprimer ; actions de sélection « Imprimer les listes des bulletins cochés »
  (`to_be_circ`, `in_circ`, `no_ret_circ`), « Retourner les bulletins
  sélectionnés » (`in_circ`), « Supprimer les sans retour sélectionnés »
  (`no_ret_circ`).
- **Localisation PMB** : PMB filtre sur `expl_location` avec comme valeur par
  défaut `$deflt_docs_location` (paramètre global), pas le site du compte
  connecté. MySIGB reprend le principe déjà en place pour les retards :
  localisation imposée par `Compte.site` pour un non-superuser rattaché.
- **État du dump local (`sql/base_22_12_2026.sql`)** : `abts_abts` = 0 ligne,
  `serialcirc*` = 0 ligne, `exemplaires.expl_abt_num` = 0 sur 85 649
  exemplaires. En revanche 5 881 bulletins existent et 4 736 exemplaires sont
  rattachés à un bulletin (`expl_bulletin > 0`). La page PMB est donc vide
  aujourd'hui ; MySIGB importe déjà notices, bulletins et exemplaires, mais ni
  abonnements ni circulation.
- **Données notées dans `docs/sql`** : `serialcirc` et `serialcirc_copy`
  étaient marqués « domaine probable, à confirmer » ; l'analyse confirme
  `abts_abts` (abonnements), `serialcirc` (paramétrage de liste),
  `serialcirc_diff` (destinataires), `serialcirc_group` (membres de groupes),
  `serialcirc_expl` (exemplaires en circulation), `serialcirc_circ` (étapes et
  échéances), `serialcirc_copy` / `serialcirc_ask` (demandes lecteurs).

## Objectif

- Créer l'app Django `periodiques` avec un socle de données natif inspiré de
  PMB (identifiants `legacy_*` conservés pour un import fidèle) et la première
  page fonctionnelle `/periodiques/circulation/` (`periodiques:circulation`).
- Permettre de scanner un code-barres d'exemplaire, filtrer par localisation,
  abonnement et périodique, consulter les documents en circulation groupés par
  statut, imprimer les listes des bulletins cochés et effectuer les actions
  physiques de retour et de suppression des circulations sans retour.
- Appliquer la portée de localisation suivante : superusers et comptes sans
  `Compte.site` voient toutes les localisations avec filtre ; un non-superuser
  rattaché à un site a ce site imposé (paramètre `site` de l'URL ignoré,
  sélecteur remplacé par l'indication en lecture seule), y compris pour le
  scan, les filtres, les actions et l'impression.
- Fournir une commande d'import idempotente `import_pmb_periodiques` pour les
  données PMB existantes ou futures, et une configuration initiale via l'admin
  Django (superusers) en attendant les écrans dédiés.

## Périmètre et choix par défaut

- **Inclus** : abonnements, listes de circulation physiques (rotative, étoile,
  sans retour), destinataires individuels (adhérents), suivi des exemplaires
  de bulletins, étapes de circulation, page de gestion, scan, filtres,
  impression navigateur, import PMB, admin, droits et navigation.
- **Hors périmètre de ce plan** : écrans de création/gestion des abonnements et
  du bulletinage, listes virtuelles et alertes e-mail/OPAC, groupes de
  destinataires (« marguerite »), demandes de reproduction et de réservation,
  rappels/relances automatiques, modification du statut des exemplaires PMB,
  synchronisation temps réel avec PMB, génération PDF serveur, historique
  complet des circulations terminées (clôture = suppression du suivi actif,
  comme PMB).
- **Impression** : page HTML imprimable (feuille de style `@media print`,
  bouton d'impression navigateur), sans nouvelle dépendance PDF.
- **Localisation** : interprétation stricte « même principe que
  `/prets/retards/` » (site imposé) ; si un simple filtre présélectionné
  modifiable est préféré, seule la lecture des paramètres change.

## Modèle de données et import

- `periodiques.Abonnement` : `legacy_abt_id` (nullable, unique), `nom`,
  `periodique` (FK `catalogue.Notice`), `site` (FK `catalogue.Site`),
  `date_debut`, `date_fin`, `actif`.
- `periodiques.ListeCirculation` : `legacy_serialcirc_id`, `abonnement` (FK),
  `type_circulation` (`rotative` / `etoile`), `sans_retour`,
  `pointage_obligatoire`, `duree_consultation` (jours, durée par défaut).
- `periodiques.DestinataireCirculation` : `liste` (FK), `adherent` (FK
  `adherents.Adherent`), `ordre`, `duree_consultation` nullable (sinon durée de
  la liste). Unicité `(liste, ordre)`. Aucune coordonnée personnelle importée
  ni affichée.
- `periodiques.ExemplaireCirculation` : `legacy_serialcirc_expl_id`,
  `exemplaire` (OneToOne `catalogue.Exemplaire`, un suivi actif par
  exemplaire), `liste` (FK), `etat` (`a_faire_circuler` / `en_circulation`),
  `date_bulletinage`, `date_debut`, `cree_le` / `modifie_le`. Validation :
  l'exemplaire doit être rattaché à un bulletin dont la notice correspond au
  périodique de l'abonnement. Propriétés dérivées : classement
  (`a_faire_circuler`, `en_circulation`, `sans_retour`) et retard (étape
  courante non pointée dont la date prévue est antérieure à aujourd'hui).
- `periodiques.EtapeCirculation` : `exemplaire_circulation` (FK, related_name
  `etapes`), `destinataire` (FK `DestinataireCirculation`, protection),
  `ordre`, `date_prevue`, `date_pointage` ; unicité `(exemplaire_circulation,
  ordre)`. L'étape courante est la première étape non pointée.
- **Import `import_pmb_periodiques`** : `--source=... [--apply] [--limite=N]
  [--rejets=...]` (simulation par défaut, extraction en flux via
  `catalogue.parsing`, lots, idempotent). Mappage : `abts_abts` + `abts_status`
  → `Abonnement` ; `serialcirc` → `ListeCirculation` ; `serialcirc_diff`
  (type émetteur `empr_type=0`) → `DestinataireCirculation` ; `serialcirc_expl`
  → `ExemplaireCirculation` (états `pending`/`inprogress`, les autres états
  clôturés sont ignorés et comptés) ; `serialcirc_circ` → `EtapeCirculation`.
  Les listes virtuelles, groupes, demandes de reproduction/réservation sont
  ignorés et comptés. Tables absentes ou vides tolérées (0 importé). La purge
  ne concerne que les lignes portant un identifiant `legacy_*` disparues de la
  source, jamais les saisies natives. Sortie uniquement en compteurs, sans nom
  de destinataire.
- **Admin Django** (superusers uniquement via `acces.admin`) : exposer
  `Abonnement`, `ListeCirculation` avec `DestinataireCirculation` en inline,
  `ExemplaireCirculation` avec `EtapeCirculation` en lecture seule ; permettre
  la saisie des listes et l'inscription d'un exemplaire de bulletin à une
  liste pour rendre la page utilisable avant les écrans de configuration.

## Page `periodiques:circulation` et comportement

- **Accès et navigation** : déclarer la page accordable
  `periodiques_circulation` (« Circulation des périodiques », groupe
  « Périodiques ») dans `periodiques/acces_pages.py` ; ajouter le groupe
  « Périodiques » avec le lien « Circulation des périodiques » dans la sidebar
  du module Circulation (`app/navigation.py`, app `periodiques` associée au
  module). Routes sous `/periodiques/` dans `app/urls.py`.
- **Filtres GET** : `site` (uniquement si aucun site imposé), `abonnements` et
  `periodiques` en sélection multiple. Options limitées au périmètre de
  localisation ; valeurs inconnues ignorées. Formulaire avec boutons Appliquer
  et Réinitialiser, libellés et aide explicites.
- **Localisation** : helper `site_impose_pour(compte)` identique à celui des
  retards (superuser ou compte sans site → `None` ; sinon `compte.site_id`).
  Le queryset de base filtre `exemplaire__site_id` quand un site est imposé ou
  sélectionné ; tous les filtres, le scan, les actions et l'impression
  partagent ce queryset.
- **Scan** : formulaire GET `cb` (champ « Code barre du document », bouton
  « Suivant ») ; recherche exacte dans le périmètre de localisation. Si trouvé,
  afficher un panneau « Document scanné » avec la ligne et ses actions ;
  sinon message accessible « Ce document n'est pas en circulation » (aucune
  fuite d'un exemplaire hors localisation). Sans JavaScript.
- **Liste** : sections par statut « À faire circuler », « En cours de
  circulation » (badge texte « En retard de N jours » si applicable) et « Sans
  retour » ; tri par date de bulletin décroissante puis identifiant ; pagination
  (20 lignes). Colonnes : case à cocher, Période, Périodique (lien vers la fiche
  notice seulement si le compte peut voir `catalogue:notice_detail`), Numéro,
  Abonnement, Code-barres, Destinataire courant ou liste des destinataires,
  Statut. État vide explicite.
- **Actions sélectionnées** (formulaire POST unique avec jeton CSRF, validé
  côté serveur, dans une transaction atomique) :
  - « Imprimer les listes des bulletins cochés » : lignes éligibles
    `a_faire_circuler`, `en_circulation` (réimpression) et `sans_retour`.
    Pour `a_faire_circuler` et `sans_retour` au premier envoi : fixer
    `date_debut`, créer les étapes ordonnées avec dates prévues cumulées
    (durée du destinataire ou de la liste) et passer `en_circulation` (le
    statut affiché reste « Sans retour » si la liste est sans retour) ; rendre
    directement la fiche imprimable pour les lignes sélectionnées.
  - « Retourner les bulletins sélectionnés » : uniquement `en_circulation`
    (hors sans retour) ; pointer l'étape courante à la date du jour et avancer
    à l'étape suivante ou clôturer le suivi s'il n'en reste plus ; message de
    synthèse et redirection PRG.
  - « Supprimer les sans retour sélectionnés » : uniquement `sans_retour` ;
    supprimer le suivi et ses étapes ; message et redirection.
  - Lignes non éligibles ou sélection vide : message d'erreur accessible, sans
    modification partielle.
- **Fiche d'impression** : une section par bulletin (périodique, numéro, date,
  abonnement, code-barres, site émetteur, date d'impression), tableau ordonné
  des destinataires avec durée et date prévue, mention du destinataire courant,
  zone de signature/retour ; bouton « Imprimer » masqué à l'impression et lien
  de retour. Mise en page A4 lisible en noir et blanc.
- **Accessibilité et UI** : Tailwind/Preline, français, contrastes AA, tableaux
  avec `caption`, `th scope`, conteneur `overflow-x-auto` focusable, cases à
  cocher avec libellés accessibles (texte sr-only), erreurs `role="alert"`,
  cibles `min-h-11`, responsive sans débordement, aucune action dépendante de
  JavaScript. Ajouter les règles d'impression et styles de statut dans
  `assets/css/input.css`, puis reconstruire `static/css/app.css`.

## Todolist

- [x] Créer l'app `periodiques` (`apps.py`, `models.py`, migration initiale,
      `admin.py`) avec les cinq modèles, validations et contraintes.
- [x] Écrire `periodiques/services.py` : portée de localisation, lecture et
      validation des filtres, classement/retard, scan, démarrage, retour,
      suppression sans retour et données de la fiche d'impression.
- [x] Écrire la commande `periodiques/management/commands/import_pmb_periodiques.py`
      (dry-run par défaut, `--apply`, `--limite`, `--rejets`, idempotence,
      tolérance aux tables vides/absentes, compteurs sans données personnelles)
      et ses tests sur fixture SQL.
- [x] Créer `periodiques/views.py`, `urls.py`, déclarer la page accordable
      `periodiques_circulation`, enregistrer l'URL sous `/periodiques/` et
      ajouter le groupe/lien dans la sidebar Circulation.
- [x] Créer les gabarits `circulation.html`, le partiel de tableau/ligne et
      `impression.html` ; ajouter les styles nécessaires et reconstruire le CSS.
- [x] Écrire les tests : modèles et validation, import (simulation, apply,
      idempotence, lignes virtuelles/groupes ignorées, orphelins), localisation
      (superuser, compte avec site, compte sans site, paramètre `site` forgé),
      filtres, scan trouvé/introuvable/hors site, actions et transitions,
      impression, permissions, CSRF, navigation et rendu accessible.
- [x] Mettre à jour la documentation (`AGENTS.md`, `README.md`, `COMMANDES.md`,
      `docs/sql/MAPPING_IMPORT.md`, `docs/sql/PMB_DOMAINES.md` pour confirmer le
      domaine `serialcirc`), `VERSION` et `package.json` /
      `package-lock.json` (0.16.0).

## Fait

- `periodiques/` : modèles `Abonnement`, `ListeCirculation`,
  `DestinataireCirculation`, `ExemplaireCirculation`, `EtapeCirculation`
  (identifiants `legacy_*` nullables, validations période/notice et unicité des
  ordres, propriétés de classement, retard et destinataires), migration
  `0001_initial`, admin Django superuser avec inlines destinataires/étapes.
- `periodiques/services.py` : `site_impose_pour`, `lire_filtres` (options
  limitées au périmètre, valeurs inconnues ignorées), `filtrer_documents`,
  `grouper_documents`, `scanner_code_barres`, `imprimer_documents`,
  `retourner_documents`, `supprimer_documents` (validation complète et
  transaction atomique, aucune écriture partielle).
- `periodiques/views.py`, `urls.py`, `acces_pages.py` et gabarits
  `circulation.html`, `partials/table_documents.html`, `impression.html` :
  `/periodiques/circulation/` sur la page accordable `periodiques_circulation`
  (groupe « Périodiques »), formulaire de scan conservant les filtres,
  filtres Localisation/Abonnements/Périodiques, panneau « Document scanné »,
  sections par classement, pagination par 20, actions de sélection, alerte de
  scan, fiche d'impression autonome. Styles `.badge-periodique` et `@media
  print` dans `assets/css/input.css` ; `@source` des gabarits ajouté.
- `app/navigation.py` : groupe « Périodiques » (lien « Circulation des
  périodiques ») dans la sidebar Circulation et app `periodiques` rattachée au
  module ; `app/settings.py` et `app/urls.py` mis à jour.
- `periodiques/management/commands/import_pmb_periodiques.py` : extraction en
  flux, simulation par transaction annulée, `--apply`, `--limite`, `--rejets` ;
  mappage `abts_status`/`abts_abts`/`serialcirc`/`serialcirc_diff`/
  `serialcirc_expl`/`serialcirc_circ`, ignorés comptés des listes virtuelles,
  groupes et états clôturés, orphelins comptés, purge limitée aux lignes
  `legacy_*` absentes (désactivée avec `--limite` ou table absente).
- Tests dédiés `periodiques/tests.py` et `periodiques/tests_import.py` (33
  tests) ; tests `acces`, `home.tests_navigation` mis à jour pour la nouvelle
  page. Documentation `AGENTS.md`, `README.md`, `COMMANDES.md`,
  `docs/sql/MAPPING_IMPORT.md`, `docs/sql/PMB_DOMAINES.md` ; version 0.16.0.

## Vérification

- [x] `manage.py check` : aucun problème ; `makemigrations --check --dry-run` :
  aucune migration manquante ; `ruff check .` : aucune erreur ; `npm run
  build:css` exécuté après les gabarits.
- [x] Suite complète : 728 tests réussis (une première exécution a échoué sur
  le test préexistant de limitation de tentatives `accounts` au passage d'une
  minute ; réussi isolément puis à la relance complète).
- [x] Import réel sur `sql/base_22_12_2026.sql` : simulation puis `--apply` ;
  `abts_status=1`, `abts_abts=0`, `serialcirc=0`, `serialcirc_diff=0`,
  `serialcirc_expl=0`, `serialcirc_circ=0`, 0 rejet, 0 orphelin, 0 ligne créée.
- [x] Contrôle navigateur Chrome (bureau et 320 px) : 0 débordement horizontal,
  scan trouvé/absent, panneau scanné, impression, superuser toutes
  localisations et compte agent restreint à son site malgré `?site=...` ; Axe
  WCAG 2.2 AA : 0 violation sur la circulation, le scan, l'impression et la vue
  mobile du compte imposé.
- [ ] Non vérifié : lecteur d'écran et appareil tactile réels ; rendu
  imprimante physique.
