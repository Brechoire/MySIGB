# Commandes MySIGB — référence

Toutes les commandes se lancent depuis la racine du dépôt. Le projet utilise
le venv local `env/` : préférer `./env/bin/python` à `python3` système.

## 1. Première installation (dans l'ordre)

```bash
# 1.1 Créer le venv si nécessaire (Python 3.12)
python3.12 -m venv env

# 1.2 Dépendances Python (runtime + Ruff)
./env/bin/pip install -r requirements-dev.txt

# 1.3 Dépendances front et CSS compilé
npm install
npm run build:css

# 1.4 Configuration locale
cp .env.example .env
# Éditer .env si besoin : DJANGO_SECRET_KEY, DJANGO_DEBUG, DJANGO_ALLOWED_HOSTS
# Le fichier est chargé automatiquement par app/settings.py.
chmod 600 .env

# 1.5 Base de données
./env/bin/python manage.py migrate

# 1.6 Premier compte administrateur
./env/bin/python manage.py createsuperuser

# 1.7 Lancer le serveur
./env/bin/python manage.py runserver
```

Ouvrir http://127.0.0.1:8000/.

Notes :

- `env/` existe déjà dans ce dépôt : sauter l’étape 1.1.
- `createsuperuser` crée un compte avec `force_password_change=True` : un
  changement de mot de passe sera demandé à la première connexion.
- Aucun groupe n'est préchargé. Après la première connexion du superuser,
  créer les groupes et y placer les comptes depuis `/administration/groupes/`
  (pages autorisées + membres). Sans groupe, un compte n'accède qu'à
  l'accueil et aux pages publiques. Les pages d'une nouvelle app/route nommée
  apparaissent automatiquement après `migrate` ou à l'ouverture de la page
  groupes ; un fichier optionnel `<app>/acces_pages.py` permet de regrouper
  plusieurs vues sous un même droit et de nommer les pages.
- Seul le compte superuser (`is_superuser`) voit et gère `/administration/`,
  l'annuaire et les fiches comptes, et `/admin/`. Le drapeau `is_staff`
  (« Structure ») est un simple attribut de profil : il ne donne aucun accès à
  l'administration, et la zone Administration n'est pas une page accordable
  par groupe.
- `npm ci` peut remplacer `npm install` pour une installation reproductible
  à partir de `package-lock.json`.
- Sans `.env`, les valeurs de développement par défaut s’appliquent. Le
  fallback de `SECRET_KEY` ne doit jamais servir en production.
- En production : `DJANGO_DEBUG=False`, `DJANGO_SECRET_KEY` aléatoire d’au
  moins 50 caractères, `DJANGO_ALLOWED_HOSTS`, TLS et proxy éventuel
  (`DJANGO_BEHIND_PROXY=True`, `DJANGO_CSRF_TRUSTED_ORIGINS`). Les cookies
  sécurisés, HSTS et la redirection HTTPS sont alors activés automatiquement.
  Vérifier avec `./env/bin/python manage.py check --deploy`.
- Restreindre les données locales sensibles : `chmod 600 .env db.sqlite3` et
  le dump PMB dans `sql/`.
- Ne jamais committer `.env`, `db.sqlite3`, `sql/` ni `node_modules/`.

## 2. Lancement quotidien

```bash
./env/bin/python manage.py runserver
```

## 3. Développement front (CSS)

```bash
# Rebuild unique après modification d’un template
npm run build:css

# Rebuild automatique pendant le développement (laisser tourner, Ctrl+C pour arrêter)
npm run watch:css
```

Le CSS source est `assets/css/input.css` ; le fichier généré
`static/css/app.css` est versionné. Après un changement de template,
reconstruire et committer le CSS.

## 4. Vérifications avant commit

```bash
./env/bin/python manage.py check
./env/bin/python manage.py makemigrations --check --dry-run
./env/bin/python manage.py test
ruff check .
npm run build:css
git diff --exit-code -- static/css/app.css
git diff --check
```

`ruff check .` utilise la configuration `ruff.toml` (Ruff est installé par
`requirements-dev.txt`).

La CI GitHub exécute ces vérifications sur Python 3.12 et 3.14, avec en plus
`check --deploy`, Gitleaks et dependency review. Les changements de code
passent par une pull request vers `main` ; activer la protection de branche
dans GitHub pour rendre les checks obligatoires. Le CSS compilé doit être
commité : le job `CSS` échoue si `static/css/app.css` n'est pas à jour.

Tests ciblés :

```bash
./env/bin/python manage.py test home
./env/bin/python manage.py test home.tests_navigation
./env/bin/python manage.py test identite
./env/bin/python manage.py test catalogue.tests_import
```

La suite complète doit finir par `OK`.

### Version et pied de page

Le pied de page affiche la version lue dans `VERSION` (racine, format
`MAJOR.MINOR.PATCH`), le dernier plan de `workflow/` et l'URL du dépôt.

```bash
# Bump : modifier VERSION et aligner package.json, puis vérifier
./env/bin/python manage.py test home.tests_version
./env/bin/python manage.py runserver
```

L'URL du dépôt se règle par `DJANGO_DEPOT_URL` (http/https uniquement) ;
sans variable, `DEPOT_URL` utilise `https://github.com/Brechoire/MySIGB`.

Avant une mise en production, lancer `manage.py check --deploy` avec
l’environnement de production réel (`DJANGO_DEBUG=False`, secret et hôtes
définis). Le seul avertissement attendu est `security.W021` si HSTS preload
n’est pas activé ; ne l’activer qu’après vérification du domaine. La CI lance
ce contrôle avec `DJANGO_SECURE_HSTS_PRELOAD=True` et une clé générée, donc
sans avertissement attendu.

### Fichiers statiques en production

```bash
npm run build:css
./env/bin/python manage.py collectstatic --noinput
```

Servir `staticfiles/` via le serveur web (avec un cache long). Définir ensuite
`DJANGO_MANIFEST_STATIC=True` dans `.env` pour obtenir des URLs versionnées
(hash) et éviter les caches obsolètes. En développement, laisser la variable
désactivée : Django sert alors `static/` directement.

Activer aussi la compression et le cache long côté serveur web. Sans URLs
versionnées, ne pas utiliser `immutable` : le navigateur garderait un ancien
CSS après un déploiement. Exemple nginx :

```nginx
gzip on;
gzip_vary on;
gzip_types text/css application/javascript application/json image/svg+xml;

location /static/ {
    expires 1y;
    add_header Cache-Control "public, immutable";
    try_files $uri =404;
}
```

Vérifier après déploiement que le CSS est bien compressé et versionné :

```bash
curl -H "Accept-Encoding: gzip" -I https://exemple.org/static/css/app.<hash>.css
```

## 5. Après une modification de modèle

```bash
./env/bin/python manage.py makemigrations
./env/bin/python manage.py migrate
./env/bin/python manage.py test
```

Après une modification de `requirements.txt` ou `requirements-dev.txt` :

```bash
./env/bin/pip install -r requirements-dev.txt
```

### Médias (logo du réseau)

Le logo est uploadé dans `media/identite/`, dossier ignoré par Git. `Pillow`
est requis (présent dans `requirements.txt`). En développement, Django sert
`/media/` lorsque `DEBUG=True`. En production, le serveur web doit servir
**uniquement** `/media/identite/` et `/media/catalogue/couvertures/` (et non
tout `MEDIA_ROOT`), pour que les futurs médias restent protégés par les
middlewares. Formats acceptés pour le logo : PNG, JPEG ou WebP, 2 Mo maximum.
`/media/identite/` est exempté des middlewares de connexion et de changement
de mot de passe pour rester visible sur la page de connexion ; la traversée
`../` est neutralisée.

Les couvertures de notices sont extraites par `import_pmb_catalogue` dans
`media/catalogue/couvertures/`, dossier ignoré par Git. En production, copier
ce dossier sur le serveur après l'import, par exemple :

```bash
rsync -av --mkpath media/catalogue/couvertures/ utilisateur@serveur:/chemin/vers/MySIGB/media/catalogue/couvertures/
```

Exemple de configuration nginx pour les deux dossiers publics :

```nginx
location /media/identite/ {
    alias /chemin/vers/MySIGB/media/identite/;
    try_files $uri =404;
}

location /media/catalogue/couvertures/ {
    alias /chemin/vers/MySIGB/media/catalogue/couvertures/;
    try_files $uri =404;
}
```

Après une modification de `package.json` :

```bash
npm install
npm run build:css
```

## 6. Imports PMB (ordre conseillé)

Prérequis :

- dump local placé dans `sql/` (dossier ignoré, ne jamais committer) ;
- base migrée ;
- superuser créé avant l’import des comptes, avec un identifiant absent du
  dump PMB.

```bash
# 6.1 Vérifier la base
./env/bin/python manage.py migrate

# 6.2 Créer le superuser avant les imports
./env/bin/python manage.py createsuperuser

# 6.3 Comptes PMB : simulation puis écriture
./env/bin/python manage.py import_pmb_users --source=sql/<dump>.sql
./env/bin/python manage.py import_pmb_users --source=sql/<dump>.sql --apply

# 6.4 Catalogue PMB : test court, puis import complet (notices, exemplaires et couvertures)
./env/bin/python manage.py import_pmb_catalogue --source=sql/<dump>.sql --limite=50
./env/bin/python manage.py import_pmb_catalogue --source=sql/<dump>.sql --limite=50 --apply
./env/bin/python manage.py import_pmb_catalogue --source=sql/<dump>.sql
./env/bin/python manage.py import_pmb_catalogue --source=sql/<dump>.sql --apply

# 6.5 Paniers d'exemplaires PMB : préparation en attente puis validation dans /administration/paniers-pmb/
./env/bin/python manage.py import_pmb_paniers --source=sql/<dump>.sql
./env/bin/python manage.py import_pmb_paniers --source=sql/<dump>.sql --apply

# 6.6 Adhérents PMB : simulation puis écriture (après le catalogue pour les sites)
./env/bin/python manage.py import_pmb_adherents --source=sql/<dump>.sql --limite=50
./env/bin/python manage.py import_pmb_adherents --source=sql/<dump>.sql --limite=50 --apply
./env/bin/python manage.py import_pmb_adherents --source=sql/<dump>.sql
./env/bin/python manage.py import_pmb_adherents --source=sql/<dump>.sql --apply

# 6.7 Prêts PMB : encours + historique (après catalogue et adhérents)
./env/bin/python manage.py import_pmb_prets --source=sql/<dump>.sql --limite=50
./env/bin/python manage.py import_pmb_prets --source=sql/<dump>.sql --limite=50 --apply
./env/bin/python manage.py import_pmb_prets --source=sql/<dump>.sql
./env/bin/python manage.py import_pmb_prets --source=sql/<dump>.sql --apply

# 6.8 Périodiques PMB : abonnements et circulation (après catalogue et adhérents)
./env/bin/python manage.py import_pmb_periodiques --source=sql/<dump>.sql --limite=50
./env/bin/python manage.py import_pmb_periodiques --source=sql/<dump>.sql
./env/bin/python manage.py import_pmb_periodiques --source=sql/<dump>.sql --apply
```

### Paniers d'exemplaires PMB

`import_pmb_paniers` lit `caddie` (type `EXPL`) et `caddie_content` dans le
dump, prépare les paniers **en attente** (aucune écriture sans `--apply`) et
s'arrête là : un superadministrateur doit ensuite corriger le propriétaire
proposé et les rôles des partages proposés, puis valider chaque panier depuis
`/administration/paniers-pmb/`. Les types `NOTI` et `BULL` sont comptés et
ignorés ; les références d'exemplaires introuvables rendent un panier
incomplet et bloquent sa validation. La sortie et `--rejets` ne contiennent
aucune valeur nominative. La provenance unique conserve la trace d'un panier
importé même s'il est supprimé localement, pour qu'il ne réapparaisse pas.

### Couvertures des notices

`import_pmb_catalogue --apply` alimente aussi les couvertures depuis
`notices.thumbnail_url` :

- les images embarquées `data:image/...;base64,...` sont validées puis
  extraites dans `media/catalogue/couvertures/` ;
- les URL d'images externes (Amazon, Decitre, etc.) sont conservées dans la
  notice et affichées directement ;
- les URL servies par PMB et les valeurs invalides sont ignorées et comptées
  (`pmb_differees`, `ignorees`), en attendant une récupération ultérieure ;
- le rapport affiche `couvertures: fichiers=… urls=… ignorees=… pmb_differees=…` ;
- la simulation sans `--apply` n'écrit aucun fichier.

Pour mettre à jour les notices et les couvertures sur une base déjà importée
(idempotent) :

```bash
./env/bin/python manage.py import_pmb_catalogue --source=sql/<dump>.sql --apply
```

Les fichiers de `media/catalogue/couvertures/` ne sont pas versionnés par Git :
les copier sur le serveur en production (voir § 5, Médias) et vérifier que le
serveur web autorise ce dossier.

Options utiles :

- `--rejets=sql/rejets-<lot>.json` : journal local des rejets (ignoré par git).
- `--garder-extraction` (catalogue, adhérents, prêts) : conserve le dossier temporaire
  pour diagnostic.
- `--limite=N` (catalogue, adhérents, prêts, périodiques) : borne le nombre de lignes par table ; pour `import_pmb_paniers`, borne le nombre de paniers `EXPL` retenus.
- `import_pmb_periodiques` : la simulation s'exécute dans une transaction annulée ; les listes virtuelles, groupes de destinataires et états clôturés sont ignorés et comptés ; la purge des lignes PMB disparues de la source est désactivée avec `--limite` ou table absente ; aucune donnée nominative dans la sortie ni dans `--rejets`.

> Le rattachement des comptes à une localisation (`users.deflt_docs_location`)
> nécessite que les sites du catalogue existent déjà : après `import_pmb_catalogue`,
> relancer `import_pmb_users --apply`, ou renseigner les localisations depuis
> `/administration/localisations-comptes/` (les comptes modifiés manuellement ne
> sont plus écrasés par les imports suivants).

Aide intégrée :

```bash
./env/bin/python manage.py import_pmb_users --help
./env/bin/python manage.py import_pmb_catalogue --help
./env/bin/python manage.py import_pmb_paniers --help
./env/bin/python manage.py import_pmb_adherents --help
./env/bin/python manage.py import_pmb_prets --help
./env/bin/python manage.py import_pmb_periodiques --help
```

Remarques :

- Les imports sont indépendants ; l’ordre comptes → catalogue → adhérents → prêts → périodiques est conseillé (les sites des adhérents viennent du catalogue ; les prêts et la circulation des périodiques relient adhérents, exemplaires, notices et bulletins). `import_pmb_prets`
  remplace les prêts en cours par l’instantané du dump (purge des prêts rendus)
  sauf avec `--limite` ou si la table `pret` est absente du dump. L’historique
  `pret_archive` (~622 000 lignes sur le dump local, import de plusieurs
  minutes) est mis à jour par upsert ; les colonnes personnelles dénormalisées
  ne sont jamais extraites.

### Adhérents et circulation sous Windows

Depuis la racine du projet, commencer par les migrations et la simulation.

```powershell
.\env\Scripts\python.exe manage.py migrate
.\env\Scripts\python.exe manage.py check
.\env\Scripts\python.exe manage.py import_pmb_adherents --source=sql/base_fourmies_19_03_2026.sql
```

Le rapport indique les effectifs par identifiant de site PMB, les dates de
naissance incomplètes ou invalides et les incohérences d'année. Un site absent,
un identifiant OPAC manquant ou un doublon bloque l'écriture. Importer d'abord
les sites avec le catalogue si nécessaire. Pour appliquer la reprise complète après contrôle :

```powershell
.\env\Scripts\python.exe manage.py import_pmb_adherents --source=sql/base_fourmies_19_03_2026.sql --apply
.\env\Scripts\python.exe manage.py test adherents
.\env\Scripts\python.exe manage.py runserver
```

Avec `--limite`, les valeurs personnalisées sont lues pour compléter les fiches
retenues. Les appartenances aux groupes existantes ne sont pas supprimées en mode
limité. Les extractions temporaires contiennent des données personnelles.

### Prêts sous Windows

Après le catalogue et les adhérents, importer les prêts en simulation puis
appliquer après contrôle des compteurs et des orphelins :

```powershell
.\env\Scripts\python.exe manage.py import_pmb_prets --source=sql/base_fourmies_19_03_2026.sql
.\env\Scripts\python.exe manage.py import_pmb_prets --source=sql/base_fourmies_19_03_2026.sql --apply
.\env\Scripts\python.exe manage.py test prets
.\env\Scripts\python.exe manage.py runserver
```

L’import couvre les prêts en cours (`pret`) et l’historique (`pret_archive`,
plusieurs minutes sur le dump local). Le rapport ne contient que des compteurs
et des identifiants de tables : aucun nom, titre ni coordonnée. Accorder le
droit « Prêts (encours, retards et historique) » dans Administration → Groupes
et permissions pour afficher `/prets/`, `/prets/retards/` et l’historique par
adhérent. Les données sont un instantané du dump : un prêt en cours dont la
date de retour prévue est antérieure au jour de consultation est compté en
retard.

### Accès lecteur OPAC

Attribuer aux agents responsables les deux droits « Adhérents » et « Gestion
des mots de passe OPAC » dans Administration → Groupes et permissions.
Dans Circulation → Prêt → Recherche emprunteur, ouvrir une fiche puis Accès OPAC.
Le mot de passe peut être défini manuellement ou choisi par l'adhérent sur
`/adherents/opac/activation/` avec le code envoyé par e-mail, valable 30 minutes.
La saisie manuelle et la génération d'un nouveau code invalident le précédent.
Les mots de passe locaux ne modifient ni PMB ni les comptes agents.

Pour l'envoi réel, configurer dans l'environnement du serveur `DJANGO_DEBUG=False`,
`DJANGO_OPAC_URL_PUBLIQUE` (origine HTTPS sans chemin), `DJANGO_DEFAULT_FROM_EMAIL`
et les variables SMTP `DJANGO_EMAIL_HOST`, `DJANGO_EMAIL_PORT`, `DJANGO_EMAIL_USER`,
`DJANGO_EMAIL_PASSWORD` et TLS ou SSL selon le serveur. Voir `.env.example`.
Le mode console est désactivé pour ces codes. Aucun envoi pendant l'import.

### Rappels sur les imports des comptes agents et du catalogue

- Les secrets PMB ne sont jamais importés. Les comptes agents importés ont un mot
  de passe inutilisable. Un admin doit définir un mot de passe dans `/admin/`
  avant leur première connexion ; toute réinitialisation admin force un
  nouveau changement à la connexion suivante.
- La sortie ne contient que des compteurs agrégés, jamais de données
  personnelles.
- Relancer `import_pmb_catalogue --apply` sur le même dump est idempotent et
  met à jour les enregistrements existants (compteur `mis_a_jour`) ainsi que
  les relations séries/collections ; sauvegarder `db.sqlite3` au préalable.
- L’import catalogue complet lit un dump volumineux (plusieurs minutes).

## 7. Réinitialiser la base locale (destructif)

```bash
# Sauvegarde de précaution
cp db.sqlite3 db.sqlite3.bak

# Repartir d’une base vide
rm db.sqlite3
./env/bin/python manage.py migrate
./env/bin/python manage.py createsuperuser
```

`db.sqlite3` est ignoré par git. Recréer les imports si nécessaire.

## 8. Dépannage rapide

| Symptôme | Cause / commande |
|---|---|
| `ModuleNotFoundError: django` | Utiliser `./env/bin/python`, puis `./env/bin/pip install -r requirements.txt`. |
| CSS absent ou obsolète | `npm install`, `npm run build:css`, puis vider le cache du navigateur. |
| `NoReverseMatch` catalogue | Vérifier `INSTALLED_APPS`, lancer `migrate`, redémarrer `runserver`. |
| Connexion impossible après import | Les comptes importés n’ont pas de mot de passe utilisable : en définir un dans `/admin/`. |
| Changement de mot de passe imposé | Normal si `force_password_change=True` : suivre le formulaire. |
| `sql/<dump>.sql` introuvable | Le chemin `--source` est relatif à la racine du dépôt ; vérifier `sql/`. |
| Aucun compte sur l’accueil | Créer un superuser ou lancer `import_pmb_users`. |
| Page en 403 « Accès refusé » | Le compte n'a pas la page dans ses groupes : ouvrir `/administration/groupes/` avec le superuser et cocher la page pour l'un de ses groupes. Un compte sans groupe n'a que l'accueil. La zone `/administration/`, les fiches comptes et `/admin/` restent réservées au superuser, même pour un compte `is_staff`. |
| Nouvelle app absente de la gestion des groupes | Vérifier que ses vues sont nommées et ses URLs incluses, lancer `migrate` ou rouvrir `/administration/groupes/` (synchronisation automatique) ; ajouter `<app>/acces_pages.py` si un libellé ou un regroupement est souhaité. |
| Logo du réseau absent | Vérifier `media/identite/`, les droits sur `MEDIA_ROOT` et l’exemption de `/media/identite/` ; redémarrer `runserver` après une modification de settings. |
| Couvertures absentes | Vérifier la migration `catalogue.0010`, relancer `import_pmb_catalogue --source=sql/<dump>.sql --apply`, vérifier la présence des fichiers dans `media/catalogue/couvertures/` et l’autorisation serveur de `/media/catalogue/couvertures/` en production. |
| Logo refusé à l’upload | Formats PNG/JPEG/WebP uniquement, 2 Mo maximum ; SVG, GIF et BMP sont refusés. |
| Page « Trop de tentatives » (429) | Protection anti-brute-force (connexion, mot de passe, `/admin/login/`, clé = IP). Patienter (header `Retry-After`), puis réessayer. Seuils via `DJANGO_RATELIMIT_CONNEXION`, `DJANGO_RATELIMIT_MOT_DE_PASSE`, `DJANGO_RATELIMIT_ADMIN` (ex. `5/5m`). En production multi-workers, prévoir un cache partagé (Redis/Memcached) au lieu du cache local par processus. |
| Port 8000 déjà utilisé | `./env/bin/python manage.py runserver 8001` ou arrêter l’autre processus. |

## 9. Fichiers utiles

- `README.md` : présentation et installation rapide.
- `AGENTS.md` : conventions et commandes agent.
- `acces/` : groupes, permissions de pages et page superuser `/administration/groupes/`.
- `identite/` : identité du réseau et page de personnalisation superuser.
- `scripts/README.md` : conventions des scripts d’import autonomes.
- `workflow/` : plans et changelog (affiché dans `/suivi/`).
- `docs/sql/` : analyse et mapping PMB.
