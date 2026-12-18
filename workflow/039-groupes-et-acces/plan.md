# 039 - Groupes et permissions d'accès dynamiques

## Demande

Permettre au seul compte superadministrateur de créer des groupes (par exemple
« Médiathèque », « Communication », « Notices »), d'y placer des comptes et de
choisir les pages auxquelles ils donnent accès, depuis une page personnalisée
de la zone Administration et non depuis l'admin Django. Les nouvelles apps et
routes doivent être détectées automatiquement pour devenir paramétrables sans
modification du code par l'administrateur. Une installation neuve part sans
groupe préchargé.

## Objectif

- Superuser : tous les droits, sans groupe ; seul à gérer les groupes.
- Compte sans groupe : accueil et pages publiques uniquement ; toute page
  fonctionnelle répond 403.
- Groupes : union des pages autorisées ; plusieurs groupes par compte.
- Compte « Structure » (`is_staff`) : conserve la zone Administration et
  l'annuaire, sans contourner les droits de page sur Catalogue, Suivi et les
  futures apps.
- Nouvelles apps : toute vue nommée non déclarée et non exclue devient une page
  accordable ; les vues sans nom sont refusées par défaut. Un fichier optionnel
  `<app>/acces_pages.py` améliore libellés et regroupements (plusieurs vues
  sous un même droit).
- Aucun lien de l'application vers la gestion des groupes de l'admin Django.

## Todolist

- [x] Créer l'app `acces` : modèle `PageAcces`, registre de découverte,
      synchronisation des permissions `acces.page_<clé>` (post_migrate et
      ouverture de la page groupes), check système.
- [x] Ajouter `AccesPageMiddleware` après le changement de mot de passe forcé
      (fail closed, superuser prioritaire, vues exclues et ressources statiques
      hors contrôle).
- [x] Déclarer les pages et exclusions : Catalogue (Notices = liste + fiche,
      Exemplaires), Suivi (index + détail) ; exclusions accueil, accessibilité,
      robots, authentification, fiche compte, administration, personnalisation,
      gestion des groupes et namespace `admin`.
- [x] Créer `/administration/groupes/` (liste, création, modification,
      suppression avec confirmation POST), réservé aux superusers : nom validé,
      pages regroupées par app, membres non-superusers, permissions étrangères
      et superusers membres préservés, sélection strictement limitée au
      catalogue.
- [x] Remplacer le lien « Groupes et permissions » de l'admin Django par la
      page personnalisée dans la navigation et l'accueil Administration.
- [x] Filtrer navigation, onglets, sidebar, pied de page, accueil et liens
      croisés du catalogue avec les mêmes règles ; l'onglet d'un module mène à
      sa première page autorisée (Exemplaires seul → `/catalogue/exemplaires/`).
      Afficher les groupes en lecture seule sur la fiche compte.
- [x] Adapter les tests existants (Attribuer explicitement les pages via
      groupes, sans passer les comptes de test en superuser) et ajouter les
      tests de registre, synchronisation, contrôle d'accès, découverte
      automatique, interface et navigation.
- [x] Reconstruire le CSS, mettre à jour README, AGENTS, COMMANDES et passer la
      version à `0.3.0`.

## Fait

- App `acces/` : `PageAcces` (migration `0001_initial`), registre basé sur le
  URLconf et les `acces_pages.py` des apps, synchronisation idempotente qui
  supprime les permissions de pages obsolètes sans toucher aux autres
  permissions (y compris celles du modèle `PageAcces`).
- Middleware `AccesPageMiddleware` : anonymes laissés aux middlewares
  existants, superuser actif autorisé, vues exclues laissées à leurs
  décorateurs, permission requise pour les pages, refus des vues inconnues ou
  sans nom.
- Interface `acces/` : liste avec état vide et rappel des règles, formulaire
  unique nom + pages (fieldset/legend par app) + membres, suppression sur
  confirmation. Les superusers non-staff peuvent gérer les groupes ; un staff
  non-superuser reçoit 403.
- Navigation : `app/navigation.py` filtre liens puis modules, choisit l'URL
  d'onglet selon les droits ; le pied de page et l'accueil n'affichent plus de
  liens Catalogue/Suivi non autorisés ; les boutons croisés Notices ↔
  Exemplaires sont conditionnels ; l'état vide explique l'absence de groupe.
- Tests : 389 tests réussis, dont les nouveaux tests `acces/` (registre,
  synchronisation, découverte d'une app et d'une route sans nom via URLconf de
  test, contrôle d'accès par groupe, interface, CSRF, conservation des
  permissions étrangères, navigation et gabarits).
- Documentation : README (Groupes et accès, navigation, structure), AGENTS
  (conventions `acces/` et `acces_pages.py`), COMMANDES (première
  configuration des groupes, dépannage 403 et nouvelle app).
- Version `0.3.0` dans `VERSION`, `package.json` et `package-lock.json`.

## Vérification

- [x] `manage.py check` : aucun problème.
- [x] `manage.py makemigrations --check --dry-run` : aucune migration manquante.
- [x] `manage.py test` : 389 tests réussis (base de test créée et détruite).
- [x] `ruff check .` : aucune erreur.
- [x] `npm run build:css` exécuté après les modifications de gabarits ; CSS
      versionné à jour.
- [x] `git diff --check` : aucune erreur d'espace ou de fin de ligne.
- [ ] Contrôle visuel manuel dans un navigateur et lecteur d'écran : non
      réalisé dans cette session ; la structure accessible (fieldset/legend,
      labels, caption/scope, messages) est couverte par les tests de gabarit.
