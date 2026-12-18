# Grille RGAA 4.1.2 · catalogue

106 critères du référentiel. **V** signifie vérifié sur l’échantillon, **NC** écart reproduit, **P** preuve partielle avec vérification restante, **NA** non applicable aux états examinés. Les statuts ne s’étendent pas aux autres modules. [Référentiel et tests officiels](https://accessibilite.numerique.gouv.fr/methode/criteres-et-tests/)

**Écrans** · **N** recherche de notices et résultats, y compris les trois modes, pages suivantes et états vides. **F** fiches fournies, périodiques et fiches sans relations. **E** exemplaires, filtres, tris, résultats et états vides. **Tous** inclut les éléments communs dans ces états. Les preuves et limites du test navigateur sont décrites dans [les essais d’accessibilité](accessibilite-responsive.md).

| Nº | Vérification | Écrans | État | Preuve ou motif |
| --- | --- | --- | --- | --- |
| 1.1 | Alternative d’une image informative | Tous | NA | NA RGAA : aucune image informative autonome. L’identité est répétée en texte et les autres icônes de l’échantillon accompagnent un texte. Le décoratif est couvert par 1.2 et WCAG 1.1.1. |
| 1.2 | Images décoratives ignorées | Tous | V | SVG masqués via `aria-hidden`. Le logo facultatif partage un lien nommé en texte et son gabarit porte `alt=""`. |
| 1.3 | Pertinence de l’alternative d’image | Tous | NA | Aucune image autonome informative dans les états examinés. |
| 1.4 | Identification d’un CAPTCHA ou test visuel | Tous | NA | Aucun CAPTCHA ni test d’image sur les routes auditées. |
| 1.5 | Alternative au CAPTCHA | Tous | NA | Aucun CAPTCHA. |
| 1.6 | Description détaillée d’une image | Tous | NA | Aucun visuel complexe informatif. |
| 1.7 | Pertinence d’une description d’image | Tous | NA | Aucune description détaillée requise. |
| 1.8 | Texte en image | Tous | NA | Titres, états et libellés sont en HTML. |
| 1.9 | Association légende-image | Tous | NA | Pas d’image légendée. |
| 2.1 | Présence d’un titre de cadre | Tous | NA | Aucun cadre ou iframe dans les gabarits rendus. |
| 2.2 | Pertinence du titre de cadre | Tous | NA | Aucun cadre. |
| 3.1 | Information avec un indice autre que la couleur | Tous | V | Types et statuts en clair, mode actif matérialisé par un contour, onglet courant souligné par une bordure et marqué `aria-current`. |
| 3.2 | Contraste du texte | Tous | P | Axe n’a signalé aucune violation sur les neuf états, mais demande une vérification complémentaire sur la bordure du menu et les listes de filtres. Voir A5 pour les couleurs mesurées. |
| 3.3 | Contraste des éléments graphiques et contrôles | Tous | P | Contrôles de formulaire et états sélectionnés examinés. Reste à mesurer systématiquement leurs bords, icônes et états de focus dans les deux palettes. |
| 4.1 | Alternative à un média enregistré | Tous | NA | Aucun audio ou vidéo intégré. |
| 4.2 | Pertinence des alternatives au média enregistré | Tous | NA | Aucun média temporel. |
| 4.3 | Sous-titres préenregistrés | Tous | NA | Aucun média synchronisé. |
| 4.4 | Qualité des sous-titres | Tous | NA | Aucun sous-titre à évaluer. |
| 4.5 | Audiodescription synchronisée | Tous | NA | Aucun média à décrire. |
| 4.6 | Qualité de l’audiodescription | Tous | NA | Aucune audiodescription. |
| 4.7 | Identification d’un média temporel | Tous | NA | Aucun lecteur multimédia. |
| 4.8 | Alternative à un média non temporel | Tous | NA | Aucun média interactif intégré. |
| 4.9 | Qualité de cette alternative | Tous | NA | Aucun média interactif intégré. |
| 4.10 | Contrôle d’un son automatique | Tous | NA | Aucun son déclenché. |
| 4.11 | Commandes de média temporel | Tous | NA | Aucun lecteur multimédia. |
| 4.12 | Commandes de média non temporel | Tous | NA | Aucun média non temporel intégré. |
| 4.13 | Compatibilité avec les aides techniques | Tous | NA | Aucun média intégré à restituer. |
| 5.1 | Résumé de tableau complexe | N, F, E | NA | Les tableaux inspectés utilisent une seule rangée d’en-têtes. |
| 5.2 | Pertinence d’un résumé de tableau | N, F, E | NA | Aucun tableau complexe à résumer. |
| 5.3 | Linéarisation d’un tableau de mise en forme | Tous | NA | Toutes les balises `table` affichent des données. |
| 5.4 | Association titre-tableau | N, F, E | V | Les intitulés des tableaux sont des `caption`. |
| 5.5 | Pertinence des titres de tableau | N, F, E | V | Titres spécifiques aux résultats, aux auteurs, aux exemplaires et aux bulletins. |
| 5.6 | Déclaration des en-têtes | N, F, E | V | En-têtes de colonne en `th scope="col"` dans tous les tableaux de l’échantillon. |
| 5.7 | Association cellules et en-têtes | N, F, E | V | Colonnes régulières et association native par `scope`, vérifiées dans le DOM et l’arbre Edge. La restitution vocale relève des limites générales de l’annexe. |
| 5.8 | Sémantique du tableau de mise en forme | Tous | NA | Aucun tableau de mise en forme. |
| 6.1 | Objet identifiable des liens | Tous | P | Titres et liens de pagination explicites dans leur contexte. Les cas de notices distinctes aux titres identiques demandent une vérification de leur contexte accessible. |
| 6.2 | Présence d’un nom de lien | Tous | V | Libellés affichés et chaînes de repli pour titre absent. Contrôle du DOM et d’axe sur l’échantillon. |
| 7.1 | Compatibilité des scripts avec les aides | Tous | NA | Les pages auditées utilisent des composants HTML natifs et des réponses serveur, sans script applicatif chargé. La restitution native est suivie dans le rapport. |
| 7.2 | Alternative d’un script | Tous | NA | Aucun script applicatif chargé. |
| 7.3 | Commandes de script au clavier et au pointeur | Tous | NA | Aucun script applicatif chargé. |
| 7.4 | Changement de contexte initié par script | Tous | NA | Recherche et changement de mode via formulaire HTML explicite. |
| 7.5 | Restitution des messages de statut | Tous | NA | Les résultats, compteurs et messages vides arrivent dans un nouveau document complet. Aucun retour dynamique dans la page échantillonnée. |
| 8.1 | Doctype déclaré | Tous | V | `<!DOCTYPE html>` avant `html` dans `base.html`. |
| 8.2 | Validité de la source HTML | Tous | V | Nu Html Checker 26.12.12 a vérifié huit états HTML synthétiques rendus depuis les gabarits et n’a signalé aucune erreur. |
| 8.3 | Déclaration de la langue principale | Tous | V | `html[lang=fr]` pour les trois routes. |
| 8.4 | Pertinence de la langue principale | Tous | V | Le gabarit déclare le français et les libellés rendus sont en français. |
| 8.5 | Titre de page présent | Tous | V | Blocs `title` renseignés pour recherche, fiche et exemplaires. |
| 8.6 | Titre de page pertinent | Tous | V | Les titres identifient le type de page et, pour la fiche, le titre de la notice. |
| 8.7 | Signalement des changements de langue | N, F, E | P | Les gabarits affichent titre et résumé sans `lang` propre. Valider sur des notices multilingues dont la langue du contenu est connue. |
| 8.8 | Pertinence des codes de langue secondaires | N, F, E | P | Aucun marquage secondaire dans la fixture. La vérification dépend d’un échantillon multilingue. |
| 8.9 | Balises employées selon leur rôle | Tous | V | Tableaux de données, listes, titres, libellés et listes de description ont un usage sémantique observable. |
| 8.10 | Changement de sens de lecture | Tous | NA | Pas de texte bidirectionnel dans l’échantillon. |
| 9.1 | Hiérarchie des titres | Tous | V | Un `h1` par page, sections en `h2`, cartes et états vides sous leur section. |
| 9.2 | Régions et structure documentaire | Tous | V | En-tête, navigation, `main` et pied de page dans `base.html`. Zones de recherche nommées. |
| 9.3 | Structure des listes | Tous | V | `ul/li` pour listes, pagination et cartes, `dl/dt/dd` pour métadonnées. |
| 9.4 | Balisage d’une citation | Tous | NA | Aucun bloc de citation. Les guillemets encadrent la valeur du filtre. |
| 10.1 | Présentation gérée par feuilles de style | Tous | V | La feuille locale `app.css` contrôle la présentation. |
| 10.2 | Informations présentes sans styles | Tous | V | Les libellés, textes d’état, métadonnées et contrôles se trouvent dans le HTML rendu. |
| 10.3 | Ordre compréhensible sans styles | Tous | V | L’ordre de lecture suit le source. Le filtrage précède les tableaux et la pagination vient ensuite. |
| 10.4 | Texte agrandi à 200 % | Tous | P | Tailles de texte doublées dans Edge. Le titre très long de la fiche déborde. Le zoom texte natif et la conservation de chaque contrôle restent à vérifier. |
| 10.5 | Couples de couleurs fond et texte | Tous | P | Fonds et textes usuels mesurés. Vérification croisée à compléter en couleurs forcées et dans chaque état. |
| 10.6 | Liens discernables au sein du texte | Tous | V | Liens de contenu soulignés globalement. Les liens sans soulignement sont placés en navigation, bouton apparent ou item de résultat. |
| 10.7 | Focus visible | Tous | NC | Le conteneur `#resultats` reçoit le focus et masque son contour au changement de mode ; `main#contenu`, cible du lien d’évitement, masque aussi le sien via `main:focus`. Voir A3. |
| 10.8 | Restitution appropriée du contenu caché | Tous | P | Icônes décoratives et alternatives de navigation exclues par `aria-hidden` ou `display:none`. Le premier lien d’évitement est visuellement masqué jusqu’au focus. Vérifier la restitution des éléments par lecteur d’écran. |
| 10.9 | Informations sans dépendance exclusive à la forme | Tous | V | Actions et types sont libellés. Aucun message ne renvoie uniquement à un emplacement ou à une forme. |
| 10.10 | Pertinence des indications indépendantes de la forme | Tous | V | Libellés d’état et de commande adjacents aux pictogrammes. |
| 10.11 | Redistribution sur écran étroit | N, F | NC | À 320 px, la requête longue porte la page à 688 px et le titre long de la fiche à 2 812 px. Voir A1 et A2. |
| 10.12 | Espacements de texte personnalisés | Tous | P | Valeurs normalisées appliquées à 320 px. Des débordements sont présents. Vérifier après correction la perte éventuelle de texte ou de fonctionnalité. |
| 10.13 | Fermeture de contenu au survol ou focus | Tous | NA | Pas d’infobulle personnalisée ni de menu déclenché par le survol dans les pages auditées. |
| 10.14 | Accès au contenu CSS au clavier et au pointeur | Tous | NA | Aucun contenu additionnel significatif dépendant d’un survol CSS. |
| 11.1 | Présence d’étiquettes | N, E | V | Champs de recherche et listes de filtres associés à des `label for`. |
| 11.2 | Pertinence des étiquettes | N, E | V | Champs décrits par leur usage, détails complémentaires sur la recherche. |
| 11.3 | Cohérence des étiquettes récurrentes | N, E | V | Les libellés de recherche sont stables au fil des états et précisent les champs consultés. |
| 11.4 | Proximité champ-étiquette | N, E | V | L’étiquette précède immédiatement le contrôle ou son groupe de mise en page. |
| 11.5 | Regroupement des champs apparentés | N, E | V | `fieldset` pour les quatre filtres, groupe nommé pour les boutons de mode. |
| 11.6 | Légende des groupes | N, E | V | `legend` sur les filtres et `aria-labelledby` pour le groupe des modes. |
| 11.7 | Pertinence des légendes | N, E | V | « Filtrer et trier » et « Affichage » identifient les ensembles. |
| 11.8 | Regroupement des choix dans une liste | E | NA | Chaque liste est homogène, plus un choix « Tous » qui efface le filtre. |
| 11.9 | Intitulé des boutons | N, E | V | Texte dans les boutons de recherche, de filtre et de mode. |
| 11.10 | Signalement des erreurs de saisie | N, E | NA | La recherche est libre et les filtres sont des listes natives. Zéro résultat est un état valide. |
| 11.11 | Suggestions de correction | N, E | NA | Aucun champ soumis à une règle de validation apparente. L’état vide de recherche fournit des pistes ou une réinitialisation. |
| 11.12 | Possibilité de modifier une action sur les données | N | V | La préférence d’affichage peut être modifiée à nouveau depuis les mêmes boutons. |
| 11.13 | Identification de la finalité personnelle d’un champ | N, E | NA | Aucun champ de données personnelles dans les formulaires du catalogue. |
| 12.1 | Deux moyens de navigation | Tous | P | Navigation partagée, navigation de module et recherche sont présentes. Le contrôle à l’échelle de l’ensemble du site reste hors échantillon. |
| 12.2 | Position des navigations | Tous | V | Ordre partagé des menus et du pied de page à chaque largeur testée. |
| 12.3 | Plan du site pertinent | Tous | P | Aucun plan du site dans le code ni dans l’échantillon. La conformité à l’échelle du site reste à vérifier. |
| 12.4 | Accès uniforme au plan du site | Tous | P | Dépend de 12.3 : aucun plan du site dans l’échantillon, accès uniforme à vérifier si un plan est ajouté. |
| 12.5 | Accès uniforme à la recherche | Tous | V | Lien « Catalogue » stable dans le menu principal. Il mène à la recherche de notices. |
| 12.6 | Accès et évitement des zones | Tous | V | Régions natives et nommées, lien d’évitement avant l’en-tête. |
| 12.7 | Accès rapide au contenu | Tous | V | « Aller au contenu » cible `main#contenu`. |
| 12.8 | Ordre de tabulation | Tous | P | Tabulation avant contrôlée dans sept états Edge. Tester la restitution après changement de mode avec un lecteur d’écran. |
| 12.9 | Absence de piège clavier | Tous | V | Pas de modal ni de verrouillage de focus dans les états. Contrôles natifs dans le flux. |
| 12.10 | Raccourcis à un caractère | Tous | NA | Aucun raccourci de ce type défini par les pages. |
| 12.11 | Accès clavier aux contenus additionnels | Tous | V | Navigation mobile en `details/summary`, éléments dépliés dans le flux de tabulation. |
| 13.1 | Contrôle des limites de temps | Tous | NA | Aucun délai imposé par les pages du module. La politique de session sort du parcours étudié. |
| 13.2 | Contrôle des nouvelles fenêtres | Tous | V | Aucune ouverture automatique. Le lien dépôt, s’il est configuré, nécessite une activation. |
| 13.3 | Version accessible de documents joints | Tous | NA | Aucun document bureautique proposé dans les états examinés. |
| 13.4 | Équivalence des documents joints | Tous | NA | Aucun téléchargement bureautique. |
| 13.5 | Alternative au contenu cryptique | F | P | Les codes PMB et tirets sont placés sous leurs libellés. Reste à vérifier l’intelligibilité des codes de fonction et des valeurs bibliographiques brutes du point de vue utilisateur. |
| 13.6 | Pertinence de l’alternative au contenu cryptique | F | P | Même vérification que 13.5, avec un agent et une restitution lecteur d’écran. |
| 13.7 | Limites d’effets de flash | Tous | NA | Aucun flash ou contraste animé de forte amplitude. |
| 13.8 | Contrôle des contenus en mouvement | Tous | NA | Aucune animation autonome ni contenu clignotant. |
| 13.9 | Usage en portrait et paysage | Tous | V | Aucune orientation verrouillée. Les gabarits répondent aux changements de largeur. La redistribution est évaluée en 10.11. |
| 13.10 | Alternative aux gestes complexes | Tous | NA | Aucun geste complexe imposé par le catalogue. |
| 13.11 | Annulation des actions de pointage | N, E | V | Boutons et liens natifs s’activent selon les événements standards, sans déclencheur `pointerdown` ni `touchstart` applicatif. |
| 13.12 | Alternative aux mouvements de l’appareil | Tous | NA | Aucune entrée dépendante d’un capteur de mouvement. |
