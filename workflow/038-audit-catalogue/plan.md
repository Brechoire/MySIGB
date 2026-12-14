# 038 — Auditer le catalogue MySIGB

## Demande

Examiner les pratiques Python et Django, le coût des requêtes, l’accessibilité RGAA et WCAG et l’affichage responsive de l’app catalogue. Produire un rapport et une grille par référentiel.

## Objectif

Couvrir les trois routes du module, les trois modes des notices, les composants partagés affichés dans ces parcours, les modèles, les migrations et l’import PMB. Relier chaque constat à un parcours, à une preuve et à un test de validation.

## Todolist

- [x] Revoir le code, comparer deux instantanés SQLite et vérifier la reprise de l’import avec des données synthétiques.
- [x] Mesurer les requêtes des réponses Django et vérifier les plans SQLite des parcours de recherche, de tri et de pagination.
- [x] Exécuter les essais clavier, responsive et axe dans Edge. Comparer les grilles aux référentiels officiels.
- [ ] Terminer les parcours sous lecteur d’écran. Le contrôle du bureau a interrompu l’essai sur Firefox après le démarrage de NVDA.
- [x] Documenter les constats et les tests de validation dans les annexes.

## Fait

- La fiche d’un périodique ne remonte pas les exemplaires liés uniquement via un bulletin. Le cas le plus fourni de l’instantané présente 418 bulletins et 410 exemplaires concernés.
- Le passage de `0003` à `0005` crée les index et change les relations bibliographiques. Les nouvelles références de séries et d’éditeurs dépendent d’une reprise du dump source.
- Sur la copie migrée, le tri par titre des exemplaires prend 225 ms sur la première page et le tri par code-barres prend 469 ms en page 4 200. Le tri par cote s’améliore de 191 ms à moins de 1 ms dans la comparaison SQL des deux schémas.
- À 320 px, un terme de recherche non sécable porte la page à 688 px et un titre bibliographique long porte la fiche à 2 812 px. Les tableaux défilent dans leurs régions.
- Le focus du lien d’évitement vers `main#contenu` masque aussi son contour ; le défaut de visibilité ne se limite pas à `#resultats`.
- Les fichiers `rapport.md`, `mesures-sql.md`, `accessibilite-responsive.md`, `grille-rgaa.md` et `grille-wcag.md` se trouvent dans `workflow/038-audit-catalogue/`. Les trois captures utilisent des données fictives.

## Vérification

- [x] Ruff et contrôle système Django sans erreur. Aucune migration à générer. Suite complète de 330 tests réussie.
- [x] Les grilles contiennent les 106 critères RGAA 4.1.2 et les 55 critères WCAG 2.2 de niveaux A et AA, sans omission ni doublon.
- [x] Les grilles ont été relues après correction : seuil 2.5.8 ramené à 24 px, 10.7 et 2.4.7 alignés en NC, 12.3/12.4 en P, focus de `main#contenu` documenté.
- [x] Cinq largeurs testées, neuf états analysés avec axe et huit états HTML vérifiés avec Nu.
- [x] Mesures et import exécutés sur des bases d’audit. Empreinte SHA-256 de la base locale d’origine vérifiée.
- [x] La synthèse répond correctement dans le lecteur local à `/suivi/038-audit-catalogue/`.
