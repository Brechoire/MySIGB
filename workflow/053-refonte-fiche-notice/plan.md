# 053 — Refonte UI/UX de la fiche notice

## Demande

Refaire au niveau design UI/UX la fiche notice `/catalogue/<id>/`
(ex. `/catalogue/129306/?next=/catalogue/auteurs/58514/?next=...`), en
conservant le parcours de retour `next`, avec un rendu responsive et conforme
RGAA 4.1.2 AA / WCAG 2.2 AA.

## Objectif

- Donner une hiérarchie claire à la fiche : retour, en-tête (type, titre,
  compléments, catégories, année, nombre d'exemplaires), disponibilité, puis
  contenu éditorial et détails.
- Rendre les exemplaires lisibles et responsives sans tableau à défilement
  horizontal, avec statut et type toujours accompagnés de leur libellé.
- Mettre en valeur les auteurs liés, le résumé et les notes ; regrouper les
  métadonnées d'édition et de description matérielle, replier les données
  techniques PMB dans un `<details>` natif.
- Supprimer les `—` parasites en n'affichant que les champs renseignés et des
  états vides explicites.
- Rester dans le design system existant (bleu-50, cartes `rounded-xl`,
  échelle 17/16/14 px, focus visible, cibles ≥ 44 px), sans nouveau thème,
  sans JavaScript et sans changement de modèle, d'URL ou de permission.

## Todolist

- [x] Enrichir le contexte de `notice_detail` sans requête supplémentaire
      (`type_principal`, `nb_exemplaires`, listes préchargées, grille adaptative).
- [x] Réécrire `catalogue/templates/catalogue/notice_detail.html`.
- [x] Étendre `lien_auteur.html` (classe optionnelle) et `icone.html`
      (`fleche-gauche`).
- [x] Ajouter le style `.fiche-metadonnees` et reconstruire `static/css/app.css`.
- [x] Adapter et compléter les tests de la fiche notice.
- [x] Vérifier en navigateur (rendu, axe, responsive, espacement du texte,
      `<details>`).

## Fait

- `catalogue/views.py` : `notice_detail` calcule `type_principal` (type
  majoritaire des exemplaires, départage alphabétique), `nb_exemplaires`,
  `responsabilites`, `categories`, `bulletins` et `a_contenu_editorial` à
  partir des objets déjà préchargés ; aucune requête ajoutée.
- `catalogue/templates/catalogue/notice_detail.html` :
  - lien de retour conservé avec icône ; en-tête bleu-50 avec type, `h1`,
    compléments, pastilles catégories/année/nombre d'exemplaires ;
  - section Exemplaires en cartes (cote, code-barres, statut avec icône +
    texte, site, section, type, bulletin) et état vide ;
  - grille `lg:grid-cols-[minmax(0,1fr)_22rem]` : Auteurs (rôles `070` →
    « Auteur », autre code → « Fonction PMB <code> », `next` conservé),
    Résumé, Notes, Bulletins, Lien ; carte Détails de la notice (Édition,
    Description matérielle, champs vides omis) et `<details>` Données
    techniques ;
  - plus aucun tableau ni défilement horizontal sur la fiche.
- `catalogue/templates/catalogue/partials/lien_auteur.html` : paramètre
  optionnel `classe` pour la cible tactile de la fiche.
- `templates/partials/icone.html` : icône `fleche-gauche`.
- `assets/css/input.css` : classe `.fiche-metadonnees` pour les groupes
  `<dl>` en blocs ; `static/css/app.css` reconstruit.
- `catalogue/tests.py` : assertion `h1` mise à jour ; nouveaux tests sur la
  structure/`details`, la grille adaptative, les détails sans champs vides,
  les rôles auteurs et `next`, les cartes d'exemplaires et le type principal.

## Vérification

- [x] `env\Scripts\python.exe manage.py check` : aucun problème.
- [x] `env\Scripts\python.exe manage.py makemigrations --check --dry-run` :
      aucune migration.
- [x] `ruff check .` : aucune erreur.
- [x] `npm run build:css` : CSS reconstruit.
- [x] `env\Scripts\python.exe manage.py test` : 540 tests réussis.
- [x] `git diff --check` : aucune erreur (seuls des avertissements CRLF).
- [x] Rendu réel de la notice 129306 (données locales) : titre, complément,
      type, catégorie, année, 3 auteurs, résumé, exemplaire et détails
      affichés ; captures 1280 px et 375 px contrôlées.
- [x] Axe (WCAG 2.0/2.1/2.2 A/AA) sur la page rendue : 0 violation,
      43 règles passées.
- [x] Responsive : `scrollWidth == innerWidth` à 320, 375, 768, 1024 et
      1440 px ; aucune régression d'espacement du texte (WCAG 1.4.12) à
      320 et 1280 px.
- [x] `<details>` Données techniques : ouverture/fermeture native vérifiée.
- [ ] Test réel avec lecteur d'écran (NVDA/VoiceOver) et appareil tactile :
      non réalisé dans cet environnement.
