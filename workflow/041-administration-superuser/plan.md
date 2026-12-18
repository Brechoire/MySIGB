# 041 - Zone Administration réservée au superadministrateur

## Demande

Seul le compte superadministrateur doit pouvoir voir et gérer
`/administration/` ; un compte « Structure » (`is_staff`) ne doit plus y
accéder. Expliquer aussi pourquoi `/administration/` n'apparaît pas dans les
pages accordables par groupe.

## Objectif

- Réserver `/administration/` et toutes ses sous-pages, l'annuaire et les
  fiches comptes, ainsi que l'admin Django aux seuls superusers actifs.
- Conserver les groupes de pages pour les pages fonctionnelles uniquement :
  l'administration n'est ni listée ni accordable.
- Expliquer cette règle dans l'interface de gestion des groupes.

## Todolist

- [x] Remplacer `zone_administration_requise` par `superuser_requis`
      (anonyme → connexion, authentifié non-superuser → 403) et l'appliquer à
      l'accueil Administration, aux fiches comptes, à la personnalisation et
      aux vues `acces`.
- [x] Passer le module Administration, le lien Administration de l'Accueil,
      « Comptes structures » et « Admin Django » en `superuser_only` ; retirer
      la gestion `staff_only` de la navigation.
- [x] Réserver l'annuaire, les statistiques détaillées, les liens de fiches et
      le bouton Administration de l'Accueil au superuser ; les comptes staff
      voient le compteur et le message « réservé au superadministrateur ».
- [x] Restreindre l'admin Django aux superusers (`acces/admin.py` :
      `has_permission` et formulaire de connexion), tout en laissant
      `/admin/login/` public et le changement de mot de passe forcé prioritaire.
- [x] Mettre à jour les aides de rôle et la documentation (README, AGENTS,
      COMMANDES).
- [x] Ajouter dans « Groupes et permissions » et le formulaire de groupe le
      rappel que la zone Administration, la personnalisation et la gestion des
      comptes ne sont pas des pages accordables.
- [x] Adapter les tests existants et ajouter les scénarios staff non-superuser
      / superuser (navigation, accueil, fiches comptes, admin Django, textes
      explicatifs) ; reconstruire le CSS.

## Fait

- `acces/regles.est_superuser_actif` et `acces/decorateurs.superuser_requis`
  centralisent la règle ; `home.administration`, `accounts.detail`,
  `identite.personnalisation` et les vues `acces` l'utilisent.
- Un compte `is_staff` non-superuser ne voit plus l'onglet Administration ni
  aucun lien d'administration, reçoit 403 sur `/administration/` et les fiches
  comptes, et ne peut ni ouvrir `/admin/` ni s'y connecter.
- Un superuser actif, même sans `is_staff`, accède à la zone Administration
  personnalisée et à l'admin Django.
- Les groupes de pages restent limités à Catalogue, Suivi et futures pages
  fonctionnelles ; l'interface explique explicitement que la zone
  Administration n'est pas accordable.
- Tests : 397 tests réussis, dont les scénarios de refus staff et d'accès
  superuser non-staff.

## Vérification

- [x] `manage.py check` : aucun problème.
- [x] `manage.py makemigrations --check --dry-run` : aucune migration nécessaire.
- [x] `manage.py test` : 397 tests réussis.
- [x] `ruff check .` : aucune erreur.
- [x] `npm run build:css` : CSS reconstruit.
- [x] `git diff --check` : aucune erreur.
- [ ] Contrôle visuel manuel et lecteur d'écran : non réalisés dans cette
      session ; les parcours sont couverts par les tests.
