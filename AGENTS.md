# MySIGB — notes agent

Django 6.1 (Python 3.12 à 3.14). SIGB : catalogue, emprunts, adhérents, rôles, API (en construction — pages existantes : `/` (home), `/catalogue/` (catalogue : notices, exemplaires, référentiels en lecture seule), `/paniers/` (paniers : paniers d'exemplaires privés et partageables, ajout, scan et inventaire), `/adherents/` (adherents : adhérents et référentiels en lecture seule, données personnelles), `/prets/` (prets : prêts en cours, retards et historique par adhérent en lecture seule, données nominatives), `/periodiques/circulation/` (periodiques : circulation des bulletins, scan, filtres, impression et actions de retour ou suppression sans retour), `/suivi/` (changelog : suivi workflow + lecteur markdown), `/comptes/` (accounts : connexion, mot de passe forcé à la 1re connexion), `/administration/` (accueil admin, superusers uniquement), `/administration/groupes/` (groupes et permissions de pages, superusers), `/administration/localisations-comptes/` (localisation de rattachement des comptes agents, superusers), `/administration/retards/` (paramètres d'affichage et couleurs des retards, superusers), `/administration/paniers-pmb/` (validation des paniers PMB en attente, superusers), `/administration/personnalisation/` (identité du réseau, superusers)).

## Commandes

- Référence complète et ordonnée : `COMMANDES.md` (installation, dev, imports PMB, tests, dépannage).
- Toujours utiliser le venv du projet : `./env/bin/python ...` (pas `python3` système, pas de nouveau venv).
- Vérifier : `./env/bin/python manage.py check`
- Lint : `ruff check .` (configuration `ruff.toml`, Ruff installé par `requirements-dev.txt`).
- Tests : `./env/bin/python manage.py test` (`acces`, `accounts`, `adherents`, `catalogue`, `changelog`, `home`, `identite`, `paniers`, `periodiques`, `prets`).
- CI : `.github/workflows/ci.yml` (Python 3.12/3.14, Ruff, check, migrations, `check --deploy`, tests, CSS), plus Gitleaks et dependency review. `main` doit rester protégée : PR obligatoire, checks requis.
- Lancer : `./env/bin/python manage.py runserver` → http://127.0.0.1:8000/
- Après modif de modèles : `./env/bin/python manage.py makemigrations && ./env/bin/python manage.py migrate` (`db.sqlite3` est gitignoré).
- Après modif de `requirements.txt` : `./env/bin/pip install -r requirements-dev.txt`.
- Front-end : `npm install` à la racine, puis `npm run build:css` après toute modification de template (ou `npm run watch:css` en développement). Le CSS compilé `static/css/app.css` est versionné. En production : `manage.py collectstatic` puis `DJANGO_MANIFEST_STATIC=True` pour des URLs statiques versionnées (cache long).
- Imports PMB (dump local `sql/`, jamais commité) : `./env/bin/python manage.py import_pmb_users --source=... [--apply]` (comptes) et `./env/bin/python manage.py import_pmb_catalogue --source=... [--apply] [--limite=N]` (catalogue ; simulation par défaut, `--rejets` pour le journal local ; extrait les couvertures `data:` dans `media/catalogue/couvertures/`, conserve les URL externes et ignore/diffère les URL PMB) et `./env/bin/python manage.py import_pmb_adherents --source=... [--apply] [--limite=N]` (adhérents ; simulation par défaut, `--rejets`, aucune donnée personnelle dans la sortie) et `./env/bin/python manage.py import_pmb_prets --source=... [--apply] [--limite=N]` (prêts en cours + historique ; simulation par défaut, `--rejets`, aucun nom ni titre dans la sortie) et `./env/bin/python manage.py import_pmb_periodiques --source=... [--apply] [--limite=N]` (abonnements et circulation des périodiques ; simulation par défaut annulée, `--rejets`, compteurs et motifs sans nom).

## Conventions du repo

- `app/` = config Django uniquement ; chaque fonctionnalité = une app Django dédiée (ex : `home/`).
- URLs : `app/urls.py` fait `include()` des `home.urls` à la racine ; `home/urls.py` définit `app_name = "home"` → référencer avec `{% url 'home:index' %}`, jamais en dur.
- Templates : `templates/base.html` global (via `TEMPLATES['DIRS']`) + `APP_DIRS=True` ; ex : `home/templates/home/index.html` fait `{% extends "base.html" %}` avec les blocs `title` / `content`. Header, footer, sidebar et messages sont des partials réutilisables : `templates/partials/header.html`, `footer.html`, `sidebar.html`, `messages.html`.
- UI : Tailwind CSS v4 + Preline UI v5 en build local (`assets/css/input.css` → `static/css/app.css`). Pas de CDN ni de `<style>`/`style=` ad hoc. Preline en composants statiques uniquement pour l'instant (aucun JS Preline chargé). L'accueil (`/`) sert de référence visuelle.
- Accessibilité (RGAA 4.1.2 AA / WCAG 2.2 AA) : le socle est dans `assets/css/input.css` (corps 17 px, `text-sm` 16 px, minimum 14 px, focus visible, `prefers-reduced-motion`). Les liens de contenu sont soulignés par défaut ; ajouter `no-underline` aux liens de navigation/cartes. Les formulaires réutilisent `templates/partials/champ_formulaire.html` et `required_css_class = "required"`. Les tableaux ont `caption`, `th scope` et un conteneur `overflow-x-auto` focusable. Pages d'erreur : `403.html`, `403_csrf.html`, `404.html`, `500.html`. Déclaration : `/accessibilite/` (accessible sans connexion). `/admin/` reste hors périmètre d'accessibilité et est réservé aux superusers (`acces/admin.py`).
- Navigation par modules : `app/navigation.py` décrit les onglets du header et les groupes de la sidebar contextuelle (ajouter un module/lien là, pas dans le header). Header = onglets de modules filtrés par les droits d'accès ; la sidebar (`templates/partials/sidebar.html`) change selon l'onglet actif, groupes repliables en `<details>` sans JS ; footer = liens Accueil/Catalogue/Suivi/Accessibilité, Catalogue et Suivi affichés uniquement si le compte y a accès (Suivi obligatoire header + footer pour les comptes autorisés). Un module n'apparaît que s'il a au moins une page accessible et son onglet mène à la première page autorisée. Le module `Administration` et tous ses liens (Vue d'ensemble, Comptes structures, Groupes et permissions, Localisations des comptes, Paramètres des retards, Personnalisation, Admin Django) sont en `superuser_only` : `is_staff` ne donne aucun accès à l'administration, à l'annuaire des comptes, aux fiches comptes (`accounts:detail`) ni à `/admin/`. Les vues de la zone Administration utilisent `acces.decorateurs.superuser_requis` (anonyme → connexion, authentifié non-superuser → 403). Accent visuel : Catalogue et Circulation échangent orange/bleu via la préférence du compte ; Administration est toujours rouge (onglet et sidebar via `data-accent="rouge"`, contenu des pages inchangé).
- `acces/` : groupes et permissions de pages, page `/administration/groupes/` réservée aux superusers (jamais de lien vers `admin:auth_group_changelist`). Seul un superuser actif contourne les groupes ; un compte sans groupe n'a accès qu'à l'accueil et aux pages publiques/exclues ; `is_staff` ne donne pas accès à Catalogue/Suivi. Les groupes et permissions restent `auth.Group`/`auth.Permission` (`acces.page_<clé>`, `ContentType` de `PageAcces`) ; `acces.services.synchroniser_pages()` est idempotent (post_migrate + ouverture de la page groupes) et préserve les permissions étrangères. Chaque app peut fournir `<app>/acces_pages.py` (`PAGES` : clé, libellé, groupe, vues, ordre, description ; `VUES_EXCLUES`) ; toute vue nommée non déclarée/non exclue devient automatiquement une page accordable (une par vue), les vues sans nom sont refusées. Les vues publiques/techniques sont exclues dans les `acces_pages.py` existants ; ajouter toute nouvelle page d'admin/public à `VUES_EXCLUES`. La zone Administration, la personnalisation et la gestion des comptes ne sont pas accordables par groupe (elles restent hors `PageAcces`) ; `acces/admin.py` restreint aussi l'admin Django aux seuls superusers (permission `has_permission` et formulaire de connexion). Le middleware `AccesPageMiddleware` est placé après `ForcePasswordChangeMiddleware` et refuse par défaut (fail closed) ; la navigation et les gabarits utilisent `acces.regles.utilisateur_peut_voir_vue` ou le filtre `{% load acces %}{{ user|peut_voir:"app:vue" }}`. Aucun groupe métier n'est préchargé. Chaque app peut déclarer des `PERMISSIONS_TRANSVERSALES` explicites dans `<app>/acces_pages.py` ; `acces.services.permissions_transversales()` les résout et le formulaire Groupes les propose dans un champ dédié, strictement limité à ces permissions (les permissions étrangères du groupe sont préservées).
- `identite/` : identité du réseau (singleton `IdentiteReseau`) exposée par le context processor `identite` ; page `/administration/personnalisation/` réservée aux superusers (403 pour le staff non-superuser). Logo `ImageField` (Pillow) stocké dans `media/identite/` ; `/media/identite/` est exempté des middlewares de connexion et de changement de mot de passe. Les gabarits utilisent `{{ identite.nom }}`, `{{ identite.accroche }}`, `{{ identite.description }}` et `{{ identite.logo.url }}`, jamais « MySIGB » en dur. Formats acceptés : PNG/JPEG/WebP, 2 Mo max.
- Suivi : dossier versionné `workflow/`, un sous-dossier `NNN-slug/plan.md` par demande, numéro incrémenté (`001-...`, `002-...`), rubriques demande / objectif / todolist / fait / vérification. À chaque demande, créer le dossier suivant. Pour chaque demande concernant le code, compléter la rubrique « Vérification » selon la section « Qualité du code et performances » ci-dessous.
- Version : fichier `VERSION` à la racine (`MAJOR.MINOR.PATCH`), lu par `app/version.py` et affiché dans le footer via le context processor `version_projet`, avec le dernier plan (`changelog.context_processors.dernier_plan`) et `DEPOT_URL` (env `DJANGO_DEPOT_URL`, http/https uniquement). Bumper `VERSION` et `package.json` ensemble.
- Git : une branche `NNN-slug` par demande (même numéro que `workflow/`), PR vers `main` avec le modèle `.github/pull_request_template.md` ; pas de commit direct sur `main`.
- `changelog/` : app lecture seule, sans modèle ni DB, lit uniquement `workflow/` via `services.py` (`list_plans`, `get_plan`, `rendre_markdown` avec `Markdown==3.8`, extensions `fenced_code`, `tables`). Vues `index` (dernier plan + historique) / `detail` (404 si inexistant), anti-traversée (`^[0-9]{3}-[a-z0-9-]+$` + `is_relative_to`). `|safe` uniquement sur le HTML généré depuis `workflow/` (fichiers versionnés de confiance).
- `catalogue/` : modèles miroirs PMB en lecture seule (`Notice`, `Exemplaire`, `Bulletin`, `Auteur`, `Responsabilite`, `NoticeCategorie` + référentiels). Vues `/catalogue/` (liste + recherche titre/code), `/catalogue/<legacy_notice_id>/` (fiche), `/catalogue/exemplaires/` (recherche CB/cote). Identifiants source conservés en `legacy_*` ; exclus `index_*`, `map_*`, `opac_*`. Couvertures : `Notice.couverture` (ImageField, fichiers `media/catalogue/couvertures/` non versionnés) et `Notice.couverture_url` (URL externe directe Amazon/Decitre/etc.) ; `import_pmb_catalogue` lit `notices.thumbnail_url` (data URI validée Pillow puis écrite localement avec nom `<notice_id>-<sha1>.<ext>`, URL externe conservée, URL PMB et valeurs invalides ignorées et comptées, ancien fichier supprimé lors d'un remplacement, dry-run sans écriture) ; la migration `0010` recrée les triggers FTS supprimés par la reconstruction de table SQLite. Fiche notice et cartes affichent la couverture (fichier local prioritaire, sinon URL externe avec `referrerpolicy="no-referrer"`) ou le visuel « Pas de couverture » ; `static/js/couvertures.js` bascule sur ce visuel si l'image ne charge pas. Page de modification `/catalogue/<id>/modifier/` (`catalogue:notice_modifier`, page accordable `catalogue_modification` groupe Catalogue, exige aussi la consultation des notices) : bouton « Modifier la notice » sur la fiche, formulaire `ModifierNoticeForm` prérempli pour les champs éditables et la couverture, retour `next` sûr, message de confirmation ; `Notice.modifie_manuellement` passe à vrai à l'enregistrement et `import_pmb_catalogue --apply` ne remplace plus les notices ainsi protégées (`notices_protegees=…`). Couverture : URL http(s) ou fichier ; tout fichier est converti et optimisé en WebP (`.webp`, max 1200 px, cible 300 Ko, 10 Mo source, validation Pillow, `catalogue/couvertures.py`) avec remplacement/suppression de l'ancien fichier après commit ; aperçu serveur + `static/js/apercu-couverture.js` (fichier/URL, `aria-live`, repli sans JS). Situation des exemplaires : la fiche notice et `/catalogue/exemplaires/` affichent « Emprunté » (partial `catalogue/partials/statut_exemplaire.html`) quand un prêt en cours existe (`Exemplaire.pret_en_cours`, chargé par `select_related`), à la place du libellé PMB (`docs_statut`, ex. « Empruntable ») ; retour prévu et badge « En retard de N jours » (couleurs `ParametresRetards`) ne sont affichés qu'aux comptes ayant `prets_consultation` (aucune donnée nominative d'adhérent). Le libellé « Emprunté » est un lien vers la fiche de l'adhérent emprunteur (`adherents:detail` avec `next` si `adherents_lecteurs` est aussi accordé, sinon `prets:adherent` avec `prets_consultation`, sinon simple texte) sans requête supplémentaire (`legacy_idempr` et `adherent_id` lus sur le prêt déjà chargé, aucun nom/prénom/coordonnée chargé). Import : `import_pmb_catalogue` (extraction en flux, lots, dry-run par défaut, idempotent).
- `paniers/` : paniers d'exemplaires privés et partageables (`Panier`, `LigneExemplaire`, `PartagePanier`, `RolePanier`, `PanierPMBEnAttente`, `ProvenancePanier` ; seul `TypePanier.EXEMPLAIRES` est livré). Vues `/paniers/` (`index`, `creer`, `detail`, `modifier`, `supprimer`), `/paniers/ajouter/?exemplaire=...` (`ajouter_exemplaire`), `/paniers/pointer/?exemplaire=...` (`pointer_exemplaire`), gestion des partages `/paniers/<id>/partages/` (`partages`, `ajouter_partage`, `modifier_partage`, `supprimer_partage`) et inventaire : `pointer_scan`, `ajouter_scan`, `pointer_lignes`, `depointer_lignes`, `retirer_lignes`, `deplacer_lignes`, `pointer_non_pointes`, `selection_enregistrer`, `selection_effacer`, `reinitialiser_pointages`, `vider` ; toutes rattachées à la page accordable `paniers_consultation` (groupe Catalogue, ordre 30) déclarée dans `paniers/acces_pages.py` et au lien « Voir le panier » de la sidebar Catalogue. Un `PartagePanier` vise exactement un compte, un groupe ou un site (contrainte et unicité par cible) avec le rôle `lecteur`, `contributeur`, `gestionnaire` ou `proprietaire` ; le rôle effectif (propriétaire, sinon le plus élevé parmi compte/groupe/site) est recalculé à chaque requête via `paniers.services.paniers_accessibles`, sans cache. L'index liste les paniers possédés et partagés ; le détail exige Lecteur, l'ajout/pointage/dépointage/retrait et le scan Contributeur, la modification du panier, le déplacement, le vidage et la réinitialisation Gestionnaire, la suppression et la gestion des partages Propriétaire ; un panier non accessible renvoie 404 (même pour un superuser), un rôle insuffisant 403. Les comptes inactifs n'ont aucun rôle ; un partage ne donne jamais de droit de modification du catalogue. Les vues d'action sont POST distinctes et protégées par CSRF ; aucune exposition dans l'admin Django. Ligne unique `(panier, exemplaire)`, ajout idempotent via `paniers.services.ajouter_exemplaire`, `LigneExemplaire.clean()/save()` vérifient la concordance du type. Pointage : `pointer_ligne`/`depointer_ligne` et actions de lot utilisent des `UPDATE` conditionnels atomiques ; `pointe`, `pointe_par` et `pointe_le` sont renseignés/effacés sans écraser un pointage concurrent. Scan : `pointer_scan` ne pointe qu'une ligne existante et n'ajoute jamais, `ajouter_scan` ajoute une ligne non pointée si le code-barres exact (zéros initiaux conservés) correspond à un exemplaire unique ; code inconnu ou ambigu = aucun changement. Le détail propose recherche (`q`), filtre d'état (`etat=pointes|non_pointes`), compteurs total/pointés/non pointés sur le panier entier, pagination des lignes, sélection multi-pages mémorisée en session par panier (`selection_enregistrer`/`selection_effacer`, actions pointer/dépointer/retirer/déplacer), `pointer_non_pointes`, `reinitialiser_pointages`, `vider` ; `deplacer_lignes` exige Gestionnaire sur la source et au moins Contributeur sur une destination compatible (`EXEMPLAIRES`), conserve le pointage, laisse les conflits dans la source et les signale. Supprimer un panier ou vider ses lignes ne touche pas `Exemplaire`. Liens « Ajouter au panier » et « Pointer au panier » distincts dans `catalogue/exemplaires.html` et `catalogue/notice_detail.html` uniquement avec `paniers:index` ; le détail du panier renvoie vers la fiche notice `#exemplaires`. La permission transversale `paniers.modifier_exemplaires_intersites` (« Modifier les exemplaires de tous les sites ») est déclarée dans `paniers/acces_pages.py` (`PERMISSIONS_TRANSVERSALES`) et attribuable par le formulaire Groupes, sans exposer de droits étrangers. Reprise PMB (lot 4) : `import_pmb_paniers` lit en flux `caddie` (type `EXPL` uniquement ; `NOTI`/`BULL` comptés et ignorés) et `caddie_content` via `catalogue/parsing.py`, en simulation par défaut, `--apply`, `--limite` et `--rejets` sans valeur nominative ; il prépare des `PanierPMBEnAttente` (source+legacy_id uniques, lignes JSON `legacy_expl_id`/`pointe`, références manquantes signalées et panier incomplet non validable), propose un propriétaire par nom complet normalisé (unique actif, sinon motif vide/ambigu/inactif/introuvable), propose les comptes `autorisations` par `legacy_userid` au niveau Contributeur et exclut le propriétaire proposé. L'administration `/administration/paniers-pmb/` (`paniers_admin:en_attente`, `paniers_admin:valider`, hors `PageAcces` via `VUES_EXCLUES` et `superuser_requis`) liste les attentes et permet au superadministrateur de corriger propriétaire et rôles puis de valider dans une transaction qui crée `Panier`, lignes (pointages conservés), partages et `ProvenancePanier` puis supprime l'attente. La provenance unique par source/identifiant est conservée après suppression locale du panier (`SET_NULL`) pour empêcher les doublons et réapparitions ; un réimport met à jour une attente non validée mais ignore un panier déjà validé.
- `adherents/` : miroir PMB lecture seule des lecteurs (`empr`, `empr_categ`, `empr_codestat`, `empr_statut`, `groupe`, `empr_groupe`) ; pages `/adherents/` (recherche avec autocomplétion, liste et filtres chargés uniquement sur critère, fiche) déclarées comme une seule page accordable `adherents_lecteurs` ; module « Circulation » dans `app/navigation.py`. L’identifiant `empr_login` est obligatoire, réservé aux fiches. Le droit complémentaire `adherents_opac` permet la gestion des mots de passe locaux. Seule `adherents:activation` est publique pour les codes temporaires. Les colonnes secrètes PMB (`empr_password*`, `empr_digest`, `cle_validation`, `empr_pnb_password*`, `mfa_*`, `empr_ldap`) ne sont jamais importées ni exposées ; les coordonnées (adresse, courriel, téléphones, naissance, profession) sont des données personnelles réservées à la fiche, jamais affichées dans la liste, les suggestions ni journalisées. L'autocomplétion de `/adherents/` utilise `/adherents/suggestions/` (GET, même page accordable `adherents_lecteurs`, 8 suggestions max, mêmes filtres et tri que la liste, aucun secret ni coordonnée) et `static/js/suggestions-adherents.js` (combobox ARIA progressive ; sélection → fiche avec `next`, sans JS la recherche GET classique reste disponible). Sans critère (`/adherents/` seul), aucune requête sur les adhérents, les catégories ni les statuts n'est exécutée (seule la liste des sites est chargée pour le sélecteur) et la liste reste masquée ; elle s'affiche dès qu'un `q`, un filtre ou un tri explicite est fourni. Le sélecteur « Localisation » du formulaire principal filtre suggestions et résultats via le paramètre `site` : par défaut toutes les localisations pour un superadmin ou un compte sans `Compte.site`, localisation du compte pour un non-superadmin relié ; le choix reste libre (autre localisation ou toutes). `Compte.site` (FK nullable vers `catalogue.Site`, éditable dans l'admin et affiché sur la fiche compte) est renseigné par `import_pmb_users` depuis PMB `users.deflt_docs_location` (rapproché par `legacy_idlocation`), sauf pour les comptes marqués `site_defini_manuellement` (localisation choisie dans `/administration/localisations-comptes/` ou l'admin). Dans les résultats, le nom/prénom et le code-barres ouvrent directement la fiche (avec `next`), la catégorie porte un badge coloré par variante calculée dans le gabarit (enfant, adulte, collectivité, hébergement, autre) et la colonne « Prêts en cours » affiche le nombre de prêts en cours et de retards via un lien vers `/prets/adherents/<empr_id>/` lorsque le compte a le droit Prêts, sinon « — » sans requête de prêts ; la fiche comporte une section « Prêts » (encours et cinq derniers prêts archivés) conditionnée par ce même droit ; chaque prêt archivé affiche titre, cote, localisation et code-barres de l'exemplaire (`historique_adherent` précharge `exemplaire__site`), dates, durée et prolongations via la carte partagée `prets/partials/carte_pret_archive.html`, également utilisée pour l'historique complet paginé de `/prets/adherents/<empr_id>/`. La fiche propose un bouton « Modifier la fiche » vers `/adherents/<empr_id>/modifier/` (page accordable `adherents_modification`, qui exige aussi `adherents_lecteurs`) : formulaire `ModifierAdherentForm` pour identité, coordonnées et adhésion (mise à jour locale, `date_modification` actualisée, avertissement de réimport PMB). Les formulaires OPAC (code temporaire et mot de passe manuel) sont uniquement sur cette page de modification, plus sur la fiche ; l'action `gerer_opac` exige désormais aussi `adherents_modification`. Admin Django en lecture seule (`has_add/change/delete_permission` à False). Import `import_pmb_adherents` (dry-run par défaut, idempotent, `--rejets` sans valeurs).
- `accounts/` : comptes de connexion (`Compte`, préférences, mot de passe forcé). Page `/administration/localisations-comptes/` réservée aux superusers (vue `accounts_admin:localisations`, hors `PageAcces` via `accounts.acces_pages.VUES_EXCLUES`) : formulaire unique listant les comptes non-superusers (nom, identifiant, actif/inactif, groupes en lecture, localisation actuelle) avec un choix de localisation par compte (« Toutes les localisations (aucune) » ou un `catalogue.Site`) ; validation serveur contre la liste des sites, enregistrement atomique des seuls changements, message de confirmation, `site_defini_manuellement=True` dès qu'une localisation change (y compris pour l'effacer) ; un champ absent d'une requête forgée n'est pas modifié ; les superusers sont exclus et voient toujours tous les sites. `import_pmb_users` rattache `Compte.site` depuis `deflt_docs_location` pour les nouveaux comptes et les comptes non marqués manuellement ; l'admin Django expose `site` et `site_defini_manuellement` et marque le compte manuel si `site` est modifié. Lien dans la sidebar Administration et carte sur `/administration/`.
- `prets/` : miroir PMB lecture seule des prêts (`Pret` = table `pret`, un prêt en cours par exemplaire via `OneToOneField` ; `PretArchive` = `pret_archive`). Pages `/prets/` (prêts en cours, recherche/filtres statut-site/tri/pagination), `/prets/retards/` (échéance dépassée), `/prets/adherents/<empr_id>/` (encours + historique paginé) et `/prets/adherents/<empr_id>/historique/` (historique archivé seul, paginé par 20, accessible depuis la fiche adhérent par le bouton « Voir tout l’historique ») déclarées comme une seule page accordable `prets_consultation` (groupe « Prêts ») ; module « Circulation » → Prêt (Recherche emprunteur, Prêts en cours, Retards, Médiathèques). Retard = `date_retour_prevue` non nulle strictement antérieure à `timezone.localdate()` (pas de jours de grâce ; échéance inconnue jamais en retard). Widget de synthèse « Retards en cours » sous la sidebar de tous les écrans du module Circulation (bureau et mobile), affiché uniquement si le compte peut voir `prets:retards` (`prets_consultation`) : une requête agrégée unique (`prets.services.statistiques_retards` via le tag `prets_ui.stats_retards`, calculé une fois dans `templates/base.html`) donne prêts en retard, adhérents distincts concernés et retard maximal (tous sites, ou limités à `Compte.site` pour un compte non-superuser relié à une localisation), avec lien vers `/prets/retards/` et état « Aucun prêt en retard » ; aucune requête hors Circulation ni sans droit. Pour un compte non-superuser lié à une localisation (`prets.services.site_impose_pour`), le widget et `/prets/retards/` sont strictement limités aux prêts dont l'exemplaire appartient à cette localisation (site imposé, paramètre `site` de l'URL ignoré, sélecteur remplacé par l'indication « Localisation du compte » ; superusers et comptes sans localisation voient tous les sites). `/prets/retards/` affiche ces trois indicateurs en tête calculés sur les prêts correspondant aux critères actifs (`prets.services.chiffres_retards` sur le queryset filtré : recherche et localisation ; le widget de la sidebar reste le total du périmètre du compte via `widget_retards`). À l'ouverture de `/prets/` ou de `/prets/retards/` sans paramètre de recherche (`q`, `site`, `statut`, `tri`, `sens`), la liste n'est pas chargée (`page=None`, message « Commencez par une recherche » ; les compteurs restent affichés sur `/prets/` — `compteurs_prets` renvoie `total`, `en_retard` et `taux_retard` arrondi au dixième, affiché « Taux de retard » en pourcentage des prêts en cours — et sur les retards les indicateurs utilisent `statistiques_retards(site_id=...)` sur le périmètre du compte) ; la liste s'affiche après validation du formulaire (même vide, envoyant `q=`) ou avec un critère/tri dans l'URL (`prets.services.recherche_demandee`). Les en-têtes du tableau (Adhérent, Document, Exemplaire, Prêté le, Retour prévu, et Retard sur la page retards) sont des liens de tri (`tri` + `sens=asc|desc`, `aria-sort`, flèche et texte sr-only, critères conservés via `{% querystring %}`, pagination remise à zéro ; `prets.services.liens_tri` calcule les cibles) ; le sélecteur « Trier par » est retiré et un texte invite à cliquer sur les en-têtes. Tris : `echeance` (défaut asc, échéance la plus ancienne d'abord), `adherent`, `titre`, `exemplaire`, `date_pret` (défaut desc, plus récent d'abord), `retard` (asc = retard le plus court, desc = le plus long) ; Code couleur des retards : `prets.ParametresRetards` (singleton pk=1, créé par la migration `prets/0002_parametresretards`) porte `code_couleur_actif`, `afficher_legende`, `seuil_niveau_2` (défaut 15, min 2), `seuil_niveau_3` (défaut 30, strictement supérieur au seuil 2), `couleur_niveau_1/2/3` dans la palette accessible AA `jaune`/`orange`/`rouge`/`rose`/`violet`/`gris` (défauts jaune/orange/rouge) ; page `/administration/retards/` (`prets_admin:parametres`, superusers, hors `PageAcces` via `prets.acces_pages.VUES_EXCLUES`, carte sur `/administration/` et lien sidebar Administration) éditée par `ParametresRetardsForm` (validation croisée des seuils, message de confirmation, `focus-erreur.js`) ; `ParametresRetards.couleur_pour(jours)` alimente le filtre `couleur_retard` du badge `data-couleur` dans `table_prets.html` (badge rouge standard si code désactivé) ; `parametres_retards` est passé par `prets.views` (`_liste_prets`, `adherent_detail`) et `adherents.views.detail` uniquement si le droit Prêts est accordé ; `legende_retards.html` affiche les trois plages/couleurs au-dessus des tableaux si le code et la légende sont actifs (masquée sur la fiche adhérent via `masquer_legende=True`, les couleurs des badges restant actives) ; le texte « En retard de N jours », l'icône et la légende restent toujours présents (jamais la couleur seule). Import `import_pmb_prets` (simulation par défaut, `--apply`, `--limite`, `--rejets`, `--garder-extraction`) : extraction en flux puis upsert par lots sur `legacy_idexpl` / `legacy_arc_id` ; purge des `Pret` disparus de la source sauf avec `--limite` ou si la table `pret` est absente du dump ; colonnes dénormalisées personnelles de `pret_archive` (`arc_empr_cp`, `arc_empr_ville`, `arc_empr_prof`, `arc_empr_year`, `arc_empr_categ`, `arc_empr_codestat`, `arc_empr_sexe`, `arc_empr_statut`, `arc_empr_location`, `arc_type_abt`, `arc_groupe`, métadonnées d'exemplaire) jamais extraites. Aucune coordonnée affichée ; les prêts/historique ne sont chargés que si `prets_consultation` est accordée. Consultation seule : aucune saisie de prêt, retour, prolongation, réservation ou relance ; les données sont un instantané du dump importé.
- `periodiques/` : socle natif de la circulation des périodiques inspiré des tables PMB `abts_status`, `abts_abts`, `serialcirc`, `serialcirc_diff`, `serialcirc_expl`, `serialcirc_circ` (`Abonnement`, `ListeCirculation`, `DestinataireCirculation`, `ExemplaireCirculation`, `EtapeCirculation`, identifiants `legacy_*` nullables). Page `/periodiques/circulation/` (`periodiques:circulation`, page accordable `periodiques_circulation`, groupe « Périodiques », lien dans la sidebar du module Circulation) : scan GET `cb` d'un exemplaire de bulletin (périmètre de localisation, filtre abonnement/périodique ignoré ; message « Ce document n'est pas en circulation » sinon), filtres Localisation (select), Abonnements actifs et Périodiques (sélections multiples, options limitées au périmètre), liste groupée par classement (`À faire circuler`, `En cours de circulation` avec badge texte de retard, `Sans retour`) triée par date de bulletin décroissante et paginée par 20. Localisation : `periodiques.services.site_impose_pour` (même règle que les retards) impose `Compte.site` aux non-superusers rattachés (paramètre `site` de l'URL ignoré, sélecteur remplacé par « Localisation du compte »), superusers et comptes sans site voient tous les sites. Actions POST atomiques et validées sur la sélection complète (`imprimer` démarre la circulation et crée les étapes avec échéances cumulées puis rend `impression.html` ; `retourner` pointe l'étape courante et avance ou clôture/supprime le suivi ; `supprimer` réserve la suppression aux listes `sans_retour`) ; toute sélection vide, invalide ou hors périmètre est refusée sans écriture. Impression HTML autonome (`@media print`), bouton navigateur, aucune dépendance PDF. Admin Django (superusers) pour saisir abonnements, listes, destinataires et inscriptions d'exemplaires en attendant les écrans dédiés. Import `import_pmb_periodiques` (dry-run par transaction annulée, `--apply`, `--limite`, `--rejets` ; ignore et compte listes virtuelles, groupes, états clôturés ; purge uniquement les lignes `legacy_*` absentes de la source ; tables absentes/vides tolérées). Hors périmètre : écrans abonnements/bulletinage, listes virtuelles/alertes e-mail/OPAC, groupes/marguerite, demandes de reproduction/réservation, modification des statuts d'exemplaires PMB, synchronisation PMB.
- UI en français.
- Settings (`app/settings.py`) : `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS` viennent de l'env (`DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, stdlib `os.environ`, sans dépendance). Modèle : `.env.example`. Ne jamais committer `.env` ni de vrai secret (fallback insecure présent uniquement pour le dev local). `MEDIA_URL = "media/"` et `MEDIA_ROOT = BASE_DIR / "media"` pour le logo ; en `DEBUG`, `app/urls.py` sert les médias.
- Dépôt propre pour push GitHub : `env/`, `node_modules/`, `__pycache__/`, `*.pyc`, `db.sqlite3`, `.env`, `media/` ignorés. Le tooling front se limite à `package.json`, `package-lock.json`, `assets/css/` et `static/css/` ; ne pas ajouter d'autre dossier d'outillage sans demander.
- CI : workflow Gitleaks (`.github/workflows/secret-scanning.yml`) sur push/PR vers `main` — un secret commité fait échouer la CI.

## Qualité du code et performances

Appliquer ces règles à chaque nouvelle fonctionnalité, correction ou
refactorisation, selon le périmètre concerné.

### Principes généraux

- Examiner les implémentations existantes avant de développer.
- Réutiliser les services, composants, formulaires et partials existants.
- Respecter les principes DRY, KISS et la responsabilité unique.
- Éviter les abstractions prématurées et les dépendances inutiles.
- Privilégier la lisibilité et la maintenabilité.
- Ne pas introduire de régression fonctionnelle ou de performance.
- Justifier toute nouvelle dépendance.

### Python et Django

- Respecter PEP 8 et la configuration Ruff du projet.
- Typer les fonctions lorsque cela améliore la compréhension.
- Documenter les traitements complexes.
- Garder les vues légères et déléguer la logique métier aux services lorsque
  cela est pertinent.
- Utiliser les formulaires Django pour valider les entrées.
- Éviter les traitements métier complexes dans les templates.
- Utiliser les transactions atomiques pour les opérations d'écriture
  interdépendantes.

### ORM et performances SQL

- Détecter et éliminer les requêtes N+1.
- Utiliser `select_related()` pour les relations simples nécessaires.
- Utiliser `prefetch_related()` pour les relations multiples nécessaires.
- Éviter les requêtes ORM dans les boucles et les templates.
- Éviter les évaluations répétées de QuerySets.
- Éviter les `count()` redondants.
- Utiliser `exists()` lorsqu'un simple test d'existence suffit.
- Mutualiser les agrégations lorsque cela réduit le coût SQL.
- Utiliser `annotate()`, `aggregate()`, `Exists()` et `Subquery()` lorsque leur
  utilisation est justifiée.
- Utiliser `only()`, `defer()`, `values()` et `values_list()` lorsque cela
  réduit réellement les données chargées.
- Ne pas charger intégralement une table volumineuse en mémoire.
- Utiliser `iterator()` pour les traitements séquentiels volumineux lorsque
  cela est adapté.
- Privilégier `bulk_create()` et `bulk_update()` pour les imports lorsque les
  validations et traitements métier le permettent.

### Index et recherches

- Examiner les champs utilisés dans les filtres, jointures, recherches et tris.
- Vérifier les index existants avant d'en ajouter.
- Étudier les index composites selon les requêtes réelles.
- Utiliser `QuerySet.explain()` pour analyser les requêtes coûteuses.
- Vérifier la compatibilité avec le moteur SQL cible.
- Éviter les recherches coûteuses non maîtrisées sur de gros volumes.
- Ne jamais considérer un index comme efficace sans vérification.
- Prévoir un ordre de tri déterministe pour la pagination.

### Pagination et volumétrie

- Paginer les listes potentiellement volumineuses.
- Limiter le nombre maximal de résultats par page.
- Réutiliser les totaux déjà calculés pour la pagination.
- Préserver les filtres et tris lors des changements de page.
- Réinitialiser la pagination lors d'un changement de critères.
- Tester les recherches sans résultat et les recherches très larges.
- Évaluer les performances avec une volumétrie représentative du réseau de
  médiathèques.

### JavaScript

- Privilégier le JavaScript natif pour les interactions simples.
- Utiliser `defer` lorsque cela est adapté.
- Éviter les écouteurs d'événements dupliqués.
- Utiliser la délégation d'événements pour les listes dynamiques.
- Temporiser les recherches déclenchées pendant la saisie.
- Annuler les requêtes obsolètes avec `AbortController`.
- Empêcher une ancienne réponse de remplacer un résultat récent.
- Gérer les erreurs réseau et les états de chargement.
- Éviter les manipulations DOM répétitives.
- Préserver un fonctionnement sans JavaScript lorsque possible.

### HTMX et rafraîchissement partiel

Évaluer la pertinence de HTMX pour chaque interface interactive. Son
introduction doit être justifiée par un bénéfice concret.

Cas prioritaires à étudier :

- Recherche dans le catalogue.
- Pagination des résultats.
- Filtres et tris de tableaux.
- Recherche des adhérents.
- Consultation des prêts et retards.
- Actualisation des compteurs.
- Affichage de sections secondaires à la demande.

En cas d'utilisation :

- Réutiliser les vues et services Django existants.
- Extraire les fragments HTML dans des partials réutilisables.
- Ne retourner que les fragments nécessaires.
- Éviter de recalculer les données des zones non modifiées.
- Conserver les permissions et protections CSRF.
- Préserver les URL, l'historique et la navigation arrière.
- Préserver le focus clavier et annoncer les mises à jour utiles.
- Éviter les doubles initialisations JavaScript.
- Maintenir une alternative HTML classique lorsque possible.
- Ne pas remplacer un JavaScript existant performant sans bénéfice.

### Cache

- Étudier la mise en cache des données coûteuses et peu variables.
- Privilégier les référentiels, listes de choix et données stables.
- Définir une durée de vie et une stratégie d'invalidation.
- Tenir compte des permissions et de la localisation des comptes.
- Ne jamais partager entre utilisateurs des données confidentielles.
- Éviter la mise en cache inadaptée des prêts, disponibilités, données
  personnelles et droits d'accès.
- Mesurer le bénéfice avant de complexifier l'architecture.

### Tests de performance et non-régression

- Ajouter des tests de consommation SQL sur les vues critiques.
- Utiliser `assertNumQueries()` ou `CaptureQueriesContext`.
- Comparer le nombre de requêtes avec peu puis beaucoup de résultats.
- Vérifier que le nombre de requêtes ne croît pas linéairement avec le nombre
  d'éléments affichés.
- Définir les budgets SQL à partir de mesures réelles.
- Justifier toute augmentation d'un budget existant.
- Tester les permissions sur les réponses complètes et partielles.
- Vérifier les cas sans résultat et les volumes importants.
- Utiliser exclusivement des données synthétiques ou anonymisées.
- Ne jamais déclarer une optimisation validée sans mesure.

### Accessibilité des interfaces dynamiques

En complément du socle RGAA/WCAG défini dans les conventions UI ci-dessus :

- Garantir une navigation complète au clavier.
- Préserver un focus visible et cohérent.
- Utiliser les annonces accessibles lorsque nécessaire.
- Signaler les chargements et erreurs de manière accessible.
- Vérifier les tableaux, formulaires et autocomplétions.
- Tester les interactions après remplacement dynamique du DOM.

### Vérifications obligatoires dans le workflow

Pour chaque demande concernant le code, compléter la rubrique
« Vérification » du fichier `workflow/NNN-slug/plan.md`.

Documenter les points applicables :

- Fonctionnalités et composants réutilisés.
- Risques de requêtes N+1.
- Nombre de requêtes SQL avant/après si pertinent.
- Pagination et gestion des volumes.
- Pertinence des index.
- Pertinence du cache.
- Pertinence d'un rafraîchissement partiel avec HTMX.
- Accessibilité et navigation clavier.
- Permissions et confidentialité.
- Tests ajoutés ou modifiés.
- Commandes exécutées et résultats obtenus.
- Limites et vérifications restant à effectuer.

Indiquer « Non applicable » pour les contrôles sans rapport avec la
modification.

Ne jamais présenter un test non exécuté comme réussi. Ne jamais inventer de
mesures de performance.

## Skills sécu (global, `~/.agents/skills/`)

11 skills pentest/sécu web installées en global (pentest WSTG, XSS, SQLi, CSRF, IDOR, BFLA, OWASP API Top 10, audit security-headers, hardening Docker, Trivy, Gitleaks). Les activer sur demande langage naturel ou `@id` quand on audite ou durcit l'app.
