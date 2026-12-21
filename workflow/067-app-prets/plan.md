# 067 — App Prêts : encours, retards et historique (miroir PMB, consultation)

## Demande

Disposer de l'app de gestion des prêts pour savoir les prêts en cours par
adhérent, les retards, etc.

## Objectif

- Consultation seule (lecture seule) : aucun prêt, retour, prolongation,
  réservation, relance ni amende saisis dans MySIGB ; aucune écriture sur les
  exemplaires ou les adhérents.
- Importer les prêts en cours (`pret`, 4 377 lignes) et l'historique
  (`pret_archive`, 622 163 lignes) du dump PMB local.
- Savoir les prêts en cours par adhérent, les prêts en retard et l'historique
  par adhérent, avec accès protégé par une page accordable dédiée.
- Hors périmètre : `resa`, relances, amendes, synchronisation temps réel avec
  PMB (les données affichées sont un instantané du dump importé).

## Todolist

- [x] Créer l'app `prets` : modèles `Pret` et `PretArchive` (miroirs PMB,
      identifiants `legacy_*`, liens nullables, propriétés de retard) et
      migration initiale.
- [x] Déclarer la page accordable `prets_consultation` (groupe « Prêts »).
- [x] Écrire la commande `import_pmb_prets` (simulation par défaut, `--apply`,
      `--limite`, `--rejets`, `--garder-extraction`) : extraction en flux,
      upsert par lots, purge des prêts disparus sans `--limite`, garde-fou si
      la table `pret` est absente, minimisation RGPD de `pret_archive`.
- [x] Écrire les services et vues : `/prets/` (encours + filtres),
      `/prets/retards/`, `/prets/adherents/<empr_id>/` (encours + historique
      paginé).
- [x] Créer les gabarits (liste partagée, fiche adhérent/historique, partiels
      document et tableau) et les badges `.badge-pret`.
- [x] Intégrer dans `adherents` : compteur « Prêts en cours » dans la liste
      (avec nombre de retards), section « Prêts » sur la fiche, requêtes et
      affichage conditionnés par le droit Prêts.
- [x] Ajouter les liens de navigation dans Circulation → Prêt et enregistrer
      l'admin lecture seule.
- [x] Écrire les tests d'import et de vues, mettre à jour les tests
      `adherents`, `home` (navigation) et `acces`.
- [x] Importer réellement le dump local (simulation puis `--apply`) et
      contrôler les compteurs.
- [x] Mettre à jour `AGENTS.md`, `COMMANDES.md`, `README.md`,
      `docs/sql/MAPPING_IMPORT.md`, `VERSION`, `package.json`,
      `package-lock.json` et reconstruire `static/css/app.css`.
- [x] Vérifier : `manage.py check`, `makemigrations --check --dry-run`,
      `ruff check .`, suite complète, contrôle navigateur + Axe WCAG 2.2 AA.

## Fait

- `prets/` : modèles `Pret` (miroir `pret`, clé `legacy_idexpl`, un prêt en
  cours par exemplaire via `OneToOneField`, dates, relance, prolongations,
  drapeaux court/PNB ; `est_en_retard`, `jours_retard`, `notice_cible`,
  `bulletin_cible`) et `PretArchive` (miroir `pret_archive`, `legacy_arc_id`,
  dates, liens nullables adhérent/exemplaire/notice/bulletin,
  `duree_jours`) ; migration `0001_initial`. Admin en lecture seule.
- `prets/management/commands/import_pmb_prets.py` : extraction en flux
  (`catalogue.parsing`), JSONL temporaire, simulation par défaut, upsert par
  lots (`update_conflicts` sur `legacy_idexpl` / `legacy_arc_id`), purge des
  `Pret` disparus de la source sans `--limite` (garde-fou si la table `pret`
  est absente ou source vide, `--limite` ignore la purge), résolution des FKs
  par dictionnaires et comptage des orphelins par table, dates zéro → NULL,
  horodatages UTC. Colonnes personnelles dénormalisées de `pret_archive`
  jamais extraites. Sortie et journal de rejets sans valeur personnelle.
- Import réel du dump local : simulation puis `--apply` ; 4 377 prêts en
  cours (0 orphelin, 0 rejet) et 622 163 archives (0 rejet ; orphelins
  comptés : adhérent 3 855, exemplaire 112 124, notice 61 580, bulletin
  22 804) en ~6 min 15 s.
- `prets/services.py`, `views.py`, `urls.py` : `/prets/` (recherche
  multi-mots adhérent/titre/code-barres/cote, filtres statut et site, tris
  échéance/adhérent/titre/date de prêt, pagination 20, compteurs globaux),
  `/prets/retards/` (filtre retard imposé) et
  `/prets/adherents/<empr_id>/` (encours + historique paginé, en-tête sans
  coordonnées, liens fiche/notice conditionnés par les droits).
- Gabarits `prets/templates/prets/` (`liste.html`, `adherent.html`, partiels
  `document.html`, `table_prets.html`), badges `.badge-pret` (retard, à jour,
  échéance inconnue ; icône + texte, `forced-colors`) dans
  `assets/css/input.css`, `static/css/app.css` reconstruit.
- `adherents` : colonne « Prêts en cours » avec compteur et retards liés à
  l'historique si `prets_consultation`, sinon « — » sans requête de prêts ;
  fiche enrichie d'une section « Prêts » (encours, 5 derniers prêts
  archivés, total, lien historique), requêtes exécutées uniquement si le
  droit Prêts est accordé.
- `prets/acces_pages.py` : page `prets_consultation` (groupe « Prêts », vues
  `prets:index`, `prets:retards`, `prets:adherent`). `app/navigation.py` :
  Circulation → Prêt (Recherche emprunteur, Prêts en cours, Retards,
  Médiathèques). `app/settings.py`, `app/urls.py`.
- Tests : `prets/tests_import.py` (12 tests), `prets/tests.py` (20 tests
  vues/droits/navigation/admin), mises à jour `adherents/tests.py`,
  `home/tests_navigation.py`, `acces/tests.py`, `acces/tests_ui.py`.
- Documentation : `AGENTS.md`, `COMMANDES.md`, `README.md`,
  `docs/sql/MAPPING_IMPORT.md` ; `VERSION`, `package.json`,
  `package-lock.json` portés à 0.11.4.

## Vérification

- [x] `env/Scripts/python.exe manage.py test` : 661 tests réussis.
- [x] `manage.py check` sans erreur, `makemigrations --check --dry-run` :
  aucun changement, `ruff check .` : tout passe.
- [x] `npm run build:css` : `static/css/app.css` reconstruit.
- [x] Import réel : simulation (compteurs/analyse/orphelins conformes) puis
  `--apply` (4 377 prêts, 622 163 archives, `mode=apply`).
- [x] Navigateur (Playwright) à 1 440 px et 320 px sur `/prets/`,
  `/prets/retards/`, `/prets/adherents/7658/`, `/adherents/7658/` et
  `/adherents/?q=PORTAGE` : aucun débordement horizontal de page,
  compteurs/listes/section Prêts et badges conformes.
- [x] Axe WCAG 2.2 AA (`wcag2a`, `wcag2aa`, `wcag21a`, `wcag21aa`,
  `wcag22a`, `wcag22aa`, `section508`) : 0 violation sur les cinq pages.
- [ ] Non vérifié : lecteur d'écran réel, appareil tactile physique, rendu
  `forced-colors` en conditions réelles, synchronisation PMB temps réel
  (hors périmètre).
