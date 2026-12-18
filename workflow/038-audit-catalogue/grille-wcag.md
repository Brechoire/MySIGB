# Grille WCAG 2.2 · niveaux A et AA · catalogue

Une ligne par critère en vigueur. Le critère 4.1.1 est retiré de WCAG 2.2. La validité du HTML reste examinée au critère RGAA 8.2. **V** signifie vérifié sur l’échantillon, **NC** écart reproduit, **P** preuve partielle avec vérification restante, **NA** non applicable aux écrans retenus. [Recommandation WCAG 2.2](https://www.w3.org/TR/WCAG22/)

**Écrans** · **N** recherche et trois modes de notices, **F** fiches et périodiques, **E** exemplaires et filtres, **Tous** inclut les états vides et paginés et les éléments communs dans cette sélection. [Détail des essais et limites](accessibilite-responsive.md)

| Nº | Niveau | Vérification | Écrans | État | Preuve ou motif |
| --- | --- | --- | --- | --- | --- |
| 1.1.1 | A | Contenu non textuel | Tous | V | Les SVG décoratifs sont masqués. Le logo facultatif a une alternative vide et l’identité est affichée dans le même lien. |
| 1.2.1 | A | Alternative audio ou vidéo seule | Tous | NA | Aucun média de ce type. |
| 1.2.2 | A | Sous-titres préenregistrés | Tous | NA | Aucune vidéo intégrée. |
| 1.2.3 | A | Alternative aux médias synchronisés | Tous | NA | Aucun média synchronisé. |
| 1.2.4 | AA | Sous-titres pour le direct | Tous | NA | Aucun flux en direct. |
| 1.2.5 | AA | Audiodescription préenregistrée | Tous | NA | Aucun média à décrire. |
| 1.3.1 | A | Information et relations | Tous | V | Structure des titres, étiquettes, groupes, tableaux et en-têtes dans le DOM et l’arbre d’accessibilité d’Edge. Voir aussi A4 pour la nature des liens de résultats. |
| 1.3.2 | A | Séquence de lecture | Tous | V | Recherche ou filtres, résultat puis pagination dans l’ordre du source. |
| 1.3.3 | A | Indices indépendants des caractéristiques sensorielles | Tous | V | Actions et types sont libellés, les pictogrammes complètent les textes. |
| 1.3.4 | AA | Orientation | Tous | V | Aucune orientation verrouillée. Présentations examinées aux largeurs portrait et paysage. |
| 1.3.5 | AA | Finalité des données personnelles | N, E | NA | Les formulaires collectent les paramètres de recherche et de filtre. |
| 1.4.1 | A | Couleur et information | Tous | V | Texte sur les statuts, contour et état ARIA sur le mode actif. |
| 1.4.2 | A | Contrôle du son | Tous | NA | Pas d’audio automatique. |
| 1.4.3 | AA | Contraste du texte | Tous | P | Contrôles axe sans violation sur l’échantillon. Exceptions de mesure et relevés manuels décrits en A5. |
| 1.4.4 | AA | Agrandissement du texte | Tous | P | Simulation avec tailles de caractères doublées. Le débordement du titre est traité en 1.4.10 (NC) ; le zoom natif et la perte de contenu restent à vérifier sur le parcours interactif. |
| 1.4.5 | AA | Usage d’images de texte | Tous | NA | Les libellés visibles sont en texte HTML. |
| 1.4.10 | AA | Redistribution | N, F | NC | Page plus large que 320 px avec terme ou titre long en dehors des tableaux. Voir A1 et A2. |
| 1.4.11 | AA | Contraste des éléments non textuels | Tous | P | États de contrôle et frontières de champs partiellement vérifiés. Mesurer l’ensemble des états ciblés, y compris les bordures du mode actif. |
| 1.4.12 | AA | Espacement du texte | Tous | P | Styles d’espacement appliqués. La vérification de perte de contenu reste à isoler des débordements déjà présents en A1 et A2. |
| 1.4.13 | AA | Contenu affiché au survol ou focus | Tous | NA | Aucun contenu additionnel personnalisé sur ces événements. |
| 2.1.1 | A | Commandes au clavier | Tous | V | Entrée déclenche la recherche et le changement de mode. Un tableau défile avec les flèches. Les filtres natifs et les liens sont tabulables. |
| 2.1.2 | A | Sortie au clavier | Tous | V | La séquence traverse les contrôles et les régions focusables. Aucun modal ni blocage. |
| 2.1.4 | A | Raccourcis à un caractère | Tous | NA | Aucun raccourci défini dans le module. |
| 2.2.1 | A | Ajustement des délais | Tous | NA | Aucun délai imposé par une page du catalogue. |
| 2.2.2 | A | Pause, arrêt ou masquage | Tous | NA | Aucun mouvement autonome. |
| 2.3.1 | A | Limites d’effets de flash | Tous | NA | Aucun flash. |
| 2.4.1 | A | Évitement des blocs répétés | Tous | V | La première touche Tab atteint le lien d’évitement. Entrée amène le focus à `main#contenu` dans Edge. |
| 2.4.2 | A | Identification de la page par son titre | Tous | V | Titre de document distinct pour les trois types de page. |
| 2.4.3 | A | Ordre du focus | Tous | P | Ordre avant vérifié dans Edge. Après changement de mode, le premier Tab va vers « Consulter les exemplaires ». Vérifier l’orientation en restitution vocale. |
| 2.4.4 | A | Objet du lien dans son contexte | Tous | P | Les libellés visibles et les en-têtes fournissent un contexte. Les cas de titres exactement identiques restent à tester avec leurs métadonnées. |
| 2.4.5 | AA | Plusieurs moyens d’accès | Tous | P | Navigation de module et recherche des notices disponibles. Contrôle du périmètre global et des pages de processus à compléter. |
| 2.4.6 | AA | Pertinence des titres et libellés | Tous | V | Titres de page, résultats, labels de recherche et de filtres renseignés. |
| 2.4.7 | AA | Visibilité du focus | Tous | NC | Le focus déplacé vers `#resultats` après un changement de mode n’a pas de contour visible ; `main#contenu`, cible du lien d’évitement, masque aussi le sien. Même défaut que RGAA 10.7. Voir A3. |
| 2.4.11 | AA | Focus non entièrement masqué | Tous | P | Aucun contrôle entièrement recouvert détecté avec Tab et Maj+Tab dans les parcours mesurés à 320 px. Reste à vérifier davantage de hauteurs et les combinaisons de zoom. |
| 2.5.1 | A | Alternative aux gestes complexes | Tous | NA | Les commandes utilisent un clic ou une pression simple. |
| 2.5.2 | A | Annulation du pointage | N, E | V | Contrôles natifs. Aucun gestionnaire applicatif n’active une action à l’appui du pointeur. |
| 2.5.3 | A | Libellé visible dans le nom accessible | N, E | V | Les contrôles reprennent leurs textes visibles ou leurs `label` dans l’arbre Edge. |
| 2.5.4 | A | Alternative à un mouvement | Tous | NA | Aucun contrôle par mouvement. |
| 2.5.7 | AA | Alternative au glisser-déposer | Tous | NA | Aucun glisser-déposer applicatif. |
| 2.5.8 | AA | Taille minimale des cibles | Tous | P | Seuil AA : 24 × 24 px CSS, avec l’exception d’espacement. Les boutons et filtres principaux dépassent ce seuil (44 px visés par le projet, niveau 2.5.5 AAA) ; les liens de tableau mesurés à environ 22 px de haut restent à vérifier avec l’exception d’espacement. |
| 3.1.1 | A | Langue principale | Tous | V | `lang="fr"` dans le HTML de base. |
| 3.1.2 | AA | Langue des passages | N, F, E | P | Pas de déclaration pour titre et résumé importés. Tester avec un passage de langue connue et vérifier les exceptions liées aux noms et titres propres. |
| 3.2.1 | A | Absence de changement de contexte à la prise de focus | Tous | V | Les parcours clavier exigent une activation pour changer de page. |
| 3.2.2 | A | Comportement prévisible à la saisie | N, E | V | Recherche et filtres appliqués à la validation. Le changement de sélecteur seul conserve la page. |
| 3.2.3 | AA | Navigation cohérente | Tous | V | Même ordre des composants de navigation pour une largeur donnée. |
| 3.2.4 | AA | Identification cohérente | Tous | V | Les mêmes commandes de pagination et de navigation gardent leurs noms. |
| 3.2.6 | A | Aide cohérente | Tous | V | Le lien d’accessibilité est placé de façon stable dans le pied de page. L’aide propre à la recherche reste près de son champ. |
| 3.3.1 | A | Identification des erreurs | N, E | NA | Recherche libre et choix natifs, pas d’erreur de saisie détectée dans le parcours ordinaire. |
| 3.3.2 | A | Étiquettes ou instructions | N, E | V | Étiquettes visibles et texte d’aide pour la recherche. Les exemples de recherche sont en clair. |
| 3.3.3 | AA | Suggestions de correction | N, E | NA | Aucun rejet de formulaire dans le parcours ordinaire. Les états vides peuvent être réinitialisés. |
| 3.3.4 | AA | Prévention des effets importants sur les données | N | V | Applicabilité limitée à la préférence d’affichage, qui est réversible depuis le même contrôle. |
| 3.3.7 | A | Éviter la saisie redondante | N, E | V | Portée limitée au parcours de recherche : les liens et formulaires gardent la requête utile, le changement de mode garde la page et la réinitialisation des filtres garde le texte de recherche. |
| 3.3.8 | AA | Authentification accessible | Tous | NA | Les pages ont été évaluées en session. Le formulaire de connexion et le changement forcé relèvent des comptes et restent hors périmètre. |
| 4.1.2 | A | Nom, rôle et valeur accessibles | N, F, E | P | Arbre Edge inspecté pour les champs, les régions de tableau et `pressed`. La restitution des trois états après changement reste à vérifier avec un lecteur d’écran. |
| 4.1.3 | AA | Restitution des messages de statut | N, E | NA | Les messages et compteurs sont chargés par navigation complète vers un nouveau document. |
