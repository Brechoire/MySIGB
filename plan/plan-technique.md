# Paniers de MySIGB — Plan technique en 15 lots

Ce découpage est une proposition de réalisation. Les règles métier validées figurent dans le [cadrage des paniers](cahier-des-charges.md). Chaque lot indique le résultat attendu, ses prérequis et un contrôle de réception.

## Ordre de livraison

| Jalon | Lots | Résultat pour les agents |
| --- | --- | --- |
| Premier usage | 1 à 3 | Constituer un panier privé ou partagé, scanner les exemplaires et retrouver les manquants. |
| Reprise et éditions | 4 et 5 | Reprendre les paniers PMB et imprimer ou exporter des sélections. |
| Interventions sur le fonds | 6 à 9 | Modifier, annuler, désherber, restaurer et réindexer en respectant les droits. |
| Navettes | 10 et 11 | Suivre les exemplaires du départ à la réception. |
| Notices | 12 et 13 | Gérer les sélections bibliographiques et leurs liens numériques. |
| Bulletins et adhérents | 14 puis 15 | Étendre les paniers aux périodiques puis aux lecteurs. |

Les lots 4, 5 et 6 peuvent avancer indépendamment après le lot 3. Livrer ensemble l’écriture et son annulation, puis l’expédition et la réception. Aucun envoi réel avant que le site destinataire puisse le réceptionner.

## Accès aux fiches de travail

| Lot | Prérequis |
| --- | --- |
| [Lot 1 — Panier privé utilisable](lot-01-panier-prive.md) | Aucun |
| [Lot 2 — Partages et autorisations](lot-02-partages.md) | 1 |
| [Lot 3 — Recherche, scan et inventaire](lot-03-inventaire.md) | 2 |
| [Lot 4 — Reprise PMB et attribution](lot-04-import-pmb.md) | 3 |
| [Lot 5 — Listes, fichiers et étiquettes](lot-05-editions.md) | 3 |
| [Lot 6 — Historique et protection des réimports](lot-06-historique.md) | 3 |
| [Lot 7 — Prévisualisation, validation et annulation](lot-07-modifications-en-masse.md) | 6 |
| [Lot 8 — Désherbage et suppression](lot-08-desherbage.md) | 6 et 7 |
| [Lot 9 — Réindexation ciblée](lot-09-reindexation.md) | 7 |
| [Lot 10 — Préparation et expédition](lot-10-expedition.md) | 6 à 8 |
| [Lot 11 — Réception et écarts](lot-11-reception.md) | 10 |
| [Lot 12 — Sélections bibliographiques](lot-12-notices.md) | Phase 1 |
| [Lot 13 — Documents numériques](lot-13-documents-numeriques.md) | 12 |
| [Lot 14 — Sélection des numéros de périodiques](lot-14-bulletins.md) | 1 à 5 et navigation des notices |
| [Lot 15 — Sélections de lecteurs et confidentialité](lot-15-adherents.md) | 1 à 5, 6 et 7 |

## Phase 1 — Exemplaires

### Lot 1 — Panier privé utilisable

Créer l’application Django `paniers`, les migrations et les vues nommées de liste, création, détail et modification. Activer « Voir le panier » dans `app/navigation.py`. Depuis le catalogue, ajouter un exemplaire et retrouver sa fiche depuis le panier. Ne proposer que les types déjà livrés.

**Modèles proposés.** `Panier` porte le type, le propriétaire, le nom, le commentaire et les dates. Une table de lignes par type relie le panier à une vraie clé étrangère, avec unicité du couple, pointage, agent et horodatage. Vérifier la concordance du type à chaque écriture. Conserver les identifiants PMB séparément des clés locales.

**Réception.** Un agent retrouve son panier après reconnexion. Deux ajouts du même exemplaire produisent une ligne. Un autre agent ne peut ni ouvrir le panier privé par son URL ni en deviner le contenu via les compteurs. Supprimer le panier laisse la fiche intacte.

### Lot 2 — Partages et autorisations

Après 1, ajouter des partages par compte, groupe ou site, avec un seul destinataire par attribution. Le propriétaire gère les partages. Proposer le rôle applicable le plus élevé si plusieurs attributions coexistent. Recalculer les droits lors de chaque requête, y compris les exports.

**Contrôle côté serveur.** Déclarer les vues dans `paniers/acces_pages.py`. Combiner accès à la page, accès au type de fiche, rôle sur le panier et droit métier. Créer des vues POST distinctes pour les actions sensibles. Pour la permission intersites transversale, étendre le formulaire Groupes à cette permission Django explicite, sans exposer de droits étrangers. Réserver les écrans administratifs aux superadministrateurs actifs.

**Réception.** Tester les quatre rôles en accès direct, le cumul de partages, la révocation d’un groupe, le changement de site, les comptes inactifs et le personnel sans privilège. Vérifier que le partage ne donne jamais le droit de modifier une fiche.

### Lot 3 — Recherche, scan et inventaire

Après 2, ajouter depuis les résultats et les fiches. Distinguer « Ajouter » et « Pointer » pour éviter qu’un scan d’inventaire ajoute un document inattendu. Afficher total, pointés et non pointés. Permettre le dépointage, la remise à zéro, le vidage et le déplacement vers un panier compatible avec contrôle des droits sur les deux paniers.

**Réception.** Sur 100 exemplaires attendus, scanner 75 codes distincts puis un doublon. Vérifier 75 pointés et 25 manquants. Un code inconnu ne change rien. Vérifier les zéros initiaux, le clavier, les erreurs, deux scans simultanés et les sélections sur plusieurs pages.

### Lot 4 — Reprise PMB et attribution

Après 3, réutiliser `catalogue/parsing.py` pour une commande `import_pmb_paniers` en simulation par défaut avec validation explicite, limite et journal de rejets sans données personnelles. Lire après les comptes et le catalogue. Confirmer sur des cas connus les liens EXPL vers `legacy_expl_id` et les marqueurs de pointage. Signaler les références introuvables sans valider comme complet un panier incomplet.

**Administration.** Isoler les paniers en attente. Proposer les rapprochements de propriétaires, retrouver les comptes autorisés par identifiant PMB et proposer Contributeur. Un superadministrateur corrige et valide. Enregistrer transactionnellement la provenance unique pour empêcher les doublons et les réapparitions.

**Réception.** Tester simulation sans écriture, propriétaire ambigu ou inactif, oubli d’une référence, reprise après échec et double import après changements locaux. Rapprocher les totaux de la simulation des compteurs source par type. Ne pas importer les autres types avant leur phase.

### Lot 5 — Listes, fichiers et étiquettes

Après 3, partager les filtres entre affichage, impression, PDF, CSV et classeur XLSX. Proposer un aperçu des étiquettes de cote et de codes-barres avec dimensions, marges et position de départ. Réutiliser les feuilles d’impression des périodiques. Évaluer les bibliothèques nécessaires au PDF, au XLSX et aux codes-barres sur les versions Python du projet avant de les retenir.

**Réception.** Exporter les 25 manquants au-delà de la page courante. Vérifier accents, zéros initiaux, cellules texte qui ressemblent à des formules, pagination du PDF et absence de données d’emprunteurs. Imprimer à taille réelle et relire les codes avec une douchette avant déploiement.

### Lot 6 — Historique et protection des réimports

Après 3, enregistrer opération, auteur, périmètre, résultats et changements par exemplaire et champ. Garder anciennes et nouvelles valeurs, état de protection et révision du champ. Adapter `import_pmb_catalogue` avant d’ouvrir les modifications. Autoriser la levée manuelle sur une fiche ou une sélection. Les réimports doivent respecter retraits et transferts.

**Réception.** Sur un exemplaire, modifier la cote, réimporter un autre prix et une autre cote. Seul le prix évolue. Lever la protection, constater l’absence d’effet immédiat puis la reprise PMB au prochain import. Tester aussi le retour d’une valeur à son état précédent après deux éditions.

### Lot 7 — Prévisualisation, validation et annulation

Après 6, valider les onze champs par formulaires Django. Calculer les transformations dans un service partagé par l’aperçu et le POST de confirmation. Utiliser des décimaux pour les prix. Présenter les exclusions et anomalies, figer la sélection confirmée et revérifier droits, état et versions juste avant écriture. Si l’aperçu est périmé, le renouveler. Écrire les changements autorisés et leur historique dans la même transaction.

**Réception.** Vérifier les 100 exemplaires autorisés sur 150, une cote trop longue, un prix illisible avec changement de section, une double confirmation et une erreur au milieu du lot. Annuler 600 changements dont 15 sections modifiées depuis. Restaurer les champs encore admissibles sans écraser un changement ultérieur ou une levée de protection.

### Lot 8 — Désherbage et suppression

Après 6 et 7, filtrer les retraits dans les listes, fiches, recherches, suggestions, exports et compteurs courants. Prévoir un écran de restauration. Interdire retrait et suppression en cas de prêt, de circulation active ou, par précaution proposée, de transit. Isoler la suppression irréversible derrière le contrôle superadministrateur, avec aperçu des conséquences et confirmation.

**Réception.** Vérifier les blocages par POST direct, restaurer une fiche avec ses liens historiques, puis tester séparément la suppression définitive et le réimport sur données synthétiques. Aucun exemplaire retiré ou supprimé ne doit réapparaître automatiquement.

### Lot 9 — Réindexation ciblée

Après 7, identifier les notices liées aux exemplaires, y compris via les bulletins. Dédupliquer les notices et utiliser les mécanismes de recherche existants. L’index FTS5 actuel porte sur les notices. Vérifier les déclencheurs SQLite après chaque migration qui reconstruit leur table.

**Réception.** Comparer les résultats de recherche avant et après correction d’un index de test. Vérifier une notice commune à plusieurs exemplaires, une relation absente, le refus sans droit et la stabilité des résultats hors sélection.

### Lot 10 — Préparation et expédition

Après 6 à 8, créer un transfert avec site de départ, destination, état et lignes par exemplaire. Distinguer ce flux du déplacement entre paniers. Contrôler le site, le droit d’expédition, le statut transférable, l’absence de retrait ou d’autre transit et les prêts. Générer le bordereau à partir des lignes validées. Conserver le site de départ pendant le trajet.

**Réception.** Deux validations concurrentes ne peuvent pas expédier deux fois le même exemplaire. Tester les refus, la réimpression sans nouvel envoi et le maintien du transit lors d’un réimport.

### Lot 11 — Réception et écarts

Après 10, afficher les arrivages du site destinataire indépendamment du partage du panier d’origine. Un scan valide rapproche une ligne attendue, change sa localisation, protège ce changement au réimport et enregistre la réception. Afficher les manquants et signaler les scans inattendus.

**Réception.** Sur 50 envois, recevoir 48 exemplaires, puis lire un doublon et un code étranger. Deux restent en transit. Tester la réception sur un autre site, la reprise après interruption, les deux derniers scans et la clôture sans permission générale intersites.

## Phase 2 — Notices

### Lot 12 — Sélections bibliographiques

Après la phase 1, créer les lignes de notices, intégrer recherche et fiches, reprendre NOTI par `legacy_notice_id` et réutiliser partages, pointage et éditions.

**Corrections collectives.** Réutiliser les validations de `ModifierNoticeForm` pour les seuls champs retenus dans le cadrage. Exiger les droits de consultation et de modification des notices. Adapter les lots 6 et 7 à la prévisualisation, aux transformations de texte et à l’annulation par champ. Préserver la protection actuelle de la notice entière au réimport PMB.

**Réception.** Une notice ayant trois exemplaires ne figure qu’une fois. Tester les résultats paginés, le refus d’écriture en consultation seule, la protection des notices et la recherche après mise à jour. Vérifier les préfixes de titre, l’effacement d’une note facultative, les valeurs interdites pour les référentiels, le refus d’un ISBN transmis par POST et l’annulation après une correction individuelle.

### Lot 13 — Documents numériques

Après 12, importer les références `explnum` par identifiant source et notice, en distinguant leurs URL des couvertures. Ouvrir les liens autorisés, exporter CSV et XLSX, signaler les anomalies, modifier les URL avec aperçu, historique, annulation et conservation des corrections locales. Remplacer un domaine sur le nom d’hôte exact uniquement.

**Déclenchement.** Partager un service de contrôle entre le bouton du panier, une commande Django de lancement externe et les vérifications récurrentes configurées dans MySIGB. Réserver la configuration des horaires, fréquences et périmètres aux superadministrateurs actifs.

**Exécution proposée.** Enregistrer les demandes et les prochaines échéances en base. Faire appeler régulièrement la commande `verifier_liens_paniers --echeances` par le planificateur du serveur pour traiter les demandes et les échéances en attente. Permettre aussi un lancement direct ciblé. Documenter cette étape de déploiement dans COMMANDES.md. Afficher la progression, la dernière exécution et les rapports selon les droits.

**Vérification de la programmation.** Simuler deux déclenchements simultanés, un changement d’heure, la désactivation d’une programmation et une interruption du serveur. Contrôler qu’une échéance ne produit qu’un rapport et qu’une configuration désactivée ne lance plus de contrôle automatique.

**Réception.** Vérifier plusieurs liens par notice, schéma non autorisé, URL vide, doublon d’import, domaine ressemblant et présence du domaine dans la partie chemin. Simuler les réponses HTTP, redirections, délais dépassés et refus d’accès. Contrôler chaque destination, exclure les adresses internes et limiter les délais et le débit. Comparer les rapports des deux modes sur les mêmes cas simulés.

## Phase 3 — Bulletins

### Lot 14 — Sélection des numéros de périodiques

Réutiliser les lots 1 à 5 et la navigation des notices. Rattacher chaque ligne au bulletin et reprendre BULL par `legacy_bulletin_id`. Distinguer le périodique, le numéro et ses exemplaires. Proposer le choix du numéro en cas de code-barres ambigu, car ce champ n’est pas unique sur les bulletins.

**Réception.** Importer un panier vide, puis sélectionner deux numéros avec un même code. Vérifier dates, numérotation, pointages et impressions. Aucune action sur le panier ne doit enregistrer un retour ou démarrer une circulation.

## Phase 4 — Adhérents

### Lot 15 — Sélections de lecteurs et confidentialité

Réutiliser les lots 1 à 5 avec les droits Adhérents et les règles de confidentialité de la fiche. Rapprocher `empr_caddie` et ses lignes via `legacy_empr_id`. Prévoir recherche, sélection, partage, pointage et contrôle des accès après révocation.

**Écritures par lot.** Réutiliser les contrôles de `ModifierAdherentForm` sur les seuls champs retenus, avec les droits de consultation et de modification des adhérents et une permission spécifique de traitement collectif. Adapter le lot 7 à ces champs. Conserver les données de restauration sous accès restreint. Ne jamais copier le texte des messages dans les journaux techniques.

**Exports et impressions.** Déclarer trois permissions de groupe distinctes pour Standard, Étendu et Coordonnées. Appliquer la liste de colonnes du niveau demandé côté serveur avant toute lecture de données, y compris pour les aperçus et les téléchargements directs. Vérifier de nouveau les droits à la remise d’un fichier différé. Journaliser les métadonnées prévues au cadrage, jamais les valeurs exportées.

**Réception.** Tester deux paniers de sources différentes ayant le même numéro, le retrait du droit Adhérents et les accès directs. Aucune coordonnée dans les listes, suggestions ou journaux. Aucun secret OPAC ni détail de prêt dans les paniers. Tester les autorisations d’export avec des données exclusivement fictives. Vérifier la prolongation d’adhésion, la levée de blocage et le refus des champs protégés par POST. Après une correction individuelle de statut, annuler les autres changements sans modifier ce statut.

**Contrôles des sorties.** Comparer les colonnes de chaque niveau sur les impressions, PDF, CSV et XLSX. Tester un lecteur sans permission d’export, une demande de courriel au niveau Standard, un lien direct après révocation et une colonne interdite même au niveau Coordonnées. Vérifier que les fichiers ne sont pas publiquement accessibles.

## Critères communs à chaque lot

**Dépôt.** À l’ouverture des travaux, prendre le prochain numéro libre pour la branche et le dossier `workflow/NNN-slug/plan.md`. Documenter demande, objectif, tâches, réalisation et vérifications. Synchroniser VERSION et package.json selon la livraison. Préparer une PR vers main avec le modèle du dépôt.

**Qualité.** Utiliser le venv du projet, Ruff, les contrôles Django, les migrations sur base de test et la suite de tests complète. Reconstruire le CSS après modification des gabarits. Consigner les commandes et résultats réels, les limites et les contrôles non applicables.

**Volumes.** Sur données synthétiques, comparer une ligne, une page pleine et un panier de plusieurs milliers de lignes. Mesurer les requêtes avec CaptureQueriesContext et examiner les plans SQL avant tout ajout d’index. Paginer les listes avec ordre stable, agréger les compteurs et traiter les imports et exports par lots. Ne pas mettre en cache les droits ni les données nominatives.

**Interface.** Garder les gabarits français et les formulaires accessibles sans JavaScript. Tester clavier, lecteur d’écran, focus après scan, annonces d’erreur et impression. Pour le scan, comparer un rafraîchissement partiel des compteurs avec le formulaire classique avant de retenir HTMX. Contrôler les mêmes droits sur les deux réponses.

**Sécurité des écritures.** Tester les droits par URL et POST, les identifiants hors périmètre, la révocation entre aperçu et confirmation, les soumissions répétées et les collisions sur SQLite. Protéger les formulaires par CSRF. Conserver les données de test et les journaux exempts de données personnelles réelles.

Aucun développement, test applicatif ni relevé de performance n’a été réalisé pendant le cadrage.
