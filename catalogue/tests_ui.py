"""Tests de la bibliothèque d'icônes et des filtres d'exemplaires."""
import re

from django.test import Client, SimpleTestCase, TestCase

from accounts.models import Compte
from catalogue.models import (
    Exemplaire,
    Notice,
    Section,
    Site,
    StatutExemplaire,
    TypeDocument,
)
from catalogue.templatetags.catalogue_ui import (
    icone_statut,
    icone_type,
    variante_statut,
)


class IconesCatalogueTest(SimpleTestCase):
    def test_icone_type_libelles_reels(self):
        cas = {
            "Album": "livre",
            "Bande-dessinée adulte": "livre-ouvert",
            "Bande-dessinée enfant": "livre-ouvert",
            "CD": "disque",
            "Cd-Rom": "disque",
            "Coffret série TV": "film",
            "DVD": "film",
            "Grand caractère": "grand-caractere",
            "Jeu": "manette",
            "K7-Vidéo": "film",
            "Lecteur de livre audio": "casque",
            "Liseuse": "liseuse",
            "Livre": "livre",
            "Livre CD": "livre",
            "Livre DVD": "livre",
            "Livre audio": "casque",
            "Manga": "livre-ouvert",
            "Objet d'animation": "etincelles",
            "Partition": "musique",
            "Périodique": "journal",
        }
        for libelle, attendu in cas.items():
            with self.subTest(libelle=libelle):
                self.assertEqual(icone_type(libelle), attendu)

    def test_icone_type_repli(self):
        self.assertEqual(icone_type("Type inconnu"), "fichier")
        self.assertEqual(icone_type(""), "fichier")
        self.assertEqual(icone_type(None), "fichier")

    def test_statuts_reels(self):
        cas = {
            "Empruntable": ("succes", "coche"),
            "Consultable sur place": ("info", "oeil"),
            "Consultable sur demande": ("info", "oeil"),
            "Nouveautés": ("accent", "etincelles"),
            "En attente de transfert": ("attention", "horloge"),
            "En transfert": ("attention", "camion"),
            "En réparation": ("attention", "outil"),
            "Perdu": ("danger", "alerte"),
            "Pilonné": ("neutre", "archive"),
            "Non consultable": ("danger", "interdit"),
            "En cours d'import MDN": ("neutre", "import"),
            "A rendre à la MDN": ("attention", "retour"),
        }
        for libelle, (variante, icone) in cas.items():
            with self.subTest(libelle=libelle):
                self.assertEqual(variante_statut(libelle), variante)
                self.assertEqual(icone_statut(libelle), icone)

    def test_statut_repli(self):
        for libelle in ("Statut inconnu", "", None):
            with self.subTest(libelle=libelle):
                self.assertEqual(variante_statut(libelle), "neutre")
                self.assertEqual(icone_statut(libelle), "info")


def _client_connecte(username="lecteur-exemplaires"):
    compte = Compte.objects.create_user(username=username)
    compte.force_password_change = False
    compte.save()
    client = Client()
    client.force_login(compte)
    return client


class ExemplairesFiltresTest(TestCase):
    def setUp(self):
        self.client = _client_connecte()
        self.notice = Notice.objects.create(legacy_notice_id=1, titre="Notice test")
        self.site_1 = Site.objects.create(legacy_idlocation=1, libelle="Site A")
        self.site_2 = Site.objects.create(legacy_idlocation=2, libelle="Site B")
        self.section_1 = Section.objects.create(legacy_idsection=1, libelle="Section A")
        self.section_2 = Section.objects.create(legacy_idsection=2, libelle="Section B")
        self.type_livre = TypeDocument.objects.create(legacy_idtyp_doc=1, libelle="Livre")
        self.type_dvd = TypeDocument.objects.create(legacy_idtyp_doc=2, libelle="DVD")
        self.statut_empruntable = StatutExemplaire.objects.create(
            legacy_idstatut=1, libelle="Empruntable"
        )
        self.statut_sur_place = StatutExemplaire.objects.create(
            legacy_idstatut=2, libelle="Consultable sur place"
        )
        self.exemplaire_1 = Exemplaire.objects.create(
            legacy_expl_id=1,
            notice=self.notice,
            code_barres="A001",
            cote="B 2",
            site=self.site_1,
            section=self.section_1,
            type_document=self.type_livre,
            statut=self.statut_empruntable,
        )
        self.exemplaire_2 = Exemplaire.objects.create(
            legacy_expl_id=2,
            notice=self.notice,
            code_barres="B002",
            cote="A 1",
            site=self.site_2,
            section=self.section_2,
            type_document=self.type_dvd,
            statut=self.statut_sur_place,
        )

    def _identifiants(self, reponse):
        return [exemplaire.pk for exemplaire in reponse.context["page"].object_list]

    def test_filtre_par_site(self):
        reponse = self.client.get("/catalogue/exemplaires/", {"site": self.site_1.pk})
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(self._identifiants(reponse), [self.exemplaire_1.pk])

    def test_filtres_combines(self):
        reponse = self.client.get(
            "/catalogue/exemplaires/",
            {"site": self.site_2.pk, "type_doc": self.type_dvd.pk},
        )
        self.assertEqual(self._identifiants(reponse), [self.exemplaire_2.pk])

    def test_filtre_invalide_ignore(self):
        reponse = self.client.get(
            "/catalogue/exemplaires/", {"q": "00", "site": "999999"}
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(
            self._identifiants(reponse),
            [self.exemplaire_1.pk, self.exemplaire_2.pk],
        )

    def test_tri_par_cote(self):
        reponse = self.client.get(
            "/catalogue/exemplaires/", {"q": "00", "tri": "cote"}
        )
        self.assertEqual(
            self._identifiants(reponse),
            [self.exemplaire_2.pk, self.exemplaire_1.pk],
        )

    def test_tri_invalide_revient_au_code_barres(self):
        reponse = self.client.get(
            "/catalogue/exemplaires/", {"q": "00", "tri": "inconnu"}
        )
        self.assertEqual(
            self._identifiants(reponse),
            [self.exemplaire_1.pk, self.exemplaire_2.pk],
        )

    def test_tri_seul_n_affiche_pas_de_resultats(self):
        reponse = self.client.get("/catalogue/exemplaires/", {"tri": "cote"})
        self.assertEqual(reponse.status_code, 200)
        self.assertIsNone(reponse.context["page"])
        self.assertContains(reponse, "Commencez par une recherche")
        self.assertNotContains(reponse, "<table")

    def test_pagination_conserve_les_filtres(self):
        for index in range(10, 31):
            Exemplaire.objects.create(
                legacy_expl_id=index,
                notice=self.notice,
                code_barres=f"C{index:03d}",
                site=self.site_1,
                type_document=self.type_livre,
                statut=self.statut_empruntable,
            )
        reponse = self.client.get(
            "/catalogue/exemplaires/", {"site": self.site_1.pk}
        )
        contenu = reponse.content.decode()
        liens_page_2 = re.findall(r'href="([^"]*page=2[^"]*)"', contenu)
        self.assertTrue(
            any(f"site={self.site_1.pk}" in lien for lien in liens_page_2),
            "le lien de pagination doit conserver le filtre site",
        )

    def test_icones_et_badges_affiches(self):
        reponse = self.client.get("/catalogue/exemplaires/", {"q": "A001"})
        self.assertContains(reponse, 'data-icone="livre"')
        self.assertContains(reponse, 'data-icone="coche"')
        self.assertContains(reponse, 'data-variante="succes"')
        self.assertContains(reponse, "Empruntable")

    def test_infobulles_icones_accessibles(self):
        reponse = self.client.get("/catalogue/exemplaires/", {"q": "A001"})
        self.assertContains(reponse, "data-infobulle-icone")
        self.assertContains(reponse, 'role="tooltip"')
        self.assertContains(reponse, 'aria-describedby="statut-')
        self.assertContains(reponse, 'aria-describedby="type-doc-')
        self.assertContains(reponse, 'aria-expanded="false"')
        self.assertContains(reponse, "Statut de l'exemplaire")
        self.assertContains(reponse, "Type de document")
        self.assertContains(reponse, "/static/js/infobulle-icone.js")

    def test_fiche_notice_affiche_les_infobulles(self):
        Exemplaire.objects.create(
            legacy_expl_id=99,
            notice=self.notice,
            code_barres="X999",
            type_document=self.type_livre,
            statut=self.statut_empruntable,
        )
        reponse = self.client.get("/catalogue/1/")
        self.assertContains(reponse, 'aria-describedby="type-doc-')
        self.assertContains(reponse, 'aria-describedby="statut-')
        self.assertContains(reponse, 'role="tooltip"')

    def test_recherche_conserve_les_filtres(self):
        reponse = self.client.get(
            "/catalogue/exemplaires/", {"q": "A001", "site": self.site_1.pk}
        )
        self.assertContains(
            reponse,
            f'<input type="hidden" name="site" value="{self.site_1.pk}">',
            html=True,
        )

    def test_effacer_recherche_conserve_les_filtres(self):
        reponse = self.client.get(
            "/catalogue/exemplaires/", {"q": "A001", "site": self.site_1.pk}
        )
        self.assertContains(reponse, f'href="?site={self.site_1.pk}"')

    def test_reinitialiser_filtres_conserve_la_recherche(self):
        reponse = self.client.get(
            "/catalogue/exemplaires/", {"q": "A001", "site": self.site_1.pk}
        )
        self.assertContains(reponse, 'href="?q=A001"')
