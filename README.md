# MySIGB

[![CI](https://github.com/Brechoire/MySIGB/actions/workflows/ci.yml/badge.svg)](https://github.com/Brechoire/MySIGB/actions/workflows/ci.yml)

Système intégré de gestion de bibliothèque (Django).

## Prérequis

- Python 3.12 à 3.14 (la CI teste 3.12 et 3.14)
- Node.js 20+ (build CSS Tailwind / Preline ; la CI utilise Node 24)

## Installation

```bash
# Si le venv n'existe pas encore (Python 3.12)
python3.12 -m venv env

./env/bin/pip install -r requirements-dev.txt
npm install
npm run build:css
cp .env.example .env
./env/bin/python manage.py migrate
./env/bin/python manage.py createsuperuser
./env/bin/python manage.py runserver
```

`requirements-dev.txt` inclut `requirements.txt` et Ruff ; en production,
`requirements.txt` suffit.

Ouvrir http://127.0.0.1:8000/

> `.env` est chargé automatiquement par `app/settings.py` s'il existe, sans
> écraser les variables déjà exportées. En production, définir
> `DJANGO_DEBUG=False`, une `DJANGO_SECRET_KEY` aléatoire d'au moins 50
> caractères et `DJANGO_ALLOWED_HOSTS`, puis lancer
> `./env/bin/python manage.py check --deploy`. Restreindre les permissions :
> `chmod 600 .env db.sqlite3`.

> Référence complète et ordonnée (imports PMB, tests, watch CSS, dépannage) :
> [`COMMANDES.md`](COMMANDES.md).

## Front-end

Le CSS est compilé localement avec Tailwind CSS v4 et Preline UI v5 :

- source : `assets/css/input.css`
- sortie versionnée : `static/css/app.css`

Après une modification de template, relancer `npm run build:css` (ou
`npm run watch:css` pendant le développement).

## Navigation

Le header expose les modules accessibles au compte (Accueil, Catalogue,
Circulation, Suivi, et Administration pour le superadministrateur uniquement). La sidebar est
contextuelle : elle change selon l'onglet actif et ses groupes sont repliables
sans JavaScript. Un module ou un lien n'apparaît que si le compte a accès à au
moins une de ses pages ; l'onglet mène directement à la première page
autorisée. Le registre des modules et des liens se trouve dans
`app/navigation.py`.

## Groupes et accès

Les accès aux pages fonctionnelles se gèrent dans
`/administration/groupes/`, réservé aux superusers :

1. créer un groupe (par exemple « Médiathèque », « Communication »,
   « Notices ») ;
2. cocher les pages que le groupe autorise ;
3. cocher les comptes membres du groupe.

Le compte superadministrateur a toujours tous les droits et n'a pas besoin de
groupe. Un compte sans groupe accède uniquement à l'accueil et aux pages
publiques. Un compte « Structure » (`is_staff`) n'a aucun droit
d'administration : la zone `/administration/`, l'annuaire des comptes, les
fiches comptes et l'admin Django (`/admin/`) sont réservés au
superadministrateur. Un compte peut appartenir à plusieurs groupes : ses accès
sont leur union. Aucun groupe n'est créé par défaut.

La zone Administration, la personnalisation et la gestion des comptes ne
figurent pas dans les pages accordables : elles ne peuvent jamais être
déléguées par un groupe.

Les pages protégées sont déclarées dans les modules optionnels
`<app>/acces_pages.py` (`PAGES`, `VUES_EXCLUES`). Toute vue nommée non déclarée
et non exclue est détectée automatiquement comme une page accordable (une page
par vue, rattachée à son app) : ajouter une app ou une route nommée suffit à la
faire apparaître dans la gestion des groupes après migration ou ouverture de la
page. Les vues sans nom ne sont pas accordables. La synchronisation crée aussi
les permissions Django `acces.page_<clé>`, utilisées par le middleware
`AccesPageMiddleware` ; l'admin Django n'est plus le parcours de gestion des
groupes.

## Catalogue et couvertures

Les notices affichent une couverture sur la fiche notice et dans les cartes
du catalogue, avec le visuel « Pas de couverture » lorsqu'aucune image n'est
disponible ou ne se charge pas. L'import `import_pmb_catalogue` lit
`notices.thumbnail_url` : les images embarquées (`data:image/...;base64,...`)
sont extraites dans `media/catalogue/couvertures/` (non versionné, à copier
sur le serveur), les URL d'images externes (Amazon, Decitre, etc.) sont
conservées dans `Notice.couverture_url`, et les URL servies par PMB sont
différées pour une récupération ultérieure.

Depuis la fiche d'une notice, le bouton « Modifier la notice » ouvre un
formulaire prérempli pour les champs éditables et la couverture (page
`catalogue_modification`, à accorder dans les groupes). Une couverture ajoutée
par fichier est convertie et optimisée en WebP avec aperçu avant enregistrement ;
les modifications locales sont protégées des réimports PMB ultérieurs.

La fiche notice et la liste des exemplaires affichent la situation réelle de
chaque exemplaire : lorsqu'un prêt est en cours, « Emprunté » remplace le
libellé PMB (« Empruntable », etc.). Le retour prévu et le badge « En retard de
N jours » (code couleur configurable des retards) ne sont affichés qu'aux
comptes autorisés à consulter les prêts ; aucune donnée nominative (nom,
prénom, coordonnées) n'est exposée dans le catalogue. Le libellé « Emprunté »
ouvre la fiche de l'adhérent emprunteur (avec retour vers la page d'origine) si
le compte a aussi accès aux adhérents, sinon la page des prêts de cet adhérent
s'il a accès aux prêts. Sans prêt en cours, le statut PMB reste affiché.

## Adhérents

La page `/adherents/` est un miroir en lecture seule des lecteurs PMB (liste,
recherche par nom, prénom ou code-barres, filtres par catégorie, site et
statut, fiche détaillée). Elle est accordée par la page « Adhérents » dans les
groupes ; sans cette permission, le module et ses pages sont inaccessibles.

Circulation → Prêt → Médiathèques regroupe les adhérents par site. Les couleurs
Catalogue (orange) et Circulation (bleu) s’inversent depuis la barre latérale
pour chaque compte connecté. Le module Administration garde un accent rouge
fixe sur son onglet et sa barre latérale, sans recolorer le contenu des pages.

Les coordonnées, la naissance et l'identifiant OPAC restent réservés aux fiches.
Les mots de passe PMB, jetons MFA et données LDAP sont exclus. Le droit supplémentaire
« Gestion des mots de passe OPAC » permet la réinitialisation des accès locaux.
Les paramètres d’envoi et les commandes Windows figurent dans `COMMANDES.md`. L'import
se fait avec `import_pmb_adherents` (simulation par défaut, `--apply` pour
écrire), après le catalogue pour rattacher les sites.

## Prêts

`/prets/` présente les prêts en cours (recherche, filtres par statut et site,
tri, pagination) ainsi que trois compteurs globaux : prêts en cours, dont en
retard, et taux de retard (pourcentage de prêts en retard parmi les prêts en
cours). `/prets/retards/` présente les retards et
`/prets/adherents/<empr_id>/` les prêts en cours et l'historique paginé d'un
adhérent. L'ensemble est accordé par la page « Prêts (encours, retards et
historique) » dans les groupes ; sans ce droit, la liste des adhérents masque
les compteurs de prêts et la fiche n'affiche pas la section Prêts. Sur la fiche
d'un adhérent, les cinq derniers prêts archivés sont présentés en fiches
synthétiques avec le titre du document, la cote, la localisation et le
code-barres de l'exemplaire, les dates, la durée et les prolongations ; le
bouton « Voir tout l’historique » ouvre la page dédiée
`/prets/adherents/<empr_id>/historique/` (prêts archivés seuls, du plus récent
au plus ancien, paginés par 20 avec le composant de pagination commun). La page
`/prets/adherents/<empr_id>/` (lien « Voir les prêts ») reprend les prêts en
cours et le même historique paginé. Un prêt est
en retard lorsque sa date de retour prévue est non nulle et antérieure au jour
de consultation (pas de jours de grâce ; échéance inconnue jamais en retard).
Dans le module Circulation, un widget sous la sidebar résume les retards en
cours (nombre de prêts, adhérents concernés, retard le plus long) et renvoie
vers `/prets/retards/`, qui détaille chaque prêt avec ses jours de retard. Il
n'est affiché qu'aux comptes autorisés à consulter les prêts. Pour un compte
non-superuser rattaché à une localisation (`Compte.site`), le widget et la page
des retards ne comptent et n'affichent que les prêts dont l'exemplaire relève
de cette localisation ; les superusers et les comptes sans localisation voient
tous les sites. Sur `/prets/` comme sur `/prets/retards/`, la liste n'est pas
chargée à la simple ouverture de la page : elle s'affiche après validation du
formulaire de recherche (même sans critère) ou lorsqu'un critère ou un tri
figure dans l'URL ; sur les retards, les trois indicateurs en tête suivent la
recherche et la localisation sélectionnées. Dans le tableau, chaque en-tête
(Adhérent, Document, Exemplaire, Prêté le, Retour prévu, Retard) est cliquable
pour trier par ordre croissant ou décroissant (`aria-sort`). Un code couleur
par ancienneté du retard colore les badges (seuils et palette accessibles AA
configurables par le superadministrateur dans `/administration/retards/`) ; le
nombre de jours et l'icône restent toujours affichés (la légende optionnelle
n'est pas reprise sur la fiche adhérent, où les couleurs des badges restent
actives), la couleur n'étant jamais le seul indicateur. Le code couleur peut
être désactivé pour revenir au badge rouge standard.

La consultation est en lecture seule : aucun prêt, retour, prolongation,
réservation ni relance n'est saisi dans MySIGB. Les données proviennent de
`import_pmb_prets` (prêts en cours `pret` et historique `pret_archive`,
simulation par défaut, `--apply` pour écrire ; les colonnes personnelles
dénormalisées de l'historique ne sont pas importées), après le catalogue et
les adhérents. Les données affichées sont un instantané du dump importé : à la
date du jour, un prêt dont l'échéance est passée apparaît en retard.

## Circulation des périodiques

`/periodiques/circulation/` gère la circulation des bulletins de périodiques.
La page accordable « Circulation des périodiques » (groupe « Périodiques » dans
les groupes et permissions) ajoute un groupe « Périodiques » dans la sidebar
du module Circulation. Elle permet de scanner le code-barres d'un exemplaire de
bulletin, de filtrer par localisation, abonnement actif et périodique, de
consulter les documents groupés par statut (« À faire circuler », « En cours de
circulation » avec badge de retard, « Sans retour »), puis d'imprimer les listes
de circulation, de retourner les bulletins sélectionnés et de supprimer les
circulations sans retour. Les actions sont validées côté serveur sur la
sélection complète et s'exécutent dans une transaction : une sélection vide,
invalide ou hors périmètre est refusée sans écriture. L'impression est une page
HTML autonome optimisée pour le navigateur (`@media print`), sans dépendance
PDF.

Comme pour les retards, un superuser ou un compte sans `Compte.site` voit
toutes les localisations avec le filtre « Localisation » ; un compte
non-superuser rattaché à un site a cette localisation imposée pour la liste, le
scan, les filtres, les actions et l'impression (paramètre `site` de l'URL
ignoré, sélecteur remplacé par « Localisation du compte »). Les destinataires
affichés sont limités au nom et au prénom, sans coordonnées.

Le socle (`Abonnement`, `ListeCirculation`, `DestinataireCirculation`,
`ExemplaireCirculation`, `EtapeCirculation`) est inspiré des tables PMB
`abts_abts`, `serialcirc`, `serialcirc_diff`, `serialcirc_expl` et
`serialcirc_circ`. En attendant les écrans dédiés de gestion des abonnements et
du bulletinage, la saisie des abonnements, listes, destinataires et inscriptions
d'exemplaires se fait dans l'admin Django réservé aux superusers.
`import_pmb_periodiques` (simulation par défaut, `--apply` pour écrire,
`--limite`, `--rejets`) importe ces tables de façon idempotente et compte les
listes virtuelles, groupes et états clôturés ignorés ; seule la purge des
lignes portant un identifiant PMB disparu de la source est effectuée. Sur le
dump local du 22/12/2026, ces tables sont vides (aucun abonnement ni suivi) ;
la page reste vide tant qu'aucun abonnement, destinataire et exemplaire n'est
enregistré. Hors périmètre : listes virtuelles et alertes e-mail/OPAC, groupes
de destinataires (« marguerite »), demandes de reproduction ou de réservation,
modification des statuts d'exemplaires PMB et synchronisation temps réel.

## Version et dépôt

La version affichée dans le pied de page est lue depuis le fichier `VERSION`
à la racine (format `MAJOR.MINOR.PATCH`). Le pied de page affiche aussi le
dernier plan du suivi (`workflow/`) et un lien vers le dépôt GitHub.

Pour une release, mettre à jour `VERSION` et aligner la version de
`package.json` dans le même commit. L'URL du dépôt est le réglage
`DEPOT_URL` (`app/settings.py`), surchargeable par `DJANGO_DEPOT_URL` ; seules
les URL `http(s)` sont affichées. Le fichier `VERSION` doit être déployé avec
le code.

## Administration des localisations de comptes

`/administration/localisations-comptes/`, réservé aux superusers, permet de
relier chaque compte agent (hors superusers, qui voient toujours tous les
sites) à une localisation ou à « Toutes les localisations (aucune) ». Le
formulaire liste les comptes avec leurs groupes en lecture seule, un choix de
localisation par compte et un enregistrement global atomique ; seuls les
comptes modifiés sont mis à jour et marqués comme définis manuellement, ce qui
empêche `import_pmb_users` de réécrire ensuite leur localisation. La page est
accessible RGAA/WCAG AA et responsive (une ligne par compte, empilée sur
mobile).

## Personnalisation du réseau

L'identité du réseau (nom, accroche, description, logo) est modifiable depuis
`/administration/personnalisation/`, réservé aux superusers. Ces valeurs
remplacent « MySIGB » dans le titre, le header, le footer et les titres de
pages. Le logo est uploadé dans `media/identite/` (ignoré par Git) ; `Pillow`
est requis. Sans logo, l'icône livre actuelle est utilisée. En production, ne
servir que `/media/identite/`, pas tout le dossier `media/`.

## Qualité et CI

Les pull requests vers `main` sont vérifiées par GitHub Actions :

- Ruff, `manage.py check`, contrôle des migrations et suite de tests sur
  Python 3.12 et 3.14 ;
- `check --deploy` avec une clé générée à la volée ;
- reconstruction du CSS et contrôle que `static/css/app.css` est à jour ;
- Gitleaks et dependency review.

Les commandes locales équivalentes sont dans [`COMMANDES.md`](COMMANDES.md).
Les changements de code passent par une pull request vers `main` ; la
protection de branche (PR obligatoire + checks requis) est à activer dans les
réglages GitHub.

## Structure

- `COMMANDES.md` : référence des commandes (installation, dev, imports, dépannage)
- `VERSION` : version du projet affichée dans le pied de page
- `app/` : configuration Django (settings, urls, navigation)
- `acces/` : groupes, permissions de pages et page superuser `/administration/groupes/`
- `home/` : page d'accueil (`/`) et accueil administration (`/administration/`)
- `accounts/` : connexion, comptes agents et localisations (`/administration/localisations-comptes/`)
- `catalogue/` : consultation du catalogue
- `adherents/` : consultation des adhérents (données personnelles, accès par groupe)
- `prets/` : prêts en cours, retards et historique par adhérent (lecture seule, accès par groupe)
- `periodiques/` : circulation des périodiques (abonnements, listes, destinataires et suivi des bulletins ; accès par groupe)
- `changelog/` : suivi des travaux (`/suivi/`)
- `identite/` : identité du réseau et page de personnalisation superuser
- `.github/` : workflows CI, Dependabot et modèle de PR
- `workflow/` : plans de suivi des demandes
- `templates/` : gabarit `base.html` + partials (`header`, `sidebar`, `footer`, `messages`)
- `assets/css/` : source Tailwind
- `static/css/` : CSS compilé
- `media/identite/` : logos uploadés (ignoré par Git)
