# 057 — App `adherents` (lecteurs PMB en lecture seule)

## Demande

Déterminer la prochaine étape du SIGB et créer l'app correspondante : les
adhérents, avant la circulation (prêts et retours).

## Objectif

Reprendre les lecteurs PMB dans une app Django dédiée, en lecture seule comme
le catalogue, avec un import idempotent et des pages protégées par groupe.
Les secrets PMB ne sont jamais importés et les données personnelles ne sont
consultables que sur la fiche d'un compte autorisé.

## Todolist

- [x] Créer l'app `adherents` : modèles miroirs (`empr`, référentiels,
  `empr_groupe`) et migration initiale.
- [x] Implémenter `import_pmb_adherents` (extraction en flux, lots, dry-run
  par défaut, idempotence, rejets sans valeurs).
- [x] Ajouter les pages `/adherents/` (liste, recherche, filtres, tri,
  pagination) et `/adherents/<empr_id>/` (fiche).
- [x] Déclarer la page accordable `adherents_lecteurs` et le module
  « Adhérents » dans la navigation.
- [x] Enregistrer les modèles dans l'admin Django en lecture seule.
- [x] Tester modèles, import, vues, droits, navigation et admin.
- [x] Documenter et mettre à jour la version.

## Fait

- Modèles : `Adherent`, `CategorieAdherent`, `CodeStatAdherent`,
  `StatutAdherent`, `GroupeAdherent`, `AdhesionGroupe` ; identifiants PMB
  conservés en `legacy_*`. Colonnes exclues : `empr_login`,
  `empr_password`, `empr_password_is_encrypted`, `empr_digest`,
  `cle_validation`, `empr_pnb_password*`, `mfa_*`, `empr_ldap`.
- Import : `import_pmb_adherents --source=... [--apply] [--limite=N]
  [--rejets=...]` (simulation par défaut, état existant mis à jour,
  appartenances aux groupes remplacées à l'identique, références inconnues
  laissées nulles et comptées). Sortie et rejets limités aux compteurs,
  motifs et numéros de ligne ; aucune valeur personnelle.
- Vues : liste paginée avec recherche par nom, prénom ou code-barres
  (plusieurs mots), filtres catégorie/site/statut, tris nom, prénom,
  code-barres, adhésion, expiration ; fiche avec adhésion, groupes et
  coordonnées. La liste n'affiche aucune coordonnée.
- Accès : une page accordable `adherents_lecteurs` couvre la liste et la
  fiche ; module « Adhérents » dans `app/navigation.py` et carte d'accès
  rapide sur l'accueil quand le compte y a droit. Admin Django en lecture
  seule (`has_add/change/delete_permission` à False).
- Version 0.5.0 (`VERSION`, `package.json`, `package-lock.json`) ; docs
  `AGENTS.md`, `README.md`, `COMMANDES.md`, `docs/sql/MAPPING_IMPORT.md`.

## Vérification

- [x] 29 tests dédiés `adherents` : import (dry-run, apply, valeurs,
  références inconnues, secrets exclus, sortie/rejets sans données
  personnelles, idempotence, mise à jour, adhésions obsolètes, limite),
  vues, recherche, filtres, tris, pagination, fiche, retour sûr, droits,
  navigation et admin lecture seule.
- [x] Suite complète : 581 tests réussis.
- [x] `makemigrations --check --dry-run` et `manage.py check` sans erreur ;
  Ruff sans erreur ; CSS reconstruit.
- [ ] Non vérifié : import sur le dump PMB réel (commande prête, dry-run puis
  apply à lancer localement) ; test avec lecteur d'écran ou appareil tactile
  physique.
