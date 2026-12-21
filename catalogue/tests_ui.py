"""Tests de la bibliothèque d'icônes et des filtres d'exemplaires."""
import re

from django.core.paginator import Paginator
from django.db import connection
from django.test import Client, SimpleTestCase, TestCase
from django.test.utils import CaptureQueriesContext

from acces.utilitaires_tests import donner_acces
from accounts.models import Compte
from catalogue.models import (
    Bulletin,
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
    pages_pagination,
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


class PaginationNumeroteeTest(SimpleTestCase):
    def _pages(self, nombre, courante, par_page=10):
        page = Paginator(range(nombre * par_page), par_page).get_page(courante)
        return pages_pagination(page)

    def test_peu_de_pages_affiche_tout(self):
        self.assertEqual(self._pages(5, 1), [1, 2, 3, 4, 5])

    def test_debut_de_pagination_avec_ellipse(self):
        self.assertEqual(self._pages(23, 1), [1, 2, 3, None, 23])

    def test_milieu_de_pagination_avec_ellipses(self):
        self.assertEqual(
            self._pages(23, 12), [1, None, 10, 11, 12, 13, 14, None, 23]
        )

    def test_une_seule_page(self):
        self.assertEqual(self._pages(1, 1), [])


def _client_connecte(username="lecteur-exemplaires"):
    compte = Compte.objects.create_user(username=username)
    compte.force_password_change = False
    compte.save()
    donner_acces(compte, "catalogue_notices", "catalogue_exemplaires")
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
        reponse = self.client.get("/catalogue/exemplaires/", {"site": "999999"})
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(
            self._identifiants(reponse),
            [self.exemplaire_1.pk, self.exemplaire_2.pk],
        )

    def test_tri_par_cote(self):
        reponse = self.client.get("/catalogue/exemplaires/", {"tri": "cote"})
        self.assertEqual(
            self._identifiants(reponse),
            [self.exemplaire_2.pk, self.exemplaire_1.pk],
        )

    def test_tri_par_site(self):
        reponse = self.client.get("/catalogue/exemplaires/", {"tri": "site"})
        self.assertEqual(
            self._identifiants(reponse),
            [self.exemplaire_1.pk, self.exemplaire_2.pk],
        )

    def test_tri_invalide_revient_au_code_barres(self):
        reponse = self.client.get("/catalogue/exemplaires/", {"tri": "inconnu"})
        self.assertEqual(
            self._identifiants(reponse),
            [self.exemplaire_1.pk, self.exemplaire_2.pk],
        )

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

    def test_taille_de_page_exemplaires_suit_la_preference(self):
        compte = Compte.objects.get(username="lecteur-exemplaires")
        compte.preferences.nb_per_page_search = 1
        compte.preferences.save(update_fields=["nb_per_page_search"])
        reponse = self.client.get("/catalogue/exemplaires/")
        self.assertEqual(len(reponse.context["page"].object_list), 1)

    def test_icones_et_badges_affiches(self):
        reponse = self.client.get("/catalogue/exemplaires/")
        self.assertContains(reponse, 'data-icone="livre"')
        self.assertContains(reponse, 'data-icone="coche"')
        self.assertContains(reponse, 'data-variante="succes"')
        self.assertContains(reponse, "<span>Empruntable</span>", html=True)
        self.assertContains(reponse, "<span>Livre</span>", html=True)

    def test_statuts_et_types_affiches_sans_infobulle(self):
        reponse = self.client.get("/catalogue/exemplaires/")
        self.assertNotContains(reponse, "data-infobulle-icone")
        self.assertNotContains(reponse, 'role="tooltip"')
        self.assertNotContains(reponse, "/static/js/infobulle-icone.js")

    def test_fiche_notice_affiche_statut_et_type_en_texte(self):
        Exemplaire.objects.create(
            legacy_expl_id=99,
            notice=self.notice,
            code_barres="X999",
            type_document=self.type_livre,
            statut=self.statut_empruntable,
        )
        reponse = self.client.get("/catalogue/1/")
        self.assertContains(reponse, "<span>Empruntable</span>", html=True)
        self.assertContains(reponse, "<span>Livre</span>", html=True)
        self.assertNotContains(reponse, 'role="tooltip"')

    def test_exemplaire_de_periodique_lie_a_la_notice_du_bulletin(self):
        notice_periodique = Notice.objects.create(
            legacy_notice_id=2, titre="Revue test"
        )
        bulletin = Bulletin.objects.create(
            legacy_bulletin_id=1,
            notice=notice_periodique,
            numero="2026-01",
        )
        Exemplaire.objects.create(
            legacy_expl_id=99,
            bulletin=bulletin,
            code_barres="P001",
            site=self.site_1,
            section=self.section_1,
            type_document=self.type_livre,
            statut=self.statut_empruntable,
        )
        reponse = self.client.get("/catalogue/exemplaires/")
        self.assertContains(reponse, "Revue test")
        self.assertContains(reponse, 'href="/catalogue/2/?next=')

    def test_liste_exemplaires_borne_le_nombre_de_requetes(self):
        for tri in ("notice", "site"):
            with self.subTest(tri=tri):
                with CaptureQueriesContext(connection) as requetes:
                    reponse = self.client.get(
                        "/catalogue/exemplaires/", {"tri": tri}
                    )
                self.assertEqual(reponse.status_code, 200)
                # Plafond de la page (dont la sélection légère des identifiants
                # avant chargement des relations) + 2 requêtes fixes d'accès.
                self.assertLessEqual(len(requetes), 13)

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
