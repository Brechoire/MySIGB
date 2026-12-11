# MAPPING_IMPORT — source vers cible

Cible : MySIGB (Django). Apps prévues : `catalogue` (créée, lecture seule), `adherents`, `circulation`. Exclusions assumees : mots de passe/hachages/sessions/jetons (reinitialiser), caches (*_cache, index_*), historique technique (sessions, logs).

Mesures locales du 25/11/2026 (flux, agrégats seulement) : notices 71 313 ; exemplaires 87 457 ; bulletins 5 478 ; authors 59 638 ; responsability 135 250 ; notices_categories 40 771 ; categories 10 734 ; publishers 6 809 ; collections 7 567 ; sub_collections 564 ; series 3 341 ; docs_type 20 ; docs_statut 12 ; docs_location 12 ; docs_section 35 ; docs_codestat 3.

Import catalogue exécuté le 25/11/2026 (`import_pmb_catalogue --apply`) : 0 rejet de parsing ; 13 239 références orphelines de la source laissées NULL et comptées ; 36 doublons de responsabilité écartés ; 3 liaisons notice-catégorie rejetées.

Correction du 11/12/2026 : `notices.tparent_id` pointe vers `series.serie_id` et `collections.collection_parent` vers `publishers.ed_id` (preuves dans `RELATIONS_SQL.md`). Le parseur gère les instructions multilignes, les listes de colonnes explicites et les échappements MySQL. Le catalogue local a été reconstruit après correction.

| source | sens et preuve | cible (hypothese) | transformation | NULL/sentinelles | ids | verification | statut |
|---|---|---|---|---|---|---|---|
| notices.* | notice biblio ; CREATE TABLE observe | `catalogue.Notice` (modèle créé ; exclus index_*/map_*/opac_*/thumbnail) | utf8mb3->utf8mb4, conserver code/ISBN en chaines ; typdoc brut (code lettres, espace distinct de docs_type) | '' -> NULL ; 0000-00-00 -> NULL | garder notice_id en ref source | COUNT + echantillon metier | importé (71 313) |
| exemplaires.* | exemplaire ; CB UNIQUE observee | `catalogue.Exemplaire` | CB en chaine (zeros initiaux) | expl_bulletin=0 -> NULL | garder expl_id + CB | orphelins sans notice | importé (87 457) |
| bulletins.* | bulletin ; double lien notice | `catalogue.Bulletin` | bulletin_notice -> notice ; num_notice -> notice_depouillement | 0000-00-00 -> NULL | garder bulletin_id | bulletins sans mere | importé (5 478 ; CB non unique dans PMB, doublons conservés) |
| authors + responsability | autorites + liaisons ; PK composite | `catalogue.Auteur` + `catalogue.Responsabilite` | dedupliquer (notice,auteur,fonction,ordre) | fonction '' conservee | garder ids | doublons | importé (59 638 auteurs ; 135 214 responsabilités, 36 doublons écartés) |
| categories + notices_categories | thesaurus + liaison | `catalogue.Categorie` + `catalogue.NoticeCategorie` | PK (num_noeud, langue) -> contrainte | libelle vide conserve | garder num_noeud + langue | doublons (notice, categorie, vedette) | importé (10 734 catégories ; 40 768 liaisons, 3 rejets) |
| users.* sauf secrets (pwd, user_digest exclus) | comptes staff (22 lignes dry-run OK) ; roles fins dans users_roles* | accounts.Compte + Preferences (app créée) | import_pmb_users --apply (idempotent, dry-run défaut) ; fr_FR→fr ; create_dt→date_joined ; mdp inutilisables + force_password_change | dates 0000 → NULL ; prenom NULL → '' | legacy_userid stable | lus=22 sur dump réel (21/10/2026) | partiel (rôles/groupes à mapper) |
| empr.* sauf secrets | lecteurs ; 4 categ / 4 codestat / 2 statuts | adherents.Adherent (a decider) | reinitialiser acces ; categ 2 = compte pro | expiration NULL = a statuer | garder id_empr + CB | adhesions expirees | a faire |
| pret.* | encours ; PK=exemplaire | circulation.Pret (a decider) | recalculer retard (pret_retour < date) | 0000-00-00 -> NULL | couple (empr,expl) | prets orphelins | a faire |
| pret_archive.* | historique denormalise (~complet voulu) | archive/statistiques (a decider) | lots bornes, idempotent (arc_id) | dates zero -> NULL | garder arc_id | COUNT par annee | a faire |
| resa.* + resa_archive | reservations | circulation.Reservation (a decider) | file d'attente | resa_cb '' -> NULL | garder id_resa | resas sans cible | a faire |
| comptes/transactions | finance ; 2 comptes/lecteur supposes | finance (a decider) | montants DECIMAL exacts | solde NULL -> 0.00 | garder id_compte | soldes vs mouvements | a faire |
| docs_type / docs_statut / docs_location / docs_section / docs_codestat | referentiels + 12 sites | `catalogue.TypeDocument` / `StatutExemplaire` / `Site` / `Section` / `CodeStat` | importer avant notices et exemplaires | libelles NULL -> '' | garder ids sources | couverture 20/12/12/35/3 | importé (20/12/12/35/3) |
| publishers / collections / sub_collections / series | autorites editeurs et collections | `catalogue.Editeur` / `Collection` (editeur) / `SousCollection` (collection parente) / `Serie` ; `notices.serie` -> `Serie` | adresses editeurs stockees mais non affichees (RGPD) ; relations confirmees le 11/12/2026 | issn '' conserve | garder ids sources | couverture 6 809 / 7 567 / 564 / 3 341 | importé (6 809 / 7 567 / 564 / 3 341) |
