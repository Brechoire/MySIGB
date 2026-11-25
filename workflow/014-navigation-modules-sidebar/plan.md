# 014 — Navigation par modules : header PMB-like + sidebar contextuelle

## Demande

Reproduire le principe de navigation de PMB : un header avec des onglets de
modules (Catalogue, etc.) et une sidebar à gauche qui change selon l'onglet
actif. L'onglet Catalogue doit par exemple afficher les groupes Recherche,
Documents, Périodiques, etc.

## Objectif

- Header à deux niveaux : identité/utilisateur, puis onglets de modules avec
  état actif.
- Sidebar contextuelle générée depuis un registre Python (`app/navigation.py`)
  et exposée par un context processor.
- Modules réellement disponibles : Accueil, Catalogue, Suivi et Administration
  (staff). Les fonctions futures du catalogue sont visibles en « à venir »,
  non cliquables.
- Groupes de sidebar repliables en `<details>` (sans JavaScript), lien actif
  surligné, menu mobile repliable.
- Page d'accueil Administration (staff) pour que l'onglet garde le même shell.
- Conserver l'identité MySIGB actuelle (bleu/gris, coins arrondis).

## Todolist

- [x] Tests navigation (header, sidebar par module, auth sans sidebar, admin staff) — RED
- [x] `app/navigation.py` : registre modules/groupes/liens + context processor
- [x] `home:administration` : vue staff, URL, template, tests
- [x] `partials/sidebar.html` + header à onglets + shell `base.html` responsive
- [x] Ancres `home` et `changelog` pour les liens de sidebar
- [x] Build CSS, ajustements visuels desktop/mobile
- [x] Docs : README, AGENTS.md, ce plan
- [x] Vérifier : `npm run build:css`, `check`, `test`, rendu Chrome desktop/mobile
- [x] Notes de version : `workflow/015-notes-de-version`.
- [ ] Prochaine demande fonctionnelle : créer `workflow/016-...`

## Fait

- `app/navigation.py` : registre des modules Accueil, Catalogue, Suivi et
  Administration (staff), avec groupes/liens, liens « à venir », liens
  externes admin et filtrage staff. Context processor `navigation` ajouté aux
  `TEMPLATES`.
- Header : barre supérieure (marque, utilisateur, déconnexion) + onglets de
  modules avec soulignement actif et `aria-current`. Les onglets sont masqués
  sur les pages d'authentification et pour les anonymes.
- Sidebar : `templates/partials/sidebar.html`, groupes repliables en
  `<details>` (aucun JS), groupe actif ouvert, liens actifs surlignés, entrées
  futures marquées « À venir », icône pour les liens sortant vers l'admin.
- Layout : sidebar sticky à gauche sur desktop, menu `<details>` repliable sur
  mobile, contenu en `min-w-0 flex-1`, largeur globale portée à 96rem.
- Page `/administration/` (staff) : cartes vers comptes, groupes et admin
  Django, plus rappel de la commande d'import PMB ; l'onglet Administration
  conserve le shell et sa sidebar.
- Ancres ajoutées : `#comptes` et `#fonctionnalites` sur l'accueil,
  `#dernier` et `#historique` sur le suivi.
- Catalogue : sidebar PMB-like avec Recherche (Notices, Exemplaires) puis
  Documents, Périodiques, Panier, Collecte, Égabrages, Externe en « à venir ».
- Responsive corrigé : nom complet masqué dans le header mobile, sous-titre de
  marque masqué, header en `flex-wrap` pour éviter tout débordement.
- Aucun JS ajouté ; le CSS reste compilé par Tailwind/Preline.

## Vérification

- `npm run build:css` : OK (Tailwind 4.3.5, `static/css/app.css` ≈ 69 Ko).
- `./env/bin/python manage.py check` : 0 problème.
- `./env/bin/python manage.py test` : 92/92 OK, dont 10 tests de navigation.
- Rendu Chrome headless : accueil, catalogue, administration et connexion en
  desktop 1440 px ; accueil et catalogue en mobile 390 px. Header à onglets,
  sidebar contextuelle, groupes ouverts/fermés et menu mobile conformes.
