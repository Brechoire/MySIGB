# 019 — Correctifs sécurité app accounts

## Demande

Suite à l'audit sécurité de l'app `accounts` (session du 26/11/2026), appliquer
les correctifs prioritaires : configuration de production, forçage du mot de
passe après réinitialisation admin, contournement via `/admin/`, réutilisation
de l'ancien mot de passe. Le mapping fin des rôles PMB et les mesures de
durcissement (limitation de tentatives, MFA) restent à décider.

## Objectif

- Rendre `.env` réellement effectif et refuser une configuration de production
  dangereuse par défaut.
- Garantir qu'une réinitialisation de mot de passe (admin ou vue dédiée)
  réactive `force_password_change`.
- Empêcher le contournement du changement forcé via l'interface admin.
- Interdire la réutilisation immédiate de l'ancien mot de passe.
- Conserver les tests et le comportement existants.

## Todolist

- [x] Écrire les tests RED : signal de forçage, reset admin, bypass `/admin/`,
  réutilisation de l'ancien mot de passe, chargeur `.env`.
- [x] Vérifier que chaque test échoue pour la bonne raison.
- [x] Implémenter le chargeur `.env` + réglages de production sûrs.
- [x] Implémenter le signal `pre_save` de forçage et retirer le code mort de
  `CompteAdmin.save_model`.
- [x] Restreindre l'exemption `/admin/` du middleware et autoriser seulement
  les chemins de sortie/changement de mot de passe.
- [x] Ajouter le formulaire de changement de mot de passe interdisant la
  réutilisation de l'ancien.
- [x] Mettre à jour `.env.example`, `README.md` et `COMMANDES.md`.
- [x] Vérifier : tests `accounts`, suite complète, `check`, `check --deploy`
  avec un environnement de production simulé.

## Fait

- `app/env.py` : chargeur `.env` sans dépendance, sans écraser l'environnement
  existant (commentaires, `export`, guillemets, BOM).
- `app/settings.py` : chargement de `.env`, `DEBUG` insensible à la casse,
  refus de démarrer en production sans `DJANGO_SECRET_KEY` valide (>= 50
  caractères), cookies sécurisés/HSTS/redirection HTTPS quand `DEBUG=False`,
  en-tête proxy et origines CSRF configurables, email SMTP en production.
- `accounts/models.py` : signal `pre_save` qui réactive
  `force_password_change` dès que le hash du mot de passe change.
- `accounts/admin.py` : suppression du `save_model()` inefficace ; le signal
  couvre la page de réinitialisation de l'admin Django.
- `accounts/middleware.py` : `/admin/` n'est plus exempté en bloc ; seuls le
  changement de mot de passe, la déconnexion, les statiques et le logo
  d'identité restent accessibles. `X-Robots-Tag` ajouté aussi aux redirections.
- `accounts/forms.py` : `ConnexionForm` (champs requis signalés) et
  `MotDePasseChangeForm` qui refuse un nouveau mot de passe identique à
  l'ancien. `accounts/views.py` et `accounts/urls.py` utilisent ces formulaires
  (travail accessibilité conservé).
- `.env.example`, `README.md`, `COMMANDES.md` : documentation du chargement
  automatique, des réglages de production et des permissions de fichiers.

## Vérification

- `./env/bin/python manage.py test accounts` : 46 tests OK.
- `./env/bin/python manage.py test` : 161 tests OK.
- `./env/bin/python manage.py check` : 0 problème.
- `DJANGO_DEBUG=False` + secret de 64 caractères + hôte de test :
  `manage.py check --deploy` → seul avertissement `security.W021`
  (HSTS preload non activé, volontairement).
- Sans secret ou avec le placeholder `change-me` et `DJANGO_DEBUG=False` :
  démarrage refusé par `ImproperlyConfigured` (vérifié).
- Chargement réel d'un `.env` temporaire avec `DJANGO_DEBUG=False` :
  `check --deploy` passe (puis fichier supprimé).

## Reste à décider

- Mapping des rôles PMB (`users_roles*`, `rights`) et suppression du
  `is_staff=True` par défaut à l'import.
- Limitation des tentatives de connexion / MFA et journalisation des accès.
- Annuaire des comptes visible par tous les connectés (RGPD).
