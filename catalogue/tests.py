"""Tests de l'app catalogue : modèles miroirs PMB (jeu synthétique uniquement)."""
from datetime import date

from django.db import IntegrityError, connection, transaction
from django.test import Client, TestCase
from django.test.utils import CaptureQueriesContext

from acces.utilitaires_tests import donner_acces
from accounts.models import Compte
from catalogue.models import (
    Auteur,
    Categorie,
    Collection,
    Editeur,
    Exemplaire,
    Notice,
    NoticeCategorie,
    Responsabilite,
    Section,
    Serie,
    Site,
    StatutExemplaire,
    TypeDocument,
)
from catalogue.services import construire_expression_fts


class NoticeTest(TestCase):
    def test_identifiant_pmb_conserve(self):
        notice = Notice.objects.create(legacy_notice_id=140577, titre="Les Misérables")
        self.assertEqual(Notice.objects.get(pk=notice.pk).legacy_notice_id, 140577)
        self.assertEqual(str(notice), "Les Misérables")

    def test_identifiant_pmb_unique(self):
        Notice.objects.create(legacy_notice_id=1, titre="Un")
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Notice.objects.create(legacy_notice_id=1, titre="Deux")

    def test_serie_optionnelle(self):
        serie = Serie.objects.create(legacy_serie_id=1, nom="Ma série")
        notice = Notice.objects.create(
            legacy_notice_id=1, titre="Tome 1", serie=serie
        )
        self.assertEqual(notice.serie, serie)
        self.assertEqual(serie.notices.get(), notice)

    def test_typdoc_conserve_le_code_deux_caracteres(self):
        notice = Notice.objects.create(legacy_notice_id=3, titre="CD", typdoc="b")
        self.assertEqual(notice.typdoc, "b")


class CollectionTest(TestCase):
    def test_collection_rattachee_a_un_editeur(self):
        editeur = Editeur.objects.create(legacy_ed_id=1, nom="Gallimard")
        collection = Collection.objects.create(
            legacy_collection_id=1, nom="Folio", editeur=editeur
        )
        self.assertEqual(collection.editeur, editeur)
        self.assertEqual(editeur.collections.get(), collection)


class ExemplaireTest(TestCase):
    def setUp(self):
        self.notice = Notice.objects.create(legacy_notice_id=10, titre="Notice")
        self.type_doc = TypeDocument.objects.create(legacy_idtyp_doc=1, libelle="Livre")

    def test_code_barres_garde_les_zeros_initiaux(self):
        exemplaire = Exemplaire.objects.create(
            legacy_expl_id=1, notice=self.notice, code_barres="000123", type_document=self.type_doc
        )
        self.assertEqual(Exemplaire.objects.get(pk=exemplaire.pk).code_barres, "000123")

    def test_code_barres_unique(self):
        Exemplaire.objects.create(legacy_expl_id=1, notice=self.notice, code_barres="000123")
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Exemplaire.objects.create(legacy_expl_id=2, notice=self.notice, code_barres="000123")

    def test_plusieurs_exemplaires_sans_code_barres(self):
        Exemplaire.objects.create(legacy_expl_id=1, notice=self.notice, code_barres=None)
        Exemplaire.objects.create(legacy_expl_id=2, notice=self.notice, code_barres=None)
        self.assertEqual(Exemplaire.objects.filter(code_barres__isnull=True).count(), 2)

    def test_exemplaire_sans_notice_mais_avec_bulletin(self):
        from catalogue.models import Bulletin

        bulletin = Bulletin.objects.create(legacy_bulletin_id=1, numero="2024-01")
        exemplaire = Exemplaire.objects.create(
            legacy_expl_id=3, bulletin=bulletin, code_barres="B0001"
        )
        self.assertIsNone(exemplaire.notice)
        self.assertEqual(bulletin.exemplaires.get(), exemplaire)

    def test_index_de_tri_et_filtre_crees(self):
        attendus = {
            "ex_cote_idx",
            "ex_statut_cb_idx",
            "ex_section_cb_idx",
            "ex_site_cb_idx",
            "ex_type_cb_idx",
        }
        with connection.cursor() as curseur:
            contraintes = connection.introspection.get_constraints(
                curseur, "catalogue_exemplaire"
            )
        self.assertTrue(attendus.issubset(contraintes))


class ResponsabiliteTest(TestCase):
    def test_doublon_metier_refuse(self):
        notice = Notice.objects.create(legacy_notice_id=1, titre="Notice")
        auteur = Auteur.objects.create(legacy_author_id=1, nom="Hugo, Victor")
        Responsabilite.objects.create(notice=notice, auteur=auteur, fonction="070", ordre=1)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Responsabilite.objects.create(notice=notice, auteur=auteur, fonction="070", ordre=1)

    def test_meme_auteur_avec_fonction_differente_accepte(self):
        notice = Notice.objects.create(legacy_notice_id=2, titre="Notice")
        auteur = Auteur.objects.create(legacy_author_id=2, nom="Hugo, Victor")
        Responsabilite.objects.create(notice=notice, auteur=auteur, fonction="070", ordre=1)
        Responsabilite.objects.create(notice=notice, auteur=auteur, fonction="440", ordre=2)
        self.assertEqual(notice.responsabilites.count(), 2)


class NoticeCategorieTest(TestCase):
    def test_relation_unique_par_vedette(self):
        notice = Notice.objects.create(legacy_notice_id=1, titre="Notice")
        categorie = Categorie.objects.create(legacy_num_noeud=5, libelle="Roman")
        NoticeCategorie.objects.create(notice=notice, categorie=categorie, num_vedette=1)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                NoticeCategorie.objects.create(notice=notice, categorie=categorie, num_vedette=1)

    def test_acces_many_to_many(self):
        notice = Notice.objects.create(legacy_notice_id=2, titre="Notice")
        categorie = Categorie.objects.create(legacy_num_noeud=6, libelle="Poésie")
        NoticeCategorie.objects.create(notice=notice, categorie=categorie, num_vedette=1)
        self.assertEqual(list(notice.categories.all()), [categorie])


class ReferentielsTest(TestCase):
    def test_editeur_str(self):
        self.assertEqual(str(Editeur.objects.create(legacy_ed_id=1, nom="Gallimard")), "Gallimard")

    def test_type_document_durees(self):
        type_doc = TypeDocument.objects.create(legacy_idtyp_doc=2, libelle="DVD")
        self.assertEqual(type_doc.duree_pret, 31)
        self.assertEqual(type_doc.duree_resa, 15)


def _client_connecte(username="lecteur"):
    compte = Compte.objects.create_user(username=username)
    compte.force_password_change = False
    compte.save()
    donner_acces(compte, "catalogue_notices", "catalogue_exemplaires")
    client = Client()
    client.force_login(compte)
    return client


class CatalogueVuesTest(TestCase):
    def setUp(self):
        self.client = _client_connecte()
        self.notice = Notice.objects.create(
            legacy_notice_id=1,
            titre="Les Misérables",
            code="978-2-1234-5678-9",
            annee="1862",
            typdoc="a",
        )

    def test_liste_necessite_connexion(self):
        reponse = Client().get("/catalogue/")
        self.assertEqual(reponse.status_code, 302)
        self.assertIn("/comptes/connexion/", reponse["Location"])

    def test_liste_affiche_les_notices_et_le_nombre_d_exemplaires(self):
        Exemplaire.objects.create(legacy_expl_id=1, notice=self.notice, code_barres="000123")
        Exemplaire.objects.create(legacy_expl_id=2, notice=self.notice, code_barres="000124")
        reponse = self.client.get("/catalogue/", {"q": "Misérables"})
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Les Misérables")
        self.assertContains(reponse, "1862")
        self.assertContains(reponse, 'href="/catalogue/1/?next=')
        self.assertContains(reponse, "<table")
        self.assertContains(reponse, "<td>2</td>", html=True)

    def test_sans_recherche_n_affiche_pas_les_notices(self):
        # Le premier appel construit les facettes et les options du formulaire.
        self.client.get("/catalogue/")
        with CaptureQueriesContext(connection) as requetes:
            reponse = self.client.get("/catalogue/")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Commencez par une recherche")
        self.assertNotContains(reponse, "<table")
        self.assertNotContains(reponse, "Les Misérables")
        self.assertIsNone(reponse.context["page"])
        self.assertFalse(
            any(
                "catalogue_notice" in requete["sql"]
                for requete in requetes.captured_queries
            )
        )

    def test_liste_borne_le_nombre_de_requetes(self):
        # Les facettes et options sont en cache après le premier affichage.
        self.client.get("/catalogue/")
        with CaptureQueriesContext(connection) as requetes:
            reponse = self.client.get("/catalogue/", {"q": "Misérables"})
        self.assertEqual(reponse.status_code, 200)
        # Requête de recherche, comptage, page, annotations, permissions et
        # contrôles de cache : plafond constant.
        self.assertLessEqual(len(requetes), 13)

    def test_recherche_ignore_les_accents_et_la_casse(self):
        for terme in ("MISÉRABLES", "miserables", "Mis"):
            with self.subTest(terme=terme):
                reponse = self.client.get("/catalogue/", {"q": terme})
                self.assertContains(reponse, "Les Misérables")

    def test_recherche_multi_mots(self):
        Notice.objects.create(legacy_notice_id=2, titre="Notre-Dame de Paris")
        reponse = self.client.get("/catalogue/", {"q": "notre dame"})
        self.assertContains(reponse, "Notre-Dame de Paris")
        self.assertNotContains(reponse, "Les Misérables")

    def test_recherche_dans_le_complement_de_titre(self):
        Notice.objects.create(
            legacy_notice_id=70,
            titre="Titre neutre",
            titre_complement="Sous-titre improbable",
        )
        reponse = self.client.get("/catalogue/", {"q": "improbable"})
        self.assertContains(reponse, "Titre neutre")

    def test_recherche_dans_les_complements_de_titre_2_et_3(self):
        Notice.objects.create(
            legacy_notice_id=71,
            titre="Premier titre",
            titre_complement_2="Deuxieme complement unique",
        )
        Notice.objects.create(
            legacy_notice_id=72,
            titre="Second titre",
            titre_complement_3="Troisieme complement unique",
        )
        self.assertContains(
            self.client.get("/catalogue/", {"q": "deuxieme"}), "Premier titre"
        )
        self.assertContains(
            self.client.get("/catalogue/", {"q": "troisieme"}), "Second titre"
        )
        self.assertNotContains(
            self.client.get("/catalogue/", {"q": "troisieme"}), "Premier titre"
        )

    def test_index_fts_suit_les_complements_de_titre(self):
        notice = Notice.objects.create(
            legacy_notice_id=73,
            titre="Titre neutre",
            titre_complement_2="Ancien complement",
        )
        self.assertContains(
            self.client.get("/catalogue/", {"q": "ancien"}), "Titre neutre"
        )
        notice.titre_complement_2 = ""
        notice.titre_complement_3 = "Nouveau complement"
        notice.save(update_fields=["titre_complement_2", "titre_complement_3"])
        self.assertNotContains(
            self.client.get("/catalogue/", {"q": "ancien"}), "Titre neutre"
        )
        self.assertContains(
            self.client.get("/catalogue/", {"q": "nouveau"}), "Titre neutre"
        )

    def test_recherche_caracteres_speciaux(self):
        for terme in ('"', "*", "-", "AND", "NEAR", 'a"b'):
            with self.subTest(terme=terme):
                reponse = self.client.get("/catalogue/", {"q": terme})
                self.assertEqual(reponse.status_code, 200)

    def test_index_fts_suit_les_modifications(self):
        notice = Notice.objects.create(legacy_notice_id=50, titre="Titre Alpha Unique")
        self.assertContains(
            self.client.get("/catalogue/", {"q": "Alpha"}), "Titre Alpha Unique"
        )
        notice.titre = "Titre Bêta Unique"
        notice.save()
        self.assertNotContains(
            self.client.get("/catalogue/", {"q": "Alpha"}), "Titre Alpha Unique"
        )
        self.assertContains(
            self.client.get("/catalogue/", {"q": "Beta"}), "Titre Bêta Unique"
        )
        notice.delete()
        self.assertNotContains(
            self.client.get("/catalogue/", {"q": "Beta"}), "Titre Bêta Unique"
        )

    def test_index_fts_suit_un_import_par_lots(self):
        Notice.objects.bulk_create(
            [
                Notice(legacy_notice_id=60, titre="Lot Alpha"),
                Notice(legacy_notice_id=61, titre="Lot Bêta"),
            ]
        )
        self.assertContains(self.client.get("/catalogue/", {"q": "Lot"}), "Lot Alpha")
        self.assertContains(self.client.get("/catalogue/", {"q": "Beta"}), "Lot Bêta")

    def test_recherche_par_fragment_de_titre(self):
        Notice.objects.create(legacy_notice_id=2, titre="Notre-Dame de Paris")
        reponse = self.client.get("/catalogue/?q=Notre-Dame")
        self.assertContains(reponse, "Notre-Dame de Paris")
        self.assertNotContains(reponse, "Les Misérables")

    def test_tri_des_notices_departage_les_titres_identiques(self):
        compte = Compte.objects.get(username="lecteur")
        compte.preferences.nb_per_page_search = 1
        compte.preferences.save(update_fields=["nb_per_page_search"])
        Notice.objects.create(legacy_notice_id=10, titre="Titre identique")
        Notice.objects.create(legacy_notice_id=11, titre="Titre identique")
        premiere = self.client.get("/catalogue/", {"q": "identique"})
        deuxieme = self.client.get("/catalogue/", {"q": "identique", "page": 2})
        self.assertEqual(
            [n.legacy_notice_id for n in premiere.context["page"].object_list],
            [10],
        )
        self.assertEqual(
            [n.legacy_notice_id for n in deuxieme.context["page"].object_list],
            [11],
        )

    def test_recherche_par_code(self):
        Notice.objects.create(legacy_notice_id=3, titre="Autre", code="2-070-01234-5")
        reponse = self.client.get("/catalogue/?q=2-070-01234")
        self.assertContains(reponse, "Autre")
        self.assertNotContains(reponse, "Les Misérables")

    def test_pagination_suit_la_preference(self):
        compte = Compte.objects.get(username="lecteur")
        compte.preferences.nb_per_page_search = 20
        compte.preferences.save(update_fields=["nb_per_page_search"])
        for i in range(2, 23):
            Notice.objects.create(legacy_notice_id=i, titre=f"Notice {i:03d}")
        reponse = self.client.get("/catalogue/", {"q": "Notice"})
        self.assertContains(reponse, "page=2")

    def test_fiche_affiche_auteurs_categories_et_exemplaires(self):
        auteur = Auteur.objects.create(legacy_author_id=1, nom="Hugo, Victor")
        Responsabilite.objects.create(notice=self.notice, auteur=auteur, fonction="070", ordre=1)
        categorie = Categorie.objects.create(legacy_num_noeud=10, libelle="Roman français")
        NoticeCategorie.objects.create(notice=self.notice, categorie=categorie, num_vedette=1)
        site = Site.objects.create(legacy_idlocation=5, libelle="Médiathèque Antoon Krings")
        section = Section.objects.create(legacy_idsection=1, libelle="Fiction adulte")
        Exemplaire.objects.create(
            legacy_expl_id=1, notice=self.notice, code_barres="000123",
            cote="R HUGO", site=site, section=section,
        )
        reponse = self.client.get("/catalogue/1/")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Hugo, Victor")
        self.assertContains(reponse, "Roman français")
        self.assertContains(reponse, "000123")
        self.assertContains(reponse, "R HUGO")
        self.assertContains(reponse, "Médiathèque Antoon Krings")
        self.assertContains(reponse, "Fiction adulte")

    def test_liste_compte_les_exemplaires_rattaches_par_bulletin(self):
        from catalogue.models import Bulletin

        bulletin = Bulletin.objects.create(
            legacy_bulletin_id=1, notice=self.notice, numero="2026-01"
        )
        Exemplaire.objects.create(
            legacy_expl_id=1, notice=self.notice, code_barres="DIRECT"
        )
        Exemplaire.objects.create(
            legacy_expl_id=2, bulletin=bulletin, code_barres="BULLETIN"
        )
        reponse = self.client.get("/catalogue/", {"q": "Misérables"})
        notice = reponse.context["page"].object_list[0]
        self.assertEqual(notice.nb_exemplaires, 2)

    def test_liste_ne_compte_pas_deux_fois_un_exemplaire_direct_et_bulletin(self):
        from catalogue.models import Bulletin

        bulletin = Bulletin.objects.create(
            legacy_bulletin_id=2, notice=self.notice, numero="2026-02"
        )
        Exemplaire.objects.create(
            legacy_expl_id=3,
            notice=self.notice,
            bulletin=bulletin,
            code_barres="DOUBLE",
        )
        reponse = self.client.get("/catalogue/", {"q": "Misérables"})
        notice = reponse.context["page"].object_list[0]
        self.assertEqual(notice.nb_exemplaires, 1)

    def test_fiche_titre_long_peut_se_couper(self):
        reponse = self.client.get("/catalogue/1/")
        self.assertContains(
            reponse,
            "[overflow-wrap:anywhere]",
            html=False,
        )

    def test_fiche_affiche_les_notes_et_la_mention_de_collection(self):
        self.notice.mention_collection = "Collection bleue"
        self.notice.numero_volume = "7"
        self.notice.notes_generales = "Note générale <b>importée</b>"
        self.notice.notes_contenu = "Note de contenu"
        self.notice.save()
        reponse = self.client.get("/catalogue/1/")
        self.assertContains(reponse, "Mention de collection")
        self.assertContains(reponse, "Collection bleue")
        self.assertContains(reponse, "Tome 7")
        self.assertContains(reponse, "Note générale &lt;b&gt;importée&lt;/b&gt;", html=False)
        self.assertContains(reponse, "Note de contenu")

    def test_fiche_affiche_un_lien_http_sur_et_échappe_les_autres(self):
        self.notice.lien = "https://exemple.org/notice/1"
        self.notice.save()
        reponse = self.client.get("/catalogue/1/")
        self.assertContains(
            reponse,
            'href="https://exemple.org/notice/1" target="_blank" rel="noopener noreferrer"',
        )
        self.assertContains(reponse, "(nouvel onglet)")
        self.notice.lien = "javascript:alert('x')"
        self.notice.save()
        reponse = self.client.get("/catalogue/1/")
        self.assertNotContains(reponse, 'href="javascript:')
        self.assertContains(reponse, "javascript:alert(&#x27;x&#x27;)")

    def test_fiche_ne_divulgue_pas_les_traces_d_emprunteur_ni_les_commentaires(self):
        self.notice.commentaire_gestion = "COMMENTAIRE-INTERNE"
        self.notice.save()
        Exemplaire.objects.create(
            legacy_expl_id=1,
            notice=self.notice,
            code_barres="000123",
            last_empr_legacy=987654,
            commentaire="COMMENTAIRE-EXEMPLAIRE",
        )
        for url in ("/catalogue/1/", "/catalogue/?q=Misérables", "/catalogue/exemplaires/"):
            with self.subTest(url=url):
                reponse = self.client.get(url)
                self.assertNotContains(reponse, "987654")
                self.assertNotContains(reponse, "COMMENTAIRE-INTERNE")
                self.assertNotContains(reponse, "COMMENTAIRE-EXEMPLAIRE")

    def test_fiche_affiche_les_exemplaires_rattaches_par_bulletin(self):
        from catalogue.models import Bulletin

        bulletin = Bulletin.objects.create(
            legacy_bulletin_id=3, notice=self.notice, numero="2026-03"
        )
        Exemplaire.objects.create(
            legacy_expl_id=4, bulletin=bulletin, code_barres="B0003"
        )
        reponse = self.client.get("/catalogue/1/")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "B0003")
        self.assertContains(reponse, "2026-03")
        self.assertNotContains(reponse, "Aucun exemplaire rattaché")

    def test_retour_depuis_une_notice_conserve_la_recherche(self):
        reponse = self.client.get(
            "/catalogue/1/", {"next": "/catalogue/?q=Misérables&page=2"}
        )
        self.assertContains(
            reponse,
            'href="/catalogue/?q=Misérables&amp;page=2"',
        )
        self.assertContains(reponse, "Retour au catalogue")

    def test_retour_vers_exemplaires_a_un_libelle_adapte(self):
        reponse = self.client.get(
            "/catalogue/1/", {"next": "/catalogue/exemplaires/?q=000123"}
        )
        self.assertContains(
            reponse,
            'href="/catalogue/exemplaires/?q=000123"',
        )
        self.assertContains(reponse, "Retour aux exemplaires")

    def test_retour_depuis_une_notice_refuse_une_url_externe(self):
        reponse = self.client.get("/catalogue/1/", {"next": "https://exemple.org/"})
        self.assertContains(reponse, 'href="/catalogue/"')
        self.assertNotContains(reponse, "exemple.org")

    def test_retour_refuse_une_url_protocole_relatif(self):
        reponse = self.client.get("/catalogue/1/", {"next": "//exemple.org/catalogue/"})
        self.assertContains(reponse, 'href="/catalogue/"')
        self.assertNotContains(reponse, "exemple.org")

    def test_lien_vers_notice_depuis_resultats_conserve_la_recherche(self):
        reponse = self.client.get("/catalogue/", {"q": "Misérables"})
        self.assertContains(
            reponse,
            'href="/catalogue/1/?next=/catalogue/%3Fq%3DMis%25C3%25A9rables"',
        )

    def test_lien_vers_notice_depuis_exemplaires_conserve_le_contexte(self):
        Exemplaire.objects.create(
            legacy_expl_id=1, notice=self.notice, code_barres="000123"
        )
        reponse = self.client.get(
            "/catalogue/exemplaires/", {"q": "000123", "tri": "cote"}
        )
        self.assertContains(
            reponse,
            '?next=/catalogue/exemplaires/%3Fq%3D000123%26tri%3Dcote',
        )

    def test_lien_vers_notice_en_cartes_conserve_la_recherche(self):
        self.client.post(
            "/catalogue/", {"affichage": "cartes", "q": "Misérables"}
        )
        reponse = self.client.get("/catalogue/", {"q": "Misérables"})
        self.assertContains(
            reponse,
            'href="/catalogue/1/?next=/catalogue/%3Fq%3DMis%25C3%25A9rables"',
        )

    def test_fiche_structure_en_sections_et_details_techniques_replies(self):
        reponse = self.client.get("/catalogue/1/")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, 'aria-labelledby="exemplaires-titre"')
        self.assertContains(reponse, "Aucun exemplaire rattaché")
        self.assertContains(reponse, 'id="details-titre"')
        self.assertContains(reponse, "<details")
        self.assertContains(reponse, "<summary")
        self.assertContains(reponse, "Données techniques")
        self.assertContains(reponse, "Niveau bibliographique")
        self.assertFalse(reponse.context["a_contenu_editorial"])
        self.assertNotContains(reponse, "@3xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]")
        self.assertNotContains(reponse, 'id="auteurs"')

    def test_fiche_grille_deux_colonnes_avec_contenu_editorial(self):
        self.notice.resume = "Un résumé de notice."
        self.notice.save(update_fields=["resume"])
        reponse = self.client.get("/catalogue/1/")
        self.assertTrue(reponse.context["a_contenu_editorial"])
        self.assertContains(reponse, "@3xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]")
        contenu = reponse.content.decode()
        self.assertLess(contenu.index('id="resume"'), contenu.index('id="details-titre"'))
        self.assertLess(contenu.index('id="details-titre"'), contenu.index('id="exemplaires"'))
        self.assertContains(reponse, 'aria-labelledby="resume-titre"')
        self.assertContains(reponse, "Un résumé de notice.")

    def test_fiche_affiche_les_details_et_omet_les_champs_vides(self):
        self.notice.titre_complement_3 = "Naruto next generations"
        self.notice.editeur_1 = Editeur.objects.create(
            legacy_ed_id=1, nom="Kana"
        )
        self.notice.serie = Serie.objects.create(
            legacy_serie_id=1, nom="Boruto"
        )
        self.notice.numero_volume = "16"
        self.notice.date_parution = date(2023, 1, 1)
        self.notice.nb_pages = "171 p."
        self.notice.illustration = "ill."
        self.notice.dimensions = "18 cm"
        self.notice.prix = "6.95 €"
        self.notice.save()
        reponse = self.client.get("/catalogue/1/")
        for texte in (
            "Naruto next generations",
            "Édition",
            "Description matérielle",
            "Kana",
            "Tome 16",
            "1 janvier 2023",
            "171 p.",
            "ill.",
            "18 cm",
            "6.95 €",
        ):
            with self.subTest(texte=texte):
                self.assertContains(reponse, texte)
        self.assertNotContains(reponse, "<dd>—</dd>", html=True)
        self.assertContains(reponse, "Boruto", count=1)

    def test_fiche_affiche_couverture_placeholder_et_url_externe(self):
        reponse = self.client.get("/catalogue/1/")
        self.assertContains(reponse, "Pas de couverture")
        self.assertNotContains(reponse, "data-couverture>")

        self.notice.couverture_url = "https://exemple.test/couverture.webp"
        self.notice.save(update_fields=["couverture_url"])
        reponse = self.client.get("/catalogue/1/")
        self.assertContains(
            reponse, 'src="https://exemple.test/couverture.webp"'
        )
        self.assertContains(
            reponse, 'alt="Couverture de Les Misérables"'
        )
        self.assertContains(reponse, 'referrerpolicy="no-referrer"')
        self.assertContains(reponse, "data-couverture-repli")

        self.notice.couverture = "catalogue/couvertures/1-locale.png"
        self.notice.save(update_fields=["couverture"])
        reponse = self.client.get("/catalogue/1/")
        self.assertContains(
            reponse, 'src="/media/catalogue/couvertures/1-locale.png"'
        )
        self.assertNotContains(
            reponse, 'src="https://exemple.test/couverture.webp"'
        )

    def test_fiche_roles_auteurs_et_liens_de_retour(self):
        hugo = Auteur.objects.create(legacy_author_id=10, nom="Hugo, Victor")
        illustrateur = Auteur.objects.create(
            legacy_author_id=11, nom="Dessinateur Test"
        )
        Responsabilite.objects.create(
            notice=self.notice, auteur=hugo, fonction="070", ordre=1
        )
        Responsabilite.objects.create(
            notice=self.notice, auteur=illustrateur, fonction="440", ordre=2
        )
        reponse = self.client.get("/catalogue/1/")
        self.assertContains(reponse, "Hugo, Victor")
        self.assertContains(reponse, "Dessinateur Test")
        self.assertContains(reponse, ">Auteur</span>", html=False)
        self.assertContains(reponse, "Fonction PMB 440")
        self.assertFalse(reponse.context["a_contenu_editorial"])
        contenu = reponse.content.decode()
        self.assertLess(contenu.index('id="auteurs"'), contenu.index('id="details-titre"'))
        self.assertContains(
            reponse, 'href="/catalogue/auteurs/10/?next=/catalogue/1/"'
        )

    def test_fiche_lignes_exemplaires_et_type_principal(self):
        type_manga = TypeDocument.objects.create(
            legacy_idtyp_doc=1, libelle="Manga"
        )
        type_livre = TypeDocument.objects.create(
            legacy_idtyp_doc=2, libelle="Livre"
        )
        statut = StatutExemplaire.objects.create(
            legacy_idstatut=1, libelle="Empruntable"
        )
        site = Site.objects.create(
            legacy_idlocation=1, libelle="Médiathèque Antoon Krings"
        )
        section = Section.objects.create(
            legacy_idsection=1, libelle="Fiction adulte"
        )
        for identifiant in (1, 2):
            Exemplaire.objects.create(
                legacy_expl_id=identifiant,
                notice=self.notice,
                code_barres=f"96084596{identifiant}",
                cote="BD KOD",
                site=site,
                section=section,
                statut=statut,
                type_document=type_manga,
            )
        Exemplaire.objects.create(
            legacy_expl_id=3,
            notice=self.notice,
            code_barres="X3",
            type_document=type_livre,
        )
        reponse = self.client.get("/catalogue/1/")
        self.assertEqual(reponse.context["type_principal"], "Manga")
        self.assertEqual(reponse.context["nb_exemplaires"], 3)
        self.assertContains(reponse, "(3)</span>", count=1)
        self.assertContains(reponse, '<dl class="ligne-exemplaire', count=3)
        self.assertContains(reponse, "X3")
        self.assertContains(reponse, "BD KOD")
        self.assertContains(reponse, "960845961")
        self.assertContains(reponse, "Médiathèque Antoon Krings")
        self.assertContains(reponse, "Fiction adulte")
        self.assertContains(reponse, 'data-variante="succes"')
        self.assertNotContains(reponse, "<table")

    def test_fiche_inexistante_repond_404(self):
        reponse = self.client.get("/catalogue/999/")
        self.assertEqual(reponse.status_code, 404)

    def test_fiche_ne_requete_pas_par_categorie(self):
        for noeud, libelle in ((20, "Roman"), (21, "Poésie"), (22, "Théâtre")):
            categorie = Categorie.objects.create(legacy_num_noeud=noeud, libelle=libelle)
            NoticeCategorie.objects.create(notice=self.notice, categorie=categorie, num_vedette=1)
        with CaptureQueriesContext(connection) as requetes:
            self.client.get("/catalogue/1/")
        # 10 requêtes attendues : session, utilisateur, permissions d'accès
        # (groupes et permissions), identité du réseau, notice, 3 préchargements
        # vides (responsabilités, bulletins, exemplaires) et catégories
        # préchargées.
        self.assertLessEqual(len(requetes), 10)

    def test_liste_exemplaires_recherche_par_code_barres(self):
        Exemplaire.objects.create(legacy_expl_id=1, notice=self.notice, code_barres="000123", cote="R HUGO")
        Exemplaire.objects.create(legacy_expl_id=2, notice=self.notice, code_barres="000456", cote="R ZOLA")
        reponse = self.client.get("/catalogue/exemplaires/?q=000456")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "000456")
        self.assertNotContains(reponse, "000123")

    def test_formulaire_exemplaires_est_decrit_et_reinitialisable(self):
        reponse = self.client.get("/catalogue/exemplaires/?q=000456")
        self.assertContains(reponse, 'aria-describedby="recherche-aide"')
        self.assertContains(reponse, 'id="recherche-aide"')
        self.assertContains(reponse, "Effacer la recherche")

    def test_recherche_exemplaires_affiche_le_contexte(self):
        reponse = self.client.get("/catalogue/exemplaires/?q=000456")
        self.assertContains(reponse, "Résultats pour « 000456 »")
        self.assertContains(reponse, "Consulter les notices")

    def test_etat_vide_exemplaires_propose_de_reinitialiser(self):
        reponse = self.client.get("/catalogue/exemplaires/?q=introuvable")
        self.assertContains(reponse, "Aucun exemplaire")
        self.assertContains(reponse, "Aucun résultat pour « introuvable »")
        self.assertContains(reponse, "Réinitialiser tous les critères")

    def test_pagination_exemplaires_conserve_la_recherche(self):
        for i in range(1, 23):
            Exemplaire.objects.create(
                legacy_expl_id=100 + i, notice=self.notice, code_barres=f"EX{i:04d}"
            )
        reponse = self.client.get("/catalogue/exemplaires/?q=EX")
        self.assertContains(reponse, "Résultats pour « EX »")
        self.assertContains(reponse, "22 exemplaires")
        self.assertContains(reponse, "q=EX&amp;page=2")
        self.assertContains(reponse, "Dernière")

    def test_pagination_exemplaires_affiche_la_tranche(self):
        for i in range(1, 25):
            Exemplaire.objects.create(
                legacy_expl_id=200 + i, notice=self.notice, code_barres=f"TR{i:04d}"
            )
        reponse = self.client.get("/catalogue/exemplaires/?q=TR")
        self.assertContains(
            reponse, "Exemplaires 1 à 20 sur 24 exemplaires"
        )
        self.assertContains(reponse, 'name="par_page" value="20"')
        self.assertContains(reponse, 'aria-current="page"')

    def test_changement_taille_page_exemplaires_conserve_les_filtres(self):
        reponse = self.client.post(
            "/catalogue/exemplaires/",
            {"par_page": "50", "q": "EX", "tri": "cote"},
        )
        self.assertEqual(reponse.status_code, 302)
        self.assertIn("q=EX", reponse["Location"])
        self.assertIn("tri=cote", reponse["Location"])
        self.assertNotIn("par_page=", reponse["Location"])
        self.assertNotIn("page=", reponse["Location"])
        compte = Compte.objects.get(username="lecteur")
        self.assertEqual(compte.preferences.nb_per_page_search, 50)

    def test_liste_vide_affiche_un_message(self):
        Notice.objects.all().delete()
        reponse = self.client.get("/catalogue/", {"q": "introuvable"})
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Aucune notice")

    def test_formulaire_de_recherche_est_decrit_et_reinitialisable(self):
        reponse = self.client.get("/catalogue/?q=Victor")
        self.assertContains(reponse, 'aria-describedby="recherche-aide"')
        self.assertContains(reponse, 'id="recherche-aide"')
        self.assertContains(reponse, "Effacer la recherche")

    def test_recherche_affiche_le_contexte_dans_le_titre(self):
        reponse = self.client.get("/catalogue/?q=Notre-Dame")
        self.assertContains(reponse, "Résultats pour « Notre-Dame »")

    def test_etat_vide_propose_de_reinitialiser_la_recherche(self):
        reponse = self.client.get("/catalogue/?q=introuvable")
        self.assertContains(reponse, "Aucune notice")
        self.assertContains(reponse, "Aucun résultat pour « introuvable »")
        self.assertContains(reponse, "Effacer la recherche")

    def test_pagination_conserve_la_recherche(self):
        for i in range(2, 23):
            Notice.objects.create(legacy_notice_id=i, titre=f"Les Misérables {i:03d}")
        reponse = self.client.get("/catalogue/?q=Misérables")
        self.assertContains(reponse, "Résultats pour « Misérables »")
        self.assertContains(reponse, "22 notices")
        self.assertContains(reponse, "q=Mis%C3%A9rables&amp;page=2")
        self.assertContains(reponse, "Dernière")

    def test_lien_catalogue_present_header_et_footer(self):
        reponse = self.client.get("/")
        contenu = reponse.content.decode()
        # Le header, le footer et les accès rapides de l'accueil pointent
        # vers le catalogue.
        self.assertGreaterEqual(contenu.count('href="/catalogue/"'), 2)


class RechercheFtsTest(TestCase):
    def test_expression_par_mots(self):
        self.assertEqual(
            construire_expression_fts("Les Misérables"),
            '"Les"* AND "Misérables"*',
        )

    def test_expression_sans_mot(self):
        self.assertIsNone(construire_expression_fts(' " * - '))

    def test_expression_neutralise_les_operateurs(self):
        self.assertEqual(
            construire_expression_fts('a" OR * b'),
            '"a"* AND "OR"* AND "b"*',
        )

