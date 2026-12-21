# 063 — Modification d'une fiche adhérent et mot de passe OPAC

## Demande

Depuis la fiche d'un adhérent, pouvoir demander sa modification et afficher un
formulaire pour modifier les diverses informations. Le formulaire de
modification du mot de passe OPAC ne doit plus apparaître directement sur la
fiche : il ne doit être accessible que depuis la modification de l'adhérent.

## Objectif

Ajouter un formulaire d'édition local de la fiche, protégé par un droit dédié,
et déplacer la gestion du mot de passe OPAC dans cette page de modification
tout en conservant la fiche en lecture seule.

## Todolist

- [x] Ajouter `ModifierAdherentForm` (identité, coordonnées, adhésion,
  catégorie, statut, code statistique, site, dates, options, message).
- [x] Ajouter la route `/adherents/<empr_id>/modifier/` et la page accordable
  `adherents_modification` (nécessite aussi `adherents_lecteurs`).
- [x] Ajouter le bouton « Modifier la fiche » sur la fiche, visible selon le
  droit de modification.
- [x] Retirer les formulaires OPAC de la fiche et les déplacer dans la page de
  modification ; exiger aussi `adherents_modification` pour `gerer_opac`.
- [x] Créer le gabarit `modifier.html` avec résumé d'erreurs accessible,
  sections, boutons Enregistrer/Annuler et retour `next` sûr.
- [x] Ajouter les tests et mettre à jour la documentation/version.

## Fait

- `adherents/forms.py` : `ModifierAdherentForm` (ModelForm), champs date au
  format `AAAA-MM-JJ` avec input `type=date`, libellés/aides, mise à jour de
  `date_modification` à l'enregistrement.
- `adherents/views.py` : vue `modifier` (`@never_cache`, contrôle
  `adherents:detail` + permission de page `adherents_modification`), message de
  confirmation, redirection vers la fiche avec `next` sûr ; `detail` ne fournit
  plus `form_opac` ; helper `url_retour_sure` partagé dans `services.py`.
- `adherents/urls.py` et `adherents/acces_pages.py` : route `adherents:modifier`
  et page `adherents_modification` (« Modification des adhérents », ordre 15) ;
  `adherents_opac` précise qu'il exige aussi la modification.
- `adherents/opac.py` : `gerer_opac` exige `adherents:modifier` en plus de
  `adherents:detail` ; formulaire de mot de passe invalide réaffiché dans la
  page de modification (`modifier.html`) avec les erreurs ; redirection avec
  `next` sûr.
- `adherents/templates/adherents/detail.html` : bouton « Modifier la fiche »
  (si `adherents:modifier`), section Accès OPAC en lecture seule avec renvoi
  vers la modification.
- `adherents/templates/adherents/modifier.html` : formulaire en sections
  Identité / Coordonnées / Adhésion et lecture, résumé d'erreurs avec liens
  vers les champs, boutons Enregistrer/Annuler, avertissement de réimport PMB,
  section Accès OPAC avec envoi de code temporaire et mot de passe manuel.
- `assets/css/input.css` : styles des inputs `type=date` ; CSS reconstruit.
- Tests `adherents` et `acces` mis à jour : droits, champs, enregistrement,
  validation, `next` sûr, absence des formulaires OPAC sur la fiche et
  présence uniquement dans la modification.
- `AGENTS.md`, `VERSION`, `package.json` et `package-lock.json` portés à 0.11.0.

## Vérification

- [x] Tests ciblés `adherents` + `acces` : 121 tests réussis.
- [x] Suite complète : 619 tests réussis.
- [x] `ruff check .`, `manage.py check` et `makemigrations --check --dry-run`
  sans erreur.
- [x] Contrôle navigateur : fiche sans formulaire de mot de passe, bouton
  « Modifier la fiche », formulaire d'édition avec champs et dates, axe WCAG
  2.2 AA sans violation.
- [ ] Non vérifié : lecteur d'écran réel et appareil tactile physique.
