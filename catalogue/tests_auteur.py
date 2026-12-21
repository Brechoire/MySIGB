"""Tests de la fiche auteur et des liens vers les auteurs."""
from django.db import connection
from django.test import Client, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from acces.utilitaires_tests import donner_acces
from accounts.models import Compte
from catalogue.models import (
    Auteur,
    Exemplaire,
    Notice,
    Responsabilite,
    TypeDocument,
)


def _client_connecte(username="lecteur-auteur", acces=("catalogue_notices",)):
    compte = Compte.objects.create_user(username=username)
    compte.force_password_change = False
    compte.save()
    if acces:
        donner_acces(compte, *acces)
    client = Client()
    client.force_login(compte)
    return client


class AuteurVuesTest(TestCase):
    def setUp(self):
        self.client = _client_connecte()
        self.hugo = Auteur.objects.create(
            legacy_author_id=1,
            nom="Hugo, Victor",
            nom_rejete="Victor",
            date="1802-1885",
            lieu="Besançon",
            ville="Paris",
            pays="France",
            isni="0000 0001 2140 0000",
            web="https://exemple.org/hugo",
        )
        self.herge = Auteur.objects.create(
            legacy_author_id=2,
            nom="Hergé",
        )
        self.sans_notice = Auteur.objects.create(
            legacy_author_id=3,
            nom="Auteur sans notice",
        )
        self.renvoi = Auteur.objects.create(
            legacy_author_id=4,
            nom="Auteur renvoi",
            see=self.hugo,
        )
        self.notice_1 = Notice.objects.create(
            legacy_notice_id=1,
            titre="Les Misérables",
            annee="1862",
            code="978-2-1234-5678-9",
        )
        self.notice_2 = Notice.objects.create(
            legacy_notice_id=2,
            titre="Notre-Dame de Paris",
            annee="1831",
        )
        self.notice_3 = Notice.objects.create(
            legacy_notice_id=3,
            titre="Le Tuteur",
            annee="2020",
        )
        for notice, auteur in (
            (self.notice_1, self.hugo),
            (self.notice_2, self.hugo),
            (self.notice_3, self.herge),
        ):
            Responsabilite.objects.create(
                notice=notice, auteur=auteur, fonction="070", ordre=1
            )
        # Même auteur et même notice avec une seconde fonction : la notice ne
        # doit apparaître qu'une fois sur la fiche auteur.
        Responsabilite.objects.create(
            notice=self.notice_1, auteur=self.hugo, fonction="440", ordre=2
        )
        self.type_livre = TypeDocument.objects.create(
            legacy_idtyp_doc=1, libelle="Roman"
        )
        Exemplaire.objects.create(
            legacy_expl_id=1,
            notice=self.notice_1,
            code_barres="000123",
            type_document=self.type_livre,
        )

    def _url_auteur(self, auteur):
        return reverse(
            "catalogue:auteur_detail", args=[auteur.legacy_author_id]
        )

    def test_fiche_auteur_affiche_metadonnees_et_notices(self):
        reponse = self.client.get(self._url_auteur(self.hugo))
        self.assertEqual(reponse.status_code, 200)
        for attendu in (
            "Hugo, Victor",
            "Prénom / complément",
            "Victor",
            "Dates",
            "1802-1885",
            "Lieu",
            "Besançon",
            "Ville",
            "Paris",
            "Pays",
            "France",
            "ISNI",
            "0000 0001 2140 0000",
            "Site web",
            "https://exemple.org/hugo",
            "Les Misérables",
            "Notre-Dame de Paris",
            "Roman",
        ):
            with self.subTest(attendu=attendu):
                self.assertContains(reponse, attendu)
        self.assertNotContains(reponse, "Le Tuteur")
        self.assertContains(reponse, 'target="_blank"')
        self.assertContains(reponse, 'rel="noopener noreferrer"')
        self.assertEqual(reponse.context["page"].paginator.count, 2)
        self.assertEqual(len(reponse.context["page"].object_list), 2)

    def test_fiche_auteur_dedoublonne_les_notices(self):
        reponse = self.client.get(self._url_auteur(self.hugo))
        self.assertEqual(reponse.context["page"].paginator.count, 2)
        self.assertContains(reponse, "Notices 1 à 2 sur 2 notices")

    def test_fiche_auteur_inconnue_renvoie_404(self):
        reponse = self.client.get("/catalogue/auteurs/999999/")
        self.assertEqual(reponse.status_code, 404)

    def test_fiche_auteur_sans_notice_affiche_un_etat_vide(self):
        reponse = self.client.get(self._url_auteur(self.sans_notice))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Aucune notice liée à cet auteur")
        self.assertNotContains(reponse, 'id="affichage-label"')

    def test_renvoi_voir_aussi_est_cliquable(self):
        reponse = self.client.get(self._url_auteur(self.renvoi))
        self.assertContains(reponse, "Voir aussi")
        self.assertContains(
            reponse,
            f'href="{self._url_auteur(self.hugo)}?next={self._url_auteur(self.renvoi)}"',
        )

    def test_site_web_non_http_reste_en_texte(self):
        self.hugo.web = "javascript:alert(1)"
        self.hugo.save(update_fields=["web"])
        reponse = self.client.get(self._url_auteur(self.hugo))
        self.assertNotContains(reponse, 'href="javascript:')
        self.assertContains(reponse, "javascript:alert(1)")

    def test_fiche_auteur_pagination_et_selecteur_taille_page(self):
        for identifiant in range(10, 35):
            notice = Notice.objects.create(
                legacy_notice_id=identifiant,
                titre=f"Notice liée {identifiant:03d}",
            )
            Responsabilite.objects.create(
                notice=notice, auteur=self.hugo, fonction="070", ordre=1
            )
        reponse = self.client.get(self._url_auteur(self.hugo))
        self.assertEqual(reponse.context["page"].paginator.per_page, 20)
        self.assertEqual(len(reponse.context["page"].object_list), 20)
        self.assertContains(reponse, "Notices 1 à 20 sur 27 notices")
        self.assertContains(reponse, "page=2")
        self.assertContains(reponse, 'name="par_page" value="50"')
        self.assertContains(
            reponse, 'action="/catalogue/auteurs/1/"'
        )

    def test_fiche_auteur_change_mode_et_taille_de_page(self):
        for identifiant in range(10, 35):
            notice = Notice.objects.create(
                legacy_notice_id=identifiant,
                titre=f"Notice liée {identifiant:03d}",
            )
            Responsabilite.objects.create(
                notice=notice, auteur=self.hugo, fonction="070", ordre=1
            )
        reponse = self.client.post(
            self._url_auteur(self.hugo),
            {"affichage": "cartes", "page": "2"},
        )
        self.assertRedirects(
            reponse,
            "/catalogue/auteurs/1/?page=2#resultats",
            fetch_redirect_response=False,
        )
        reponse = self.client.post(
            self._url_auteur(self.hugo),
            {"par_page": "50", "page": "2"},
        )
        self.assertRedirects(
            reponse,
            "/catalogue/auteurs/1/#resultats",
            fetch_redirect_response=False,
        )
        self.assertEqual(
            self.client.get(self._url_auteur(self.hugo)).context[
                "page"
            ].paginator.per_page,
            50,
        )

    def test_fiche_auteur_garde_le_retour_et_l_adapte(self):
        reponse = self.client.get(
            self._url_auteur(self.hugo), {"next": "/catalogue/?q=Hugo"}
        )
        self.assertContains(
            reponse, 'href="/catalogue/?q=Hugo"'
        )
        self.assertContains(reponse, "Retour au catalogue")
        reponse = self.client.get(
            self._url_auteur(self.hugo), {"next": "/catalogue/1/"}
        )
        self.assertContains(reponse, "Retour à la notice")

    def test_liens_auteurs_dans_resultats_et_notice(self):
        reponse = self.client.get("/catalogue/", {"q": "Misérables"})
        self.assertContains(
            reponse, 'href="/catalogue/auteurs/1/?next='
        )
        reponse = self.client.get("/catalogue/1/")
        self.assertContains(
            reponse, 'href="/catalogue/auteurs/1/?next=/catalogue/1/"'
        )

    def test_liens_auteurs_dans_tous_les_modes(self):
        for mode in ("tableau", "cartes", "compacte"):
            with self.subTest(mode=mode):
                self.client.post(
                    "/catalogue/",
                    {"affichage": mode, "q": "Misérables"},
                )
                reponse = self.client.get(
                    "/catalogue/", {"q": "Misérables"}
                )
                self.assertContains(
                    reponse, 'href="/catalogue/auteurs/1/?next='
                )
                self.assertContains(reponse, "Hugo, Victor")

    def test_retour_depuis_une_notice_vers_la_fiche_auteur(self):
        reponse = self.client.get(
            "/catalogue/1/", {"next": "/catalogue/auteurs/1/"}
        )
        self.assertContains(
            reponse, 'href="/catalogue/auteurs/1/"'
        )
        self.assertContains(reponse, "Retour à la fiche auteur")

    def test_fiche_auteur_respecte_les_droits(self):
        reponse = Client().get(self._url_auteur(self.hugo))
        self.assertRedirects(
            reponse,
            "/comptes/connexion/?next=/catalogue/auteurs/1/",
            fetch_redirect_response=False,
        )
        client_sans_acces = _client_connecte(
            username="sans-acces-auteur", acces=()
        )
        reponse = client_sans_acces.get(self._url_auteur(self.hugo))
        self.assertEqual(reponse.status_code, 403)

    def test_fiche_auteur_borne_le_nombre_de_requetes(self):
        # Premier appel : création éventuelle des préférences et échauffement.
        self.client.get(self._url_auteur(self.hugo))
        with CaptureQueriesContext(connection) as requetes:
            reponse = self.client.get(self._url_auteur(self.hugo))
        self.assertEqual(reponse.status_code, 200)
        self.assertLessEqual(len(requetes), 13)
