# Paniers de MySIGB — Cahier des charges

Permettre aux agents du réseau de regrouper des éléments dans MySIGB, de les pointer et de les traiter par lots selon les usages décrits dans la [conversation sur les paniers PMB](https://chatgpt.com/s/t_6b2ce5bf00788191beb72aa9ef1dda7c).

## Périmètre visé

- **Déploiement progressif.** Commencer par les paniers d’exemplaires, puis ajouter les paniers de notices, de bulletins et enfin d’adhérents.

Le [plan technique en 15 lots](plan-technique.md) détaille les écrans, les modèles, les dépendances et les contrôles proposés pour chaque livraison.

| Phase | Lots proposés | Résultat |
| --- | --- | --- |
| Exemplaires | 1 à 11 | Premier inventaire au lot 3, reprise et éditions, traitements du fonds, puis navettes. |
| Notices | 12 et 13 | Sélections bibliographiques et documents numériques. |
| Bulletins | 14 | Sélection et pointage des numéros de périodiques. |
| Adhérents | 15 | Paniers de lecteurs avec contrôle des données personnelles. |

## Paniers d’exemplaires

Le premier jalon proposé permet à deux agents de constituer un panier, de le partager et de repérer les manquants par scan avant d’activer les écritures sur le catalogue.

- Créer, nommer et commenter les paniers.

- **Partage personnalisable par panier.** Chaque panier est privé à sa création. Le créateur peut le partager avec des agents, des groupes ou des médiathèques et choisir le niveau d’accès de chaque destinataire.

### Niveaux de partage

Chaque niveau reprend les droits du précédent. Les permissions métier restent nécessaires pour agir sur les fiches du catalogue.

| Niveau | Actions supplémentaires autorisées |
| --- | --- |
| Lecteur | Consulter le panier. Imprimer et exporter dans les limites des permissions métier. |
| Contributeur | Pointer, dépointer, ajouter et retirer des éléments. |
| Gestionnaire | Réinitialiser les pointages, vider le panier, transférer des éléments entre paniers, modifier le nom et le commentaire. |
| Propriétaire | Gérer les partages et supprimer le panier. |

### Opérations sur les exemplaires

- **Modifications en masse des exemplaires.** Un agent ayant le droit de modification peut intervenir sur les exemplaires de sa localisation. Une permission intersites supplémentaire étend ce droit à tout le réseau. Le partage d’un panier ne donne pas cette permission. Un agent sans localisation doit disposer à la fois du droit de modification et de la permission intersites pour modifier des exemplaires en masse.

- **Sélection couvrant plusieurs sites.** Avant validation, afficher le nombre d’exemplaires modifiables et le détail des exclusions. Après confirmation explicite, modifier uniquement les exemplaires autorisés. Les autres restent inchangés dans le panier.

Exemple pour un agent d’Anor sans droit intersites sur une sélection de 150 exemplaires

| Localisation | Exemplaires | Résultat après confirmation |
| --- | ---: | --- |
| Anor | 100 | Statut mis à jour |
| Fourmies | 50 | Statut inchangé |

- Ajouter des exemplaires depuis les résultats de recherche ou en scannant leurs codes-barres.

- Pointer manuellement ou par scan. Agir sur tout le panier, les éléments pointés ou ceux qui restent à vérifier.

- Réinitialiser le pointage, vider le panier ou transférer des éléments entre paniers sans supprimer les fiches.

- Préparer les inventaires, retours MDN, opérations de désherbage et transferts entre médiathèques.

- Prévisualiser les modifications en masse, conserver un historique et permettre l’annulation quand elle est possible.

- Imprimer des listes, des étiquettes de cote et des codes-barres. Produire des fichiers PDF, CSV et Excel.

- Réindexer les éléments concernés et permettre la suppression de fiches de la base après contrôle. Cette suppression est distincte du retrait d’un panier.

### Reprise des paniers PMB

**Conserver les paniers, leur contenu et leurs pointages.** Adapter les autorisations aux quatre niveaux de partage de MySIGB.

**Réimports limités aux nouveaux paniers.** Une fois importé, un panier devient autonome dans MySIGB. Conserver son nom, son contenu, ses pointages, son propriétaire et ses partages locaux. Un panier supprimé localement ne doit pas réapparaître au prochain import.

**Mécanisme proposé.** Conserver la table d’origine et l’identifiant PMB de chaque panier importé avec succès, même après suppression locale. Cela distingue les paniers du catalogue de ceux des adhérents qui portent le même numéro et permet de réessayer un import échoué.

**Vérification.** Importer un panier, le renommer et changer ses pointages. Relancer avec le même export puis avec un export contenant un nouveau panier. Vérifier que seul ce dernier est ajouté et que les changements locaux sont intacts.

Le dump local du 22 décembre 2026 contient 50 paniers d’exemplaires, 79 de notices, 1 de bulletins et 18 d’adhérents. Sur 13 814 lignes d’exemplaires, 1 747 portent le marqueur `1` et 12 067 ont un marqueur nul. Vérifier le sens de ces valeurs et le rattachement aux exemplaires avant import.

**Validation des propriétaires.** MySIGB propose automatiquement les correspondances. Un superadministrateur les valide ou les corrige et attribue les paniers restants. Une suggestion seule ne confère aucun droit.

Pour les 50 paniers d’exemplaires, 34 libellés de créateur correspondent à un seul compte PMB par prénom et nom, 13 sont vides et 3 restent sans correspondance unique par cette méthode. Ce rapprochement suggère des propriétaires à vérifier.

**Validation des partages.** Pour chaque compte autorisé dans PMB autre que le propriétaire, MySIGB propose le niveau Contributeur. Le superadministrateur peut ajuster ce niveau avant de valider les partages.

**Partages observés.** Les autorisations de 40 paniers d’exemplaires mentionnent plusieurs comptes PMB et celles des 10 autres un seul. Tous les identifiants existent dans la table des utilisateurs du dump. La liste ne précise pas les niveaux de partage MySIGB.

### Effets des réimports PMB

**Protection champ par champ.** Pour chaque exemplaire, conserver au réimport les valeurs modifiées localement. Continuer à actualiser les autres champs depuis PMB. Aujourd’hui, cette protection reste à créer pour les exemplaires.

**Levée manuelle.** Un agent autorisé peut lever la protection d’un champ sur une fiche ou des champs sélectionnés pour les exemplaires d’un panier, dans son périmètre de modification. Les valeurs en place restent inchangées jusqu’au prochain import PMB. Une égalité entre les valeurs PMB et MySIGB ne lève jamais la protection automatiquement.

Exemple pour un exemplaire dont un agent a modifié la section et la cote dans MySIGB

| Champ | Dernier export PMB | Avant réimport | Après réimport |
| --- | --- | --- | --- |
| Section | Jeunesse | Adulte | Adulte |
| Cote | J ROM | R ROM | R ROM |
| Prix | 18 € | 15 € | 18 € |
| Statut | En réparation | Disponible | En réparation |

### Désherbage et suppression

**Retrait réversible.** Les agents autorisés peuvent retirer un exemplaire du catalogue courant dans leur périmètre. La fiche reste restaurable et conserve ses liens avec les prêts archivés.

**Suppression définitive.** Seuls les superadministrateurs peuvent supprimer physiquement une fiche. L’opération est irréversible. Les prêts archivés subsistent mais perdent leur lien direct avec la fiche.

**Contrôles communs.** Demander confirmation et bloquer les deux opérations pour tout exemplaire en prêt ou en circulation périodique active. Conserver les identifiants PMB afin qu’un réimport ne réactive pas un exemplaire retiré et ne recrée pas une fiche supprimée.

### Transferts entre médiathèques

**Permissions distinctes par groupe.** « Expédier des documents » autorise la préparation et la validation depuis la médiathèque de l’agent. « Réceptionner des documents » autorise la réception des envois destinés à sa médiathèque, même si les exemplaires sont encore rattachés au site de départ. Ces permissions sont indépendantes du droit général de modification intersites.

**Expédition.** Le site de départ prépare le transfert depuis un panier, valide l’expédition et imprime le bordereau. Les exemplaires en transit conservent leur localisation de départ.

**Réception par scan.** Chaque exemplaire reçu prend la localisation de destination à sa réception. Signaler les écarts et conserver l’historique des opérations.

| Envoi d’Anor à Fourmies | Localisation | État |
| --- | --- | --- |
| 50 exemplaires expédiés | Anor | En transit |
| 48 exemplaires scannés à destination | Fourmies | Reçus |
| 2 exemplaires manquants | Anor | Toujours en transit |

### Modifications en masse

L’agent peut combiner plusieurs modifications dans un formulaire et comparer les valeurs avant et après pour chaque exemplaire avant de confirmer.

| Champs | Opérations |
| --- | --- |
| Section, support ou type de document, statut, code statistique | Remplacer la valeur de chaque champ choisi. |
| Cote | Remplacer, ajouter un préfixe ou un suffixe, rechercher et remplacer une partie de la cote. |
| Prix | Fixer un montant ou appliquer un pourcentage. |
| Date de dépôt, date de retour du dépôt | Modifier ou effacer. |
| Note, commentaire | Ajouter du texte, remplacer ou effacer. |
| Nombre de parties | Modifier. |

La localisation suit le parcours de transfert. Les codes-barres uniques, les identifiants PMB et les données de prêt restent protégés.

**Prix vides ou non interprétables.** Ignorer uniquement le calcul en pourcentage pour le prix concerné. Conserver la valeur originale, appliquer les autres modifications autorisées au même exemplaire et signaler les prix ignorés dans le rapport d’anomalies.

Sur 85 649 lignes du dump étudié, 40 354 prix indiquent un montant simple suivi de € et 11 239 un montant simple sans symbole. Les 24 542 champs vides et 9 514 autres formats sont à distinguer lors de la validation des montants.

### Annulation des modifications en masse

**Restaurer chaque champ séparément.** Prévisualiser les valeurs restaurables et les conflits. Après confirmation, rétablir les anciennes valeurs uniquement pour les champs restés inchangés depuis l’opération et toujours autorisés. Conserver les changements ultérieurs, même sur une fiche dont un autre champ peut être restauré.

Exemple sur 600 exemplaires dont la section et la cote ont changé ensemble. Si un collègue a ensuite corrigé 15 sections, l’annulation peut restaurer 585 sections et les 600 cotes restées intactes.

**Historique.** Pour distinguer les modifications successives, suivre les changements par champ. La date de modification globale de la fiche ne suffit pas.

## Paniers de notices

### Modifications bibliographiques en masse

**Opérations avancées.** Proposer le remplacement, la recherche et le remplacement de texte, les préfixes et suffixes ainsi que l’effacement des valeurs facultatives selon le type de champ. Prévisualiser les changements, les historiser et permettre l’annulation champ par champ en préservant les corrections ultérieures.

| Domaine | Champs autorisés |
| --- | --- |
| Titres | Titre principal et compléments |
| Publication | Éditeurs, année, date de parution, mention d’édition |
| Collections | Série, collection, sous-collection, numéro de volume |
| Description | Pagination, dimensions, illustrations, accompagnement |
| Classification | Type de document, langue d’indexation, niveaux bibliographique et hiérarchique |
| Contenu | Résumé, notes générales et notes de contenu |
| Gestion | Statut, prix, commentaire de gestion |
| Ressources numériques | Lien, format électronique, URL de couverture |

Protéger les identifiants PMB, le code ISBN et la signature. Les liens aux auteurs et aux catégories restent hors des traitements collectifs retenus.

### Documents numériques

**Reprise des références.** Importer les liens PMB avec leur rattachement aux notices pendant la deuxième phase. Les 7 889 entrées de la table `explnum` du dump étudié sont des liens HTTP ou HTTPS, sans fichier intégré. Le catalogue MySIGB ne les importe pas encore.

- Consulter les liens, les ouvrir et les exporter en CSV et Excel.

- Vérifier le format, la disponibilité et les redirections des liens. Produire un rapport des anomalies pour chaque contrôle, lancé depuis le panier, par commande Django ou selon une programmation récurrente.

- **Programmation dans MySIGB.** Le superadministrateur configure la fréquence, les horaires et le périmètre des vérifications. Une commande Django permet également de déclencher les contrôles depuis un programme externe.

- Modifier plusieurs URL en une opération, notamment pour remplacer un domaine. Conserver un historique et permettre l’annulation des modifications.

## Paniers de bulletins

Sélectionner et pointer les numéros de périodiques. Distinguer le bulletin, la notice du périodique et les exemplaires physiques. La gestion du panier laisse inchangé le suivi de circulation des périodiques.

## Paniers d’adhérents

**Modifications collectives.** Exiger une permission spécifique, présenter les changements avant validation, conserver leur historique et permettre une annulation champ par champ qui respecte les corrections ultérieures.

| Domaine | Actions autorisées |
| --- | --- |
| Catégorie, statut et code statistique | Changer la catégorie, activer ou suspendre via le statut, remplacer le code statistique. |
| Localisation | Changer la médiathèque de rattachement. |
| Adhésion | Modifier les dates d’adhésion et d’expiration ou prolonger l’adhésion. |
| Blocage | Définir ou supprimer la date de fin de blocage. |
| Langue et portage à domicile | Changer la langue ou activer et désactiver le portage. |
| Message | Ajouter, remplacer ou effacer un message. |

Exclure des modifications collectives l’identité, les coordonnées, le code-barres, les mots de passe et les préférences de communication.

### Exports et impressions des adhérents

**Trois permissions distinctes par groupe.** Le superadministrateur attribue les niveaux autorisés. L’agent doit également avoir accès au panier et aux adhérents. Sans permission d’export, aucun niveau n’est disponible. Le niveau choisi limite les colonnes accessibles en PDF, CSV, Excel et à l’impression.

| Niveau | Colonnes autorisées |
| --- | --- |
| Standard | Nom, prénom, code-barres, catégorie, statut, médiathèque et date d’expiration. |
| Étendu | Colonnes standard, date d’adhésion, code statistique, langue et portage à domicile. |
| Coordonnées | Colonnes étendues, adresse postale, courriel et téléphones. |

Exclure de tous les niveaux les mots de passe, données d’authentification, messages internes et historiques de prêts. Les coordonnées restent absentes des listes et suggestions.

**Traçabilité.** Enregistrer l’identifiant de l’agent, la date, le panier, les colonnes et le nombre de fiches. Ne pas recopier le contenu des fiches dans les journaux.
