# 071 — Code couleur des retards et paramètres d'administration

## Demande

Colorer les badges de jours de retard dans les tableaux selon leur ancienneté
(par exemple moins de 15 jours en jaune, 15 jours en orange, un mois en rouge)
avec des couleurs accessibles RGAA/WCAG, pour permettre aux bibliothécaires de
repérer l'urgence. Ajouter dans la sidebar Administration un onglet dédié pour
configurer les seuils, les couleurs et l'affichage.

## Objectif

- Palette accessible AA (contraste texte/fond ≥ 7:1) : jaune (ambre), orange,
  rouge, rose, violet, gris ; le badge conserve l'icône, le texte « En retard
  de N jours » et une légende, jamais la couleur seule.
- Trois niveaux par défaut : niveau 1 modéré (1–14 jours, jaune), niveau 2 à
  surveiller (15–29 jours, orange), niveau 3 critique (30 jours et plus, rouge).
- Seuils réglables (`seuil_niveau_2` par défaut 15, `seuil_niveau_3` par défaut
  30, seuil 3 strictement supérieur au seuil 2) et couleur choisie parmi la
  palette pour chaque niveau.
- Options d'affichage : activer/désactiver le code couleur (désactivé : badge
  rouge standard), afficher/masquer la légende au-dessus des tableaux.
- Page superuser `/administration/retards/` (`prets_admin:parametres`) : carte
  sur `/administration/`, lien dans la sidebar Administration, formulaire
  accessible/responsive avec aperçu des plages et validation serveur.
- Lecture seule sur les prêts : aucune modification des données de prêt.

## Todolist

- [x] Ajouter `ParametresRetards` (singleton pk=1, `COULEURS_RETARD`,
  `niveau_pour`, `couleur_pour`, `clean` croisé) dans `prets/models.py` et la
  migration `0002_parametresretards.py` avec création de la ligne par défaut.
- [x] Ajouter `ParametresRetardsForm` dans `prets/forms.py` et la vue
  superuser `parametres_retards` + URL `prets_admin:parametres`
  (`/administration/retards/`), exclue de `PageAcces`.
- [x] Créer `prets/templates/prets/administration_parametres.html` (aperçu des
  niveaux, options d'affichage, seuils, couleurs, aide accessibilité, erreurs
  `role="alert"`, `focus-erreur.js`).
- [x] Ajouter la carte sur le tableau de bord `/administration/` et le lien
  « Paramètres des retards » dans la sidebar Administration.
- [x] Passer `parametres_retards` aux vues qui affichent le tableau des prêts
  (`prets.views`, `adherents.views.detail` uniquement avec le droit Prêts).
- [x] Ajouter le filtre `couleur_retard`, `data-couleur` sur le badge,
  `legende_retards.html`, et les variantes CSS accessibles dans
  `assets/css/input.css` ; reconstruire `static/css/app.css`.
- [x] Écrire les tests : bornes et couleurs, seuils invalides, rendu par défaut,
  couleurs personnalisées, code désactivé, légende masquée, accès et
  enregistrement de la page d'administration, navigation et tableau de bord.
- [x] Mettre à jour `AGENTS.md`, `README.md`, `VERSION`, `package.json`,
  `package-lock.json` (0.15.0) et ce plan.
- [x] Vérifier check, migrations, Ruff, suite complète, build CSS, navigateur
  bureau/mobile et Axe WCAG 2.2 AA.

## Fait

- `prets/models.py` : `COULEURS_RETARD` et `ParametresRetards` (singleton
  `charger()`, `code_couleur_actif`, `afficher_legende`, `seuil_niveau_2`,
  `seuil_niveau_3`, `couleur_niveau_1/2/3`, `niveau_pour`, `couleur_pour`,
  `clean` interdisant un seuil 3 ≤ seuil 2) ; migration `0002` avec
  `RunPython` de création de la ligne par défaut.
- `prets/forms.py` : `ParametresRetardsForm` (widgets nombre bornés et
  checkboxes dimensionnés).
- `prets/views.py` : `parametres_retards` (`@superuser_requis`,
  GET/POST, message de succès, rechargement de l'aperçu en cas d'erreur),
  `parametres_retards` passe dans `_liste_prets` et `adherent_detail`.
- `adherents/views.py` : `ParametresRetards.charger()` ajouté au contexte de la
  fiche uniquement lorsque `prets:index` est autorisé.
- `prets/urls_administration.py`, `app/urls.py`, `app/navigation.py` :
  `/administration/retards/`, lien « Paramètres des retards » et vue active.
- `prets/acces_pages.py` : `VUES_EXCLUES = ("prets_admin:parametres",)`.
- `home/templates/home/administration.html` : carte « Paramètres des retards »
  et grille 3 colonnes.
- `prets/templatetags/prets_ui.py` : filtre `couleur_retard`.
- `prets/templates/prets/partials/table_prets.html` : `data-couleur` sur le
  badge de retard et inclusion de la légende.
- `prets/templates/prets/partials/legende_retards.html` : légende des trois
  plages avec badges colorés et noms de couleurs.
- `assets/css/input.css` : variantes `jaune` (amber), `orange`, `rouge`,
  `rose`, `violet`, `gris` pour `.badge-pret[data-variante="retard"]`.
- Tests : nouvelles classes `ParametresRetardsTest`,
  `AffichageCouleursRetardsTest`, `AdministrationParametresRetardsTest` dans
  `prets/tests.py`, mises à jour `home/tests_navigation.py`.

## Vérification

- [x] `manage.py check` sans erreur ; `makemigrations --check --dry-run` :
  aucun changement.
- [x] `ruff check .` : tout passe.
- [x] `manage.py test` : 695 tests réussis.
- [x] `npm run build:css` : `static/css/app.css` reconstruit.
- [x] Contrastes AA/AAA calculés (texte sur fond) : jaune 8,75:1, orange
  8,83:1, rouge 7,60:1, rose 7,30:1, violet 8,19:1, gris 13,34:1.
- [x] Navigateur (Playwright) à 1 440 px et 320 px : `/administration/retards/`
  (aperçu 1–14 jaune, 15–29 orange, 30+ rouge, champs seuils/couleurs/options,
  `scrollWidth == innerWidth == 320`), `/prets/retards/?tri=echeance&sens=desc`
  (légende + badges colorés, aucun débordement horizontal), `/administration/`
  (5 cartes dont « Paramètres des retards ») ; Axe WCAG 2.2 AA : 0 violation
  sur les quatre pages (bureau et mobile pour la page de paramètres).
- [ ] Non vérifié : lecteur d'écran réel, appareil tactile physique, rendu
  `forced-colors` en conditions réelles.
