# 089 — Commandes d'import PMB sur la vue d'ensemble Administration

## Demande

Mettre à jour la page `/administration/` (vue d'ensemble) pour y afficher
l'ensemble des commandes d'import PMB à exécuter, dans l'ordre, avec le dump
`nom_de_la_base.sql` et `--apply` à chaque étape.

## Objectif

Rendre la section « Import PMB » du tableau de bord d'administration complète
et directement exploitable : migrations puis imports des comptes, du catalogue,
des adhérents, des prêts et des périodiques, avec le second import des comptes
nécessaire au rattachement des localisations après le catalogue.

## Todolist

- [x] Créer la branche `089-commandes-import-admin` et ce plan de suivi.
- [x] Lister les commandes ordonnées dans la section « Import PMB » du gabarit
      `home/templates/home/administration.html` avec le nom réel du dump.
- [x] Ajouter un test de contenu et d'ordre des commandes dans
      `home/tests_navigation.py`.
- [x] Bumper `VERSION`, `package.json` et `package-lock.json` en `0.26.1`.
- [x] Reconstruire le CSS et exécuter les vérifications.

## Fait

- `home/templates/home/administration.html` : la section « Import PMB » liste
  désormais, dans un bloc `<pre>` focusable et défilable horizontalement :
  1. `migrate` ;
  2. `import_pmb_users --apply` ;
  3. `import_pmb_catalogue --apply` ;
  4. `import_pmb_users --apply` (rattachement des localisations créées par le
     catalogue) ;
  5. `import_pmb_adherents --apply` ;
  6. `import_pmb_prets --apply` ;
  7. `import_pmb_periodiques --apply`.
  Toutes les commandes utilisent
  `--source=sql/nom_de_la_base.sql`. La section est reliée à
  son titre par `aria-labelledby`.
- `home/tests_navigation.py` : nouveau test
  `test_page_administration_liste_les_commandes_import_pmb` vérifiant la liste
  exacte et l'ordre des commandes du bloc `<pre><code>`.
- `VERSION`, `package.json`, `package-lock.json` : `0.26.1`.

## Vérification

- **Fonctionnalités et composants réutilisés** : section existante
  « Import PMB » et styles Tailwind déjà présents ; aucun nouvel asset ni
  JavaScript.
- **Risques de requêtes N+1** : non applicable (contenu statique, aucune
  requête supplémentaire dans la vue).
- **Nombre de requêtes SQL avant/après** : non applicable (aucune modification
  de requête).
- **Pagination et gestion des volumes** : non applicable (bloc statique de
  7 commandes).
- **Pertinence des index** : non applicable.
- **Pertinence du cache** : non applicable.
- **Rafraîchissement partiel avec HTMX** : non applicable.
- **Accessibilité et navigation clavier** : titre de section relié par
  `aria-labelledby`, bloc de code défilable rendu focusable (`tabindex="0"`) ;
  aucune nouvelle interaction.
- **Permissions et confidentialité** : aucune modification ; la page reste
  réservée aux superusers (`superuser_requis`). Le dump local n'est pas exposé
  autrement que par son chemin relatif déjà documenté.
- **Tests ajoutés ou modifiés** : test de contenu/ordre ajouté dans
  `home/tests_navigation.py`.
- **Commandes exécutées et résultats obtenus** :
  - `./env/bin/python manage.py check` : « System check identified no issues
    (0 silenced). »
  - `./env/bin/python manage.py test home.tests_navigation` : 26 tests
    réussis.
  - `./env/bin/python manage.py test` : 817 tests réussis.
  - `ruff check .` : « All checks passed! ».
  - `npm run build:css` : build réussi, aucun changement de
    `static/css/app.css`.
  - `git diff --check` : aucune erreur d'espacement.
- **Limites et vérifications restant à effectuer** : contrôle visuel manuel
  dans un navigateur non réalisé ; aucune commande d'import exécutée dans le
  cadre de cette demande.
