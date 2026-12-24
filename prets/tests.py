"""Tests des prêts : modèles, vues, droits, navigation et admin."""
import re
from datetime import date, timedelta
from html import unescape
from urllib.parse import parse_qs, urlparse

from django.contrib import admin as django_admin
from django.core.exceptions import ValidationError
from django.db import connection
from django.test import Client, TestCase
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from acces import registre
from acces.utilitaires_tests import donner_acces
from accounts.models import Compte
from adherents.models import Adherent, CategorieAdherent, StatutAdherent
from catalogue.models import Bulletin, Exemplaire, Notice, Site
from prets.admin import PretAdmin, PretArchiveAdmin
from prets.models import ParametresRetards, Pret, PretArchive
from prets.services import statistiques_retards


def _client(acces=("prets_consultation",), username="agent-prets", **extra):
    compte = Compte.objects.create_user(username=username, **extra)
    compte.force_password_change = False
    compte.save()
    if acces:
        donner_acces(compte, *acces)
    client = Client()
    client.force_login(compte)
    return client


class PretsVuesTest(TestCase):
    def setUp(self):
        self.maintenant = timezone.now()
        self.aujourdhui = timezone.localdate()
        self.site_a = Site.objects.create(legacy_idlocation=1, libelle="Site A")
        self.site_b = Site.objects.create(legacy_idlocation=2, libelle="Site B")
        self.categorie = CategorieAdherent.objects.create(
            legacy_id_categ_empr=1, libelle="Adulte"
        )
        self.statut = StatutAdherent.objects.create(
            legacy_idstatut=1, libelle="Actif", allow_loan=True
        )
        self.marie = Adherent.objects.create(
            legacy_empr_id=10,
            code_barres="CB10",
            nom="Dupont",
            prenom="Marie",
            adresse1="12 rue des Lilas",
            code_postal="59100",
            ville="Roubaix",
            mail="marie.dupont@example.test",
            tel1="0611223344",
            profession="Enseignante",
            date_naissance=date(1985, 5, 3),
            categorie=self.categorie,
            statut=self.statut,
            site=self.site_a,
        )
        self.paul = Adherent.objects.create(
            legacy_empr_id=11,
            code_barres="CB11",
            nom="Martin",
            prenom="Paul",
            statut=self.statut,
            site=self.site_b,
        )
        self.notice_roman = Notice.objects.create(
            legacy_notice_id=501, titre="Le roman secret"
        )
        self.notice_science = Notice.objects.create(
            legacy_notice_id=502, titre="Physique quantique"
        )
        self.bulletin = Bulletin.objects.create(
            legacy_bulletin_id=601,
            notice=self.notice_science,
            titre="Science et vie",
            numero="42",
        )
        self.ex_roman_a = Exemplaire.objects.create(
            legacy_expl_id=101,
            code_barres="EX101",
            notice=self.notice_roman,
            cote="ROM-A",
            site=self.site_a,
        )
        self.ex_science_b = Exemplaire.objects.create(
            legacy_expl_id=102,
            code_barres="EX102",
            notice=self.notice_science,
            cote="PHY-B",
            site=self.site_b,
        )
        self.ex_bulletin_a = Exemplaire.objects.create(
            legacy_expl_id=103,
            code_barres="EX103",
            bulletin=self.bulletin,
            cote="PER-C",
            site=self.site_a,
        )
        self.ex_roman_b = Exemplaire.objects.create(
            legacy_expl_id=104,
            code_barres="EX104",
            notice=self.notice_roman,
            cote="ROM-D",
            site=self.site_b,
        )
        self.ex_sans_echeance = Exemplaire.objects.create(
            legacy_expl_id=105,
            code_barres="EX105",
            notice=self.notice_roman,
            cote="BD-E",
            site=self.site_a,
        )
        self.pret_retard = Pret.objects.create(
            legacy_idexpl=101,
            legacy_idempr=10,
            adherent=self.marie,
            exemplaire=self.ex_roman_a,
            date_pret=self.maintenant - timedelta(days=20),
            date_retour_prevue=self.aujourdhui - timedelta(days=3),
            date_retour_initiale=self.aujourdhui - timedelta(days=3),
            nb_prolongations=1,
        )
        self.pret_futur = Pret.objects.create(
            legacy_idexpl=102,
            legacy_idempr=11,
            adherent=self.paul,
            exemplaire=self.ex_science_b,
            date_pret=self.maintenant - timedelta(days=1),
            date_retour_prevue=self.aujourdhui + timedelta(days=5),
        )
        self.pret_jour = Pret.objects.create(
            legacy_idexpl=103,
            legacy_idempr=10,
            adherent=self.marie,
            exemplaire=self.ex_bulletin_a,
            date_pret=self.maintenant - timedelta(days=10),
            date_retour_prevue=self.aujourdhui,
        )
        self.pret_sans_echeance = Pret.objects.create(
            legacy_idexpl=104,
            legacy_idempr=11,
            adherent=self.paul,
            exemplaire=self.ex_roman_b,
            date_pret=self.maintenant - timedelta(days=5),
            date_retour_prevue=None,
        )
        for numero in range(1, 23):
            debut = self.maintenant - timedelta(days=30 - numero)
            PretArchive.objects.create(
                legacy_arc_id=numero,
                date_debut=debut,
                date_fin=debut + timedelta(days=5),
                legacy_idempr=10,
                legacy_idexpl=101,
                legacy_idnotice=501,
                adherent=self.marie,
                exemplaire=self.ex_roman_a,
                notice=self.notice_roman,
                nb_prolongations=numero % 3,
            )
        self.client_autorise = _client()

    def _ids(self, reponse):
        return [
            pret.legacy_idexpl for pret in reponse.context["page"].object_list
        ]

    def test_page_declaree_dans_le_registre(self):
        for vue in (
            "prets:index",
            "prets:retards",
            "prets:adherent",
            "prets:historique",
        ):
            with self.subTest(vue=vue):
                page = registre.page_pour_vue(vue)
                self.assertEqual(page.cle, "prets_consultation")
                self.assertEqual(page.groupe, "Prêts")

    def test_anonyme_redirige_vers_la_connexion(self):
        for url in (
            "/prets/",
            "/prets/retards/",
            "/prets/adherents/10/",
            "/prets/adherents/10/historique/",
        ):
            with self.subTest(url=url):
                reponse = Client().get(url)
                self.assertEqual(reponse.status_code, 302)
                self.assertIn("/comptes/connexion/", reponse["Location"])

    def test_sans_permission_refuse(self):
        client = _client(acces=(), username="sans-droit-prets")
        for url in (
            "/prets/",
            "/prets/retards/",
            "/prets/adherents/10/",
            "/prets/adherents/10/historique/",
        ):
            with self.subTest(url=url):
                self.assertEqual(client.get(url).status_code, 403)

    def test_index_sans_recherche_liste_masquee(self):
        reponse = self.client_autorise.get("/prets/")
        self.assertEqual(reponse.status_code, 200)
        self.assertIsNone(reponse.context["page"])
        self.assertFalse(reponse.context["recherche_effectuee"])
        self.assertEqual(
            reponse.context["compteurs"], {"total": 4, "en_retard": 1, "taux_retard": 25.0}
        )
        self.assertContains(reponse, "Commencez par une recherche")
        self.assertContains(
            reponse,
            "Validez avec Entrée ou « Rechercher » pour afficher la liste "
            "des prêts en cours",
        )
        self.assertNotContains(reponse, 'aria-label="Liste des prêts en cours"')
        self.assertNotContains(reponse, "Le roman secret")
        self.assertNotContains(reponse, "EX101")
        self.assertNotContains(reponse, "tri=adherent")

        reponse = self.client_autorise.get("/prets/", {"q": ""})
        self.assertTrue(reponse.context["recherche_effectuee"])
        self.assertEqual(self._ids(reponse), [101, 103, 102, 104])
        self.assertNotContains(reponse, "Commencez par une recherche")
        liens = re.findall(
            r'href="([^"]*tri=adherent[^"]*)"', reponse.content.decode()
        )
        self.assertEqual(len(liens), 1)
        params = parse_qs(
            urlparse(unescape(liens[0])).query, keep_blank_values=True
        )
        self.assertIn("q", params)

    def test_index_liste_les_prets_en_cours_et_compteurs(self):
        reponse = self.client_autorise.get("/prets/", {"q": ""})
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.context["compteurs"], {"total": 4, "en_retard": 1, "taux_retard": 25.0})
        self.assertEqual(self._ids(reponse), [101, 103, 102, 104])
        self.assertContains(reponse, "Prêts en cours")
        self.assertContains(reponse, "Marie")
        self.assertContains(reponse, "Dupont")
        self.assertContains(reponse, "Le roman secret")
        self.assertContains(reponse, "ROM-A")
        self.assertContains(reponse, "EX101")
        self.assertContains(reponse, "En retard de 3 jours")
        self.assertContains(reponse, "À jour")
        self.assertContains(reponse, "Échéance inconnue")
        self.assertContains(reponse, "En retard de 1 jour", count=0)
        self.assertEqual(reponse.context["tri"], "echeance")
        self.assertEqual(reponse.context["sens"], "asc")
        self.assertContains(reponse, "Cliquez sur un en-tête de colonne")
        self.assertContains(reponse, 'aria-sort="ascending"', count=1)
        self.assertContains(reponse, "trier par ordre croissant")
        self.assertContains(reponse, '<th scope="col">Statut</th>')
        # Le bulletin est rattaché à sa notice (titre du périodique).
        self.assertContains(reponse, "Physique quantique")

    def test_taux_retard_affiche_dans_les_compteurs(self):
        reponse = self.client_autorise.get("/prets/")
        self.assertEqual(reponse.context["compteurs"]["taux_retard"], 25.0)
        self.assertContains(reponse, "Taux de retard")
        self.assertContains(reponse, "25 %")
        self.pret_jour.delete()
        reponse = self.client_autorise.get("/prets/")
        self.assertEqual(reponse.context["compteurs"]["taux_retard"], 33.3)
        self.assertContains(reponse, "33,3 %")

    def test_retards_sans_recherche_liste_masquee(self):
        reponse = self.client_autorise.get("/prets/retards/")
        self.assertEqual(reponse.status_code, 200)
        self.assertIsNone(reponse.context["page"])
        self.assertFalse(reponse.context["recherche_effectuee"])
        self.assertEqual(
            reponse.context["stats_retards"],
            {"nb_retards": 1, "nb_adherents": 1, "retard_max_jours": 3},
        )
        self.assertContains(reponse, "Commencez par une recherche")
        self.assertContains(reponse, "Validez avec Entrée ou « Rechercher »")
        self.assertNotContains(reponse, 'aria-label="Liste des prêts en retard"')
        self.assertNotContains(reponse, "En retard de 3 jours")
        self.assertNotContains(reponse, "EX101")
        self.assertNotContains(reponse, "tri=retard")

        reponse = self.client_autorise.get("/prets/retards/", {"q": ""})
        self.assertTrue(reponse.context["recherche_effectuee"])
        self.assertEqual(self._ids(reponse), [101])
        self.assertNotContains(reponse, "Commencez par une recherche")
        liens = re.findall(r'href="([^"]*tri=retard[^"]*)"', reponse.content.decode())
        self.assertEqual(len(liens), 1)
        params = parse_qs(
            urlparse(unescape(liens[0])).query, keep_blank_values=True
        )
        self.assertIn("q", params)

    def test_page_retards_ne_liste_que_les_echeances_depassees(self):
        reponse = self.client_autorise.get("/prets/retards/", {"q": ""})
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(self._ids(reponse), [101])
        self.assertEqual(reponse.context["compteurs"], {"total": 4, "en_retard": 1, "taux_retard": 25.0})
        self.assertEqual(
            reponse.context["stats_retards"],
            {"nb_retards": 1, "nb_adherents": 1, "retard_max_jours": 3},
        )
        self.assertTrue(reponse.context["mode_retard"])
        self.assertContains(reponse, "En retard de 3 jours")
        self.assertContains(reponse, "Prêts en retard")
        self.assertContains(reponse, "Adhérents concernés")
        self.assertContains(reponse, "Retard le plus long")
        self.assertContains(reponse, "Chiffres globaux")
        self.assertContains(reponse, 'aria-sort="ascending"', count=1)
        self.assertContains(reponse, "tri=retard")
        self.assertContains(reponse, "trier par ordre croissant")
        self.assertContains(reponse, 'aria-label="Liste des prêts en retard"')
        self.assertNotContains(reponse, "Physique quantique")
        self.assertNotContains(reponse, "Échéance inconnue")

    def test_statistiques_retards(self):
        self.assertEqual(
            statistiques_retards(),
            {"nb_retards": 1, "nb_adherents": 1, "retard_max_jours": 3},
        )
        for idexpl, jours in ((106, 10), (107, 5)):
            Pret.objects.create(
                legacy_idexpl=idexpl,
                legacy_idempr=11,
                adherent=self.paul,
                date_pret=self.maintenant - timedelta(days=20),
                date_retour_prevue=self.aujourdhui - timedelta(days=jours),
            )
        self.assertEqual(
            statistiques_retards(),
            {"nb_retards": 3, "nb_adherents": 2, "retard_max_jours": 10},
        )
        Pret.objects.filter(date_retour_prevue__lt=self.aujourdhui).delete()
        self.assertEqual(
            statistiques_retards(),
            {"nb_retards": 0, "nb_adherents": 0, "retard_max_jours": 0},
        )

    def test_statistiques_retards_par_site(self):
        exemplaire_b = Exemplaire.objects.create(
            legacy_expl_id=106,
            code_barres="EX106",
            notice=self.notice_science,
            cote="PHY-F",
            site=self.site_b,
        )
        Pret.objects.create(
            legacy_idexpl=106,
            legacy_idempr=11,
            adherent=self.paul,
            exemplaire=exemplaire_b,
            date_pret=self.maintenant - timedelta(days=15),
            date_retour_prevue=self.aujourdhui - timedelta(days=8),
        )
        # Un prêt sans exemplaire localisé n'est rattaché à aucun site.
        Pret.objects.create(
            legacy_idexpl=107,
            legacy_idempr=10,
            adherent=self.marie,
            date_pret=self.maintenant - timedelta(days=30),
            date_retour_prevue=self.aujourdhui - timedelta(days=20),
        )
        self.assertEqual(
            statistiques_retards(site_id=self.site_a.pk),
            {"nb_retards": 1, "nb_adherents": 1, "retard_max_jours": 3},
        )
        self.assertEqual(
            statistiques_retards(site_id=self.site_b.pk),
            {"nb_retards": 1, "nb_adherents": 1, "retard_max_jours": 8},
        )
        self.assertEqual(
            statistiques_retards(),
            {"nb_retards": 3, "nb_adherents": 2, "retard_max_jours": 20},
        )

    def _creer_retard_site_b(self):
        exemplaire_b = Exemplaire.objects.create(
            legacy_expl_id=106,
            code_barres="EX106",
            notice=self.notice_science,
            cote="PHY-F",
            site=self.site_b,
        )
        Pret.objects.create(
            legacy_idexpl=106,
            legacy_idempr=11,
            adherent=self.paul,
            exemplaire=exemplaire_b,
            date_pret=self.maintenant - timedelta(days=15),
            date_retour_prevue=self.aujourdhui - timedelta(days=8),
        )

    def test_retards_restreints_a_la_localisation_du_compte(self):
        self._creer_retard_site_b()
        client = _client(
            acces=("prets_consultation", "adherents_lecteurs"),
            username="agent-site-a",
            site=self.site_a,
        )
        reponse = client.get("/prets/retards/", {"q": ""})
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(self._ids(reponse), [101])
        self.assertEqual(reponse.context["site_filtre"], self.site_a.pk)
        self.assertEqual(reponse.context["site_impose"], self.site_a)
        self.assertEqual(reponse.context["nb_filtres_actifs"], 0)
        self.assertEqual(
            reponse.context["stats_retards"],
            {"nb_retards": 1, "nb_adherents": 1, "retard_max_jours": 3},
        )
        self.assertContains(reponse, "Localisation du compte")
        self.assertContains(reponse, f"Localisation : {self.site_a}")
        self.assertContains(reponse, "limités à cette localisation")
        self.assertNotContains(reponse, f'<option value="{self.site_b.pk}"')
        self.assertNotContains(reponse, "Physique quantique")

        # Une autre localisation ou une recherche ne contourne pas le filtre.
        reponse = client.get("/prets/retards/", {"site": self.site_b.pk})
        self.assertEqual(self._ids(reponse), [101])
        self.assertEqual(reponse.context["site_filtre"], self.site_a.pk)
        reponse = client.get("/prets/retards/", {"q": "Martin"})
        self.assertEqual(self._ids(reponse), [])
        self.assertEqual(
            reponse.context["stats_retards"],
            {"nb_retards": 0, "nb_adherents": 0, "retard_max_jours": 0},
        )
        self.assertContains(reponse, "Chiffres pour les critères actuels")
        self.assertEqual(reponse.context["widget_retards"]["nb_retards"], 1)

        # Le widget des autres pages du module est limité au site du compte.
        reponse = client.get("/prets/")
        self.assertEqual(reponse.context["widget_retards"]["nb_retards"], 1)
        self.assertContains(reponse, "Localisation du compte", count=2)
        self.assertNotContains(reponse, "Tous sites")
        reponse = client.get("/adherents/")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.context["widget_retards"]["nb_retards"], 1)
        self.assertContains(reponse, "Localisation du compte", count=2)

    def test_retards_tous_sites_sans_localisation_ou_superuser(self):
        self._creer_retard_site_b()
        client = _client(
            acces=("prets_consultation",), username="agent-sans-site"
        )
        reponse = client.get("/prets/retards/", {"q": ""})
        self.assertEqual(self._ids(reponse), [106, 101])
        self.assertIsNone(reponse.context["site_impose"])
        self.assertEqual(
            reponse.context["stats_retards"],
            {"nb_retards": 2, "nb_adherents": 2, "retard_max_jours": 8},
        )
        self.assertContains(reponse, "Chiffres globaux")
        self.assertContains(reponse, "Tous sites", count=2)
        self.assertContains(reponse, "Toutes les localisations")

        # Superadmin : les statistiques suivent la localisation choisie.
        reponse = client.get(
            "/prets/retards/", {"site": self.site_a.pk}
        )
        self.assertEqual(self._ids(reponse), [101])
        self.assertEqual(
            reponse.context["stats_retards"],
            {"nb_retards": 1, "nb_adherents": 1, "retard_max_jours": 3},
        )
        self.assertContains(reponse, "Chiffres pour les critères actuels")
        self.assertEqual(
            reponse.context["widget_retards"]["nb_retards"], 2
        )
        reponse = client.get("/prets/retards/", {"q": "Paul"})
        self.assertEqual(self._ids(reponse), [106])
        self.assertEqual(
            reponse.context["stats_retards"],
            {"nb_retards": 1, "nb_adherents": 1, "retard_max_jours": 8},
        )

        root = _client(
            acces=(),
            username="root-site-a",
            is_superuser=True,
            is_staff=True,
            site=self.site_a,
        )
        reponse = root.get("/prets/retards/", {"q": ""})
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(self._ids(reponse), [106, 101])
        self.assertIsNone(reponse.context["site_impose"])
        self.assertContains(reponse, "Chiffres globaux")
        self.assertContains(reponse, "Tous sites", count=2)
        reponse = root.get(
            "/prets/retards/", {"site": self.site_a.pk}
        )
        self.assertEqual(self._ids(reponse), [101])
        self.assertEqual(
            reponse.context["stats_retards"],
            {"nb_retards": 1, "nb_adherents": 1, "retard_max_jours": 3},
        )

    def test_widget_retards_visible_dans_circulation(self):
        attendu = {"nb_retards": 1, "nb_adherents": 1, "retard_max_jours": 3}
        reponse = self.client_autorise.get("/prets/")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.context["widget_retards"], attendu)
        self.assertContains(reponse, 'aria-label="Retards en cours"', count=2)
        self.assertContains(reponse, "Adhérents concernés")
        self.assertContains(reponse, "Retard le plus long")
        self.assertContains(reponse, "prêt en retard")
        self.assertContains(reponse, "3 jours")
        self.assertContains(reponse, "Tous sites", count=2)
        self.assertContains(reponse, "Voir les retards", count=2)
        self.assertContains(reponse, 'href="/prets/retards/"')

        client = _client(
            acces=("prets_consultation", "adherents_lecteurs"),
            username="agent-widget-circulation",
        )
        for url in ("/prets/retards/", "/adherents/", "/adherents/10/"):
            with self.subTest(url=url):
                reponse = client.get(url)
                self.assertEqual(reponse.status_code, 200)
                self.assertEqual(reponse.context["widget_retards"], attendu)
                if url == "/prets/retards/":
                    self.assertEqual(reponse.context["stats_retards"], attendu)
                self.assertContains(
                    reponse, 'aria-label="Retards en cours"', count=2
                )
                self.assertContains(reponse, "Voir les retards", count=2)

    def test_widget_retards_absent_sans_droit_prets(self):
        client = _client(
            acces=("adherents_lecteurs",),
            username="agent-widget-sans-prets",
        )
        with CaptureQueriesContext(connection) as requetes:
            reponse = client.get("/adherents/")
        self.assertEqual(reponse.status_code, 200)
        self.assertNotContains(reponse, 'aria-label="Retards en cours"')
        self.assertNotContains(reponse, 'href="/prets/retards/"')
        self.assertNotIn("widget_retards", reponse.context)
        self.assertFalse(
            any("prets_pret" in requete["sql"].lower() for requete in requetes)
        )

    def test_widget_retards_absent_hors_circulation(self):
        client = _client(
            acces=("prets_consultation", "catalogue_notices"),
            username="agent-widget-catalogue",
        )
        with CaptureQueriesContext(connection) as requetes:
            reponse = client.get("/catalogue/")
        self.assertEqual(reponse.status_code, 200)
        self.assertNotContains(reponse, 'aria-label="Retards en cours"')
        self.assertNotContains(reponse, 'href="/prets/retards/"')
        self.assertNotIn("widget_retards", reponse.context)
        self.assertFalse(
            any("prets_pret" in requete["sql"].lower() for requete in requetes)
        )

    def test_filtres_statut_et_site(self):
        reponse = self.client_autorise.get("/prets/", {"statut": "en_retard"})
        self.assertEqual(self._ids(reponse), [101])
        reponse = self.client_autorise.get("/prets/", {"statut": "a_jour"})
        self.assertEqual(self._ids(reponse), [103, 102, 104])
        reponse = self.client_autorise.get(
            "/prets/", {"site": self.site_b.pk}
        )
        self.assertEqual(self._ids(reponse), [102, 104])
        self.assertEqual(reponse.context["nb_filtres_actifs"], 1)
        reponse = self.client_autorise.get(
            "/prets/", {"statut": "invalide", "site": "99999"}
        )
        self.assertEqual(self._ids(reponse), [101, 103, 102, 104])
        self.assertEqual(reponse.context["nb_filtres_actifs"], 0)
        reponse = self.client_autorise.get(
            "/prets/retards/", {"site": self.site_b.pk}
        )
        self.assertEqual(self._ids(reponse), [])
        self.assertContains(reponse, "Aucun prêt ne correspond à ces critères")

    def test_recherche_multi_mots(self):
        cas = {
            "Dupont": [101, 103],
            "Dupont roman": [101],
            "Physique": [103, 102],
            "PHY-B": [102],
            "EX103": [103],
            "PER-C": [103],
            "Science": [103],
            "CB11": [102, 104],
            "Martin": [102, 104],
        }
        for q, attendus in cas.items():
            with self.subTest(q=q):
                reponse = self.client_autorise.get("/prets/", {"q": q})
                self.assertEqual(self._ids(reponse), attendus)
        reponse = self.client_autorise.get("/prets/", {"q": "Introuvable"})
        self.assertEqual(self._ids(reponse), [])
        self.assertContains(reponse, "Aucun prêt ne correspond à ces critères")

    def test_tris(self):
        reponse = self.client_autorise.get("/prets/", {"tri": "adherent"})
        self.assertEqual(self._ids(reponse), [101, 103, 102, 104])
        reponse = self.client_autorise.get(
            "/prets/", {"tri": "adherent", "sens": "desc"}
        )
        self.assertEqual(self._ids(reponse), [104, 102, 103, 101])
        reponse = self.client_autorise.get("/prets/", {"tri": "date_pret"})
        self.assertEqual(reponse.context["sens"], "desc")
        self.assertEqual(self._ids(reponse), [102, 104, 103, 101])
        reponse = self.client_autorise.get(
            "/prets/", {"tri": "date_pret", "sens": "asc"}
        )
        self.assertEqual(self._ids(reponse), [101, 103, 104, 102])
        reponse = self.client_autorise.get("/prets/", {"tri": "titre"})
        self.assertEqual(self._ids(reponse), [101, 104, 102, 103])
        reponse = self.client_autorise.get(
            "/prets/", {"tri": "titre", "sens": "desc"}
        )
        self.assertEqual(self._ids(reponse), [103, 102, 104, 101])
        reponse = self.client_autorise.get("/prets/", {"tri": "exemplaire"})
        self.assertEqual(self._ids(reponse), [103, 102, 101, 104])
        reponse = self.client_autorise.get(
            "/prets/", {"tri": "exemplaire", "sens": "desc"}
        )
        self.assertEqual(self._ids(reponse), [104, 101, 102, 103])
        reponse = self.client_autorise.get(
            "/prets/", {"tri": "echeance", "sens": "desc"}
        )
        self.assertEqual(self._ids(reponse), [102, 103, 101, 104])
        reponse = self.client_autorise.get("/prets/", {"tri": "inconnu"})
        self.assertEqual(reponse.context["tri"], "echeance")
        self.assertEqual(reponse.context["sens"], "asc")
        self.assertEqual(self._ids(reponse), [101, 103, 102, 104])
        reponse = self.client_autorise.get(
            "/prets/", {"tri": "adherent", "sens": "invalide"}
        )
        self.assertEqual(reponse.context["sens"], "asc")

    def test_tri_retard_croissant_decroissant(self):
        for idexpl, jours in ((106, 1), (107, 10)):
            Pret.objects.create(
                legacy_idexpl=idexpl,
                legacy_idempr=11,
                adherent=self.paul,
                date_pret=self.maintenant - timedelta(days=20),
                date_retour_prevue=self.aujourdhui - timedelta(days=jours),
            )
        reponse = self.client_autorise.get(
            "/prets/retards/", {"tri": "retard", "sens": "asc"}
        )
        self.assertEqual(self._ids(reponse), [106, 101, 107])
        self.assertEqual(reponse.context["tri"], "retard")
        self.assertEqual(reponse.context["sens"], "asc")
        self.assertContains(reponse, 'aria-sort="ascending"', count=1)
        reponse = self.client_autorise.get(
            "/prets/retards/", {"tri": "retard", "sens": "desc"}
        )
        self.assertEqual(self._ids(reponse), [107, 101, 106])
        self.assertContains(reponse, 'aria-sort="descending"', count=1)

    def test_entetes_triables_et_liens(self):
        reponse = self.client_autorise.get(
            "/prets/",
            {"q": "Martin", "site": self.site_b.pk, "tri": "adherent", "sens": "asc"},
        )
        self.assertEqual(reponse.status_code, 200)
        html = reponse.content.decode()
        liens = [
            unescape(href)
            for href in re.findall(r'href="([^"]*tri=adherent[^"]*)"', html)
        ]
        self.assertTrue(liens)
        lien = urlparse(liens[0])
        params = parse_qs(lien.query)
        self.assertEqual(params["q"], ["Martin"])
        self.assertEqual(params["site"], [str(self.site_b.pk)])
        self.assertEqual(params["tri"], ["adherent"])
        self.assertEqual(params["sens"], ["desc"])
        self.assertNotIn("page", params)
        self.assertEqual(len(liens), 1)
        self.assertContains(reponse, 'aria-sort="ascending"', count=1)
        self.assertContains(reponse, 'aria-sort="none"', count=4)
        self.assertContains(reponse, "trié par ordre croissant")
        reponse = self.client_autorise.get(
            "/prets/retards/", {"tri": "retard", "sens": "desc"}
        )
        html = reponse.content.decode()
        liens = [
            unescape(href)
            for href in re.findall(r'href="([^"]*tri=retard[^"]*)"', html)
        ]
        self.assertEqual(len(liens), 1)
        params = parse_qs(urlparse(liens[0]).query)
        self.assertEqual(params["sens"], ["asc"])
        self.assertContains(reponse, 'aria-sort="descending"', count=1)
        self.assertContains(reponse, 'aria-sort="none"', count=5)
        # Les en-têtes ne sont pas triables sur l'historique d'un adhérent.
        reponse = self.client_autorise.get("/prets/adherents/10/")
        self.assertNotContains(reponse, "tri=adherent")
        self.assertNotContains(reponse, 'aria-sort=')

    def test_pagination(self):
        for index in range(20):
            exemplaire = Exemplaire.objects.create(
                legacy_expl_id=200 + index,
                code_barres=f"EX{200 + index}",
                notice=self.notice_roman,
                site=self.site_a,
            )
            Pret.objects.create(
                legacy_idexpl=200 + index,
                legacy_idempr=10,
                adherent=self.marie,
                exemplaire=exemplaire,
                date_pret=self.maintenant,
                date_retour_prevue=self.aujourdhui + timedelta(days=30),
            )
        reponse = self.client_autorise.get("/prets/", {"q": ""})
        self.assertEqual(len(reponse.context["page"].object_list), 20)
        self.assertTrue(reponse.context["page"].has_next())
        reponse = self.client_autorise.get("/prets/", {"q": "", "page": 2})
        self.assertEqual(len(reponse.context["page"].object_list), 4)
        self.assertFalse(reponse.context["page"].has_next())

    def test_aucun_n_plus_un_sur_la_liste(self):
        with CaptureQueriesContext(connection) as premieres:
            self.client_autorise.get("/prets/", {"q": ""})
        for index in range(3):
            exemplaire = Exemplaire.objects.create(
                legacy_expl_id=300 + index,
                code_barres=f"EX{300 + index}",
                notice=self.notice_roman,
                site=self.site_a,
            )
            Pret.objects.create(
                legacy_idexpl=300 + index,
                legacy_idempr=10,
                adherent=self.marie,
                exemplaire=exemplaire,
                date_pret=self.maintenant,
                date_retour_prevue=self.aujourdhui + timedelta(days=2),
            )
        with CaptureQueriesContext(connection) as secondes:
            self.client_autorise.get("/prets/", {"q": ""})
        self.assertLessEqual(len(secondes), len(premieres) + 1)

    def test_modele_retard_et_duree(self):
        self.assertTrue(self.pret_retard.est_en_retard)
        self.assertEqual(self.pret_retard.jours_retard, 3)
        self.assertFalse(self.pret_jour.est_en_retard)
        self.assertEqual(self.pret_jour.jours_retard, 0)
        self.assertFalse(self.pret_futur.est_en_retard)
        self.assertFalse(self.pret_sans_echeance.est_en_retard)
        self.assertEqual(self.pret_sans_echeance.jours_retard, 0)
        archive = PretArchive.objects.get(legacy_arc_id=1)
        self.assertEqual(archive.duree_jours, 5)
        archive.date_fin = None
        self.assertIsNone(archive.duree_jours)

    def test_page_adherent_sans_droit_adherents(self):
        reponse = self.client_autorise.get("/prets/adherents/10/")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.context["nb_prets_en_cours"], 2)
        self.assertEqual(reponse.context["nb_retards_en_cours"], 1)
        self.assertEqual(reponse.context["nb_historique"], 22)
        self.assertFalse(reponse.context["peut_voir_fiche"])
        self.assertEqual(
            [pret.legacy_idexpl for pret in reponse.context["prets_en_cours"]],
            [101, 103],
        )
        self.assertEqual(
            reponse.context["page"].object_list[0].legacy_arc_id, 22
        )
        self.assertEqual(len(reponse.context["page"].object_list), 20)
        self.assertContains(reponse, "Marie Dupont")
        self.assertContains(reponse, "CB10")
        self.assertContains(reponse, "Adulte")
        self.assertContains(reponse, "Site A")
        self.assertContains(reponse, "Retour aux prêts en cours")
        self.assertNotContains(reponse, 'href="/adherents/10/"')
        self.assertNotContains(reponse, "Voir la fiche adhérent")
        for donnee in (
            "12 rue des Lilas",
            "59100",
            "Roubaix",
            "marie.dupont@example.test",
            "0611223344",
            "Enseignante",
            "03/05/1985",
        ):
            with self.subTest(donnee=donnee):
                self.assertNotContains(reponse, donnee)

        reponse = self.client_autorise.get(
            "/prets/adherents/10/", {"page": 2}
        )
        self.assertEqual(len(reponse.context["page"].object_list), 2)
        self.assertFalse(reponse.context["page"].has_next())

    def test_page_adherent_historique_en_cartes_enrichies(self):
        reponse = self.client_autorise.get("/prets/adherents/10/")
        self.assertContains(reponse, "Cote")
        self.assertContains(reponse, "Localisation")
        self.assertContains(reponse, "ROM-A")
        self.assertContains(reponse, "Site A")
        self.assertContains(reponse, "EX101")
        self.assertContains(reponse, "5 jours")
        self.assertContains(reponse, "1 prolongation")
        self.assertContains(
            reponse,
            'aria-label="Historique des prêts de Marie Dupont, '
            'du plus récent au plus ancien"',
        )

    def test_page_adherent_avec_droit_adherents(self):
        client = _client(
            acces=("prets_consultation", "adherents_lecteurs"),
            username="agent-prets-adherents",
        )
        reponse = client.get("/prets/adherents/10/")
        self.assertEqual(reponse.status_code, 200)
        self.assertTrue(reponse.context["peut_voir_fiche"])
        self.assertContains(reponse, "Retour à la fiche adhérent")
        self.assertContains(reponse, 'href="/adherents/10/"')

    def test_page_adherent_inconnu(self):
        self.assertEqual(
            self.client_autorise.get("/prets/adherents/999/").status_code, 404
        )

    def test_page_historique_adherent_paginee_et_triee(self):
        reponse = self.client_autorise.get("/prets/adherents/10/historique/")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.context["nb_historique"], 22)
        page = reponse.context["page"]
        archives = list(page.object_list)
        self.assertEqual(len(archives), 20)
        self.assertEqual(archives[0].legacy_arc_id, 22)
        self.assertEqual(archives[-1].legacy_arc_id, 3)
        self.assertContains(reponse, "Historique des prêts")
        self.assertContains(reponse, "22 prêts archivés")
        self.assertContains(reponse, "Page 1 sur 2")
        self.assertContains(
            reponse,
            'aria-label="Historique des prêts de Marie Dupont, '
            'du plus récent au plus ancien"',
        )
        self.assertContains(reponse, "Retour aux prêts en cours")
        self.assertNotContains(reponse, 'href="/adherents/10/"')
        self.assertNotContains(reponse, "Voir la fiche adhérent")

        reponse = self.client_autorise.get(
            "/prets/adherents/10/historique/", {"page": 2}
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(len(reponse.context["page"].object_list), 2)
        self.assertEqual(
            [pret.legacy_arc_id for pret in reponse.context["page"].object_list],
            [2, 1],
        )
        self.assertFalse(reponse.context["page"].has_next())

    def test_page_historique_adherent_avec_droit_adherents(self):
        client = _client(
            acces=("prets_consultation", "adherents_lecteurs"),
            username="agent-historique-adherents",
        )
        reponse = client.get("/prets/adherents/10/historique/")
        self.assertEqual(reponse.status_code, 200)
        self.assertTrue(reponse.context["peut_voir_fiche"])
        self.assertContains(reponse, "Retour à la fiche adhérent")
        self.assertContains(reponse, "Voir la fiche adhérent")
        self.assertContains(reponse, 'href="/adherents/10/"')
        for donnee in (
            "12 rue des Lilas",
            "59100",
            "Roubaix",
            "marie.dupont@example.test",
            "0611223344",
        ):
            with self.subTest(donnee=donnee):
                self.assertNotContains(reponse, donnee)

    def test_page_historique_adherent_sans_archive(self):
        self.client_autorise.get("/prets/adherents/10/historique/")
        PretArchive.objects.filter(adherent=self.marie).delete()
        reponse = self.client_autorise.get("/prets/adherents/10/historique/")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Aucun prêt archivé pour cet adhérent.")
        self.assertNotContains(reponse, "Pagination")

    def test_page_historique_adherent_requetes_constantes(self):
        self.client_autorise.get("/prets/adherents/10/historique/")
        with CaptureQueriesContext(connection) as requetes_page_1:
            reponse = self.client_autorise.get(
                "/prets/adherents/10/historique/"
            )
        self.assertEqual(reponse.status_code, 200)
        for numero in range(23, 43):
            debut = self.maintenant - timedelta(days=60 - numero)
            PretArchive.objects.create(
                legacy_arc_id=numero,
                date_debut=debut,
                date_fin=debut + timedelta(days=5),
                legacy_idempr=10,
                legacy_idexpl=101,
                legacy_idnotice=501,
                adherent=self.marie,
                exemplaire=self.ex_roman_a,
                notice=self.notice_roman,
            )
        with CaptureQueriesContext(connection) as requetes_plus:
            reponse = self.client_autorise.get(
                "/prets/adherents/10/historique/"
            )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.context["nb_historique"], 42)
        self.assertEqual(len(requetes_page_1), len(requetes_plus))

    def test_page_historique_adherent_inconnu(self):
        self.assertEqual(
            self.client_autorise.get(
                "/prets/adherents/999/historique/"
            ).status_code,
            404,
        )

    def test_documents_inconnus_et_exemplaire_inconnu(self):
        PretArchive.objects.create(
            legacy_arc_id=500,
            date_debut=self.maintenant,
            date_fin=self.maintenant + timedelta(days=1),
            legacy_idempr=10,
            legacy_idexpl=888,
            legacy_idnotice=9999,
            adherent=self.marie,
        )
        reponse = self.client_autorise.get("/prets/adherents/10/")
        self.assertContains(reponse, "Document inconnu")
        self.assertContains(reponse, "Exemplaire inconnu")
        self.assertContains(reponse, "PMB 888")

    def test_lien_notice_seulement_avec_droit_catalogue(self):
        reponse = self.client_autorise.get("/prets/", {"q": ""})
        self.assertNotContains(reponse, 'href="/catalogue/501/')
        client = _client(
            acces=("prets_consultation", "catalogue_notices"),
            username="agent-prets-catalogue",
        )
        reponse = client.get("/prets/", {"q": ""})
        self.assertContains(reponse, 'href="/catalogue/501/?next=')
        self.assertContains(reponse, 'href="/catalogue/502/?next=')

    def test_pages_vides(self):
        Pret.objects.all().delete()
        reponse = self.client_autorise.get("/prets/")
        self.assertIsNone(reponse.context["page"])
        self.assertContains(reponse, "Commencez par une recherche")
        self.assertEqual(
            reponse.context["compteurs"],
            {"total": 0, "en_retard": 0, "taux_retard": 0.0},
        )
        self.assertContains(reponse, "0 %")
        self.assertEqual(
            reponse.context["widget_retards"],
            {"nb_retards": 0, "nb_adherents": 0, "retard_max_jours": 0},
        )
        self.assertIsNone(reponse.context["stats_retards"])
        self.assertContains(reponse, "Aucun prêt en retard")
        self.assertContains(reponse, "Tous les prêts en cours sont dans les délais.")
        reponse = self.client_autorise.get("/prets/", {"q": ""})
        self.assertEqual(list(reponse.context["page"].object_list), [])
        self.assertContains(reponse, "Aucun prêt en cours")
        reponse = self.client_autorise.get("/prets/retards/")
        self.assertEqual(
            reponse.context["stats_retards"],
            {"nb_retards": 0, "nb_adherents": 0, "retard_max_jours": 0},
        )
        self.assertIsNone(reponse.context["page"])
        self.assertContains(reponse, "Commencez par une recherche")
        reponse = self.client_autorise.get("/prets/retards/", {"q": ""})
        self.assertEqual(list(reponse.context["page"].object_list), [])
        self.assertContains(reponse, "Aucun prêt en retard")

    def test_navigation_avec_prets_seul(self):
        reponse = self.client_autorise.get("/prets/")
        navigation = reponse.context["navigation"]
        self.assertEqual(navigation["module_actif"], "circulation")
        modules = {module["id"]: module for module in navigation["modules"]}
        self.assertEqual(modules["circulation"]["url"], "/prets/")
        groupe = navigation["sidebar_groupes"][0]
        self.assertEqual(groupe["titre"], "Prêt")
        self.assertEqual(
            [lien["label"] for lien in groupe["liens"]],
            ["Prêts en cours", "Retards"],
        )
        self.assertTrue(groupe["liens"][0]["actif"])
        self.assertFalse(groupe["liens"][1]["actif"])
        self.assertContains(reponse, 'href="/prets/retards/"')
        self.assertNotContains(reponse, 'href="/adherents/"')

        navigation = self.client_autorise.get("/prets/retards/").context["navigation"]
        groupe = navigation["sidebar_groupes"][0]
        self.assertFalse(groupe["liens"][0]["actif"])
        self.assertTrue(groupe["liens"][1]["actif"])

        navigation = (
            self.client_autorise.get("/prets/adherents/10/").context["navigation"]
        )
        groupe = navigation["sidebar_groupes"][0]
        self.assertTrue(groupe["liens"][0]["actif"])

    def test_navigation_avec_adherents_et_prets(self):
        client = _client(
            acces=("prets_consultation", "adherents_lecteurs"),
            username="agent-navigation",
        )
        reponse = client.get("/adherents/")
        navigation = reponse.context["navigation"]
        modules = {module["id"]: module for module in navigation["modules"]}
        self.assertEqual(modules["circulation"]["url"], "/adherents/")
        groupe = navigation["sidebar_groupes"][0]
        self.assertEqual(
            [lien["label"] for lien in groupe["liens"]],
            [
                "Recherche emprunteur",
                "Prêts en cours",
                "Retards",
                "Médiathèques",
            ],
        )
        reponse = client.get("/prets/")
        self.assertEqual(reponse.context["navigation"]["module_actif"], "circulation")
        self.assertTrue(
            reponse.context["navigation"]["sidebar_groupes"][0]["liens"][1]["actif"]
        )


class PretsAdminTest(TestCase):
    def test_admin_en_lecture_seule(self):
        for modele, classe in ((Pret, PretAdmin), (PretArchive, PretArchiveAdmin)):
            with self.subTest(modele=modele.__name__):
                self.assertIs(django_admin.site._registry[modele].__class__, classe)
                modele_admin = classe(modele, django_admin.site)
                self.assertFalse(modele_admin.has_add_permission(None))
                self.assertFalse(modele_admin.has_change_permission(None))
                self.assertFalse(modele_admin.has_delete_permission(None))


class ParametresRetardsTest(TestCase):
    def test_valeurs_par_defaut_et_couleur_pour(self):
        parametres = ParametresRetards.charger()
        self.assertEqual(parametres.seuil_niveau_2, 15)
        self.assertEqual(parametres.seuil_niveau_3, 30)
        self.assertEqual(parametres.couleur_niveau_1, "jaune")
        self.assertEqual(parametres.couleur_niveau_2, "orange")
        self.assertEqual(parametres.couleur_niveau_3, "rouge")
        self.assertTrue(parametres.code_couleur_actif)
        self.assertTrue(parametres.afficher_legende)
        for jours, attendu in (
            (1, "jaune"),
            (14, "jaune"),
            (15, "orange"),
            (29, "orange"),
            (30, "rouge"),
            (365, "rouge"),
        ):
            with self.subTest(jours=jours):
                self.assertEqual(parametres.couleur_pour(jours), attendu)
        parametres.code_couleur_actif = False
        self.assertEqual(parametres.couleur_pour(40), "rouge")

    def test_seuils_et_couleurs_personnalises(self):
        parametres = ParametresRetards.charger()
        parametres.seuil_niveau_2 = 10
        parametres.seuil_niveau_3 = 20
        parametres.couleur_niveau_1 = "violet"
        parametres.couleur_niveau_2 = "rose"
        parametres.couleur_niveau_3 = "jaune"
        parametres.save()
        for jours, attendu in (
            (9, "violet"),
            (10, "rose"),
            (19, "rose"),
            (20, "jaune"),
        ):
            with self.subTest(jours=jours):
                self.assertEqual(parametres.couleur_pour(jours), attendu)

    def test_seuils_incoherents_refuses_par_le_modele(self):
        parametres = ParametresRetards.charger()
        parametres.seuil_niveau_2 = 30
        parametres.seuil_niveau_3 = 30
        with self.assertRaises(ValidationError):
            parametres.full_clean()


class AffichageCouleursRetardsTest(TestCase):
    def setUp(self):
        self.maintenant = timezone.now()
        self.aujourdhui = timezone.localdate()
        for index, jours in enumerate((3, 20, 40), start=101):
            Pret.objects.create(
                legacy_idexpl=index,
                legacy_idempr=10,
                date_pret=self.maintenant - timedelta(days=jours + 5),
                date_retour_prevue=self.aujourdhui - timedelta(days=jours),
            )
        self.client_autorise = _client()

    def test_badges_et_legende_par_defaut(self):
        reponse = self.client_autorise.get("/prets/retards/", {"q": ""})
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Code couleur des retards")
        self.assertContains(reponse, "1 à 14 jours")
        self.assertContains(reponse, "15 à 29 jours")
        self.assertContains(reponse, "30 jours et plus")
        self.assertContains(reponse, "En retard de 3 jours")
        self.assertContains(reponse, "En retard de 20 jours")
        self.assertContains(reponse, "En retard de 40 jours")
        self.assertContains(reponse, 'data-couleur="jaune"', count=2)
        self.assertContains(reponse, 'data-couleur="orange"', count=2)
        self.assertContains(reponse, 'data-couleur="rouge"', count=2)

    def test_couleurs_personnalisees_et_legende(self):
        parametres = ParametresRetards.charger()
        parametres.seuil_niveau_2 = 10
        parametres.seuil_niveau_3 = 20
        parametres.couleur_niveau_1 = "violet"
        parametres.couleur_niveau_2 = "rose"
        parametres.couleur_niveau_3 = "jaune"
        parametres.save()
        Pret.objects.create(
            legacy_idexpl=104,
            legacy_idempr=10,
            date_pret=self.maintenant - timedelta(days=20),
            date_retour_prevue=self.aujourdhui - timedelta(days=15),
        )
        reponse = self.client_autorise.get("/prets/retards/", {"q": ""})
        self.assertContains(reponse, "1 à 9 jours")
        self.assertContains(reponse, "10 à 19 jours")
        self.assertContains(reponse, "20 jours et plus")
        self.assertContains(reponse, "En retard de 15 jours")
        self.assertContains(reponse, 'data-couleur="violet"', count=2)
        self.assertContains(reponse, 'data-couleur="rose"', count=2)
        self.assertContains(reponse, 'data-couleur="jaune"', count=3)

    def test_code_couleur_desactive(self):
        parametres = ParametresRetards.charger()
        parametres.code_couleur_actif = False
        parametres.save()
        reponse = self.client_autorise.get("/prets/retards/", {"q": ""})
        self.assertNotContains(reponse, "Code couleur des retards")
        self.assertContains(reponse, 'data-couleur="rouge"', count=3)
        self.assertNotContains(reponse, 'data-couleur="jaune"')
        self.assertNotContains(reponse, 'data-couleur="orange"')

    def test_legende_masquee_sans_desactiver_les_couleurs(self):
        parametres = ParametresRetards.charger()
        parametres.afficher_legende = False
        parametres.save()
        reponse = self.client_autorise.get("/prets/retards/", {"q": ""})
        self.assertNotContains(reponse, "Code couleur des retards")
        self.assertContains(reponse, 'data-couleur="jaune"', count=1)
        self.assertContains(reponse, 'data-couleur="orange"', count=1)
        self.assertContains(reponse, 'data-couleur="rouge"', count=1)


class AdministrationParametresRetardsTest(TestCase):
    URL = "/administration/retards/"

    def setUp(self):
        self.root = _client(
            acces=(),
            username="root-retards",
            is_superuser=True,
            is_staff=True,
        )
        self.parametres = ParametresRetards.charger()

    def _donnees(self, **surcharges):
        donnees = {
            "seuil_niveau_2": 10,
            "seuil_niveau_3": 20,
            "couleur_niveau_1": "violet",
            "couleur_niveau_2": "rose",
            "couleur_niveau_3": "jaune",
        }
        donnees.update(surcharges)
        return donnees

    def test_acces_reserve_aux_superusers(self):
        reponse = Client().get(self.URL)
        self.assertEqual(reponse.status_code, 302)
        self.assertIn("/comptes/connexion/", reponse["Location"])
        staff = _client(acces=(), username="staff-retards", is_staff=True)
        self.assertEqual(staff.get(self.URL).status_code, 403)
        self.assertEqual(staff.post(self.URL, self._donnees()).status_code, 403)
        self.assertEqual(self.root.get(self.URL).status_code, 200)

    def test_page_exclue_des_pages_accordables(self):
        self.assertIsNone(registre.page_pour_vue("prets_admin:parametres"))

    def test_formulaire_et_enregistrement(self):
        reponse = self.root.get(self.URL)
        self.assertContains(reponse, "Paramètres des retards")
        self.assertContains(reponse, "Aperçu des niveaux")
        self.assertContains(reponse, "1 à 14 jours")
        self.assertContains(reponse, 'name="seuil_niveau_2"')
        self.assertContains(reponse, 'name="seuil_niveau_3"')
        self.assertContains(reponse, 'name="couleur_niveau_1"')
        self.assertContains(reponse, 'name="couleur_niveau_2"')
        self.assertContains(reponse, 'name="couleur_niveau_3"')
        self.assertContains(reponse, 'name="code_couleur_actif"')
        self.assertContains(reponse, 'name="afficher_legende"')
        self.assertContains(reponse, "Violet")
        self.assertContains(reponse, "Gris")

        reponse = self.root.post(
            self.URL,
            self._donnees(code_couleur_actif="on", afficher_legende="on"),
            follow=True,
        )
        self.assertRedirects(reponse, self.URL)
        self.assertContains(reponse, "Paramètres des retards enregistrés.")
        self.parametres.refresh_from_db()
        self.assertTrue(self.parametres.code_couleur_actif)
        self.assertTrue(self.parametres.afficher_legende)
        self.assertEqual(self.parametres.seuil_niveau_2, 10)
        self.assertEqual(self.parametres.seuil_niveau_3, 20)
        self.assertEqual(self.parametres.couleur_niveau_1, "violet")
        self.assertEqual(self.parametres.couleur_niveau_2, "rose")
        self.assertEqual(self.parametres.couleur_niveau_3, "jaune")
        self.assertContains(reponse, "1 à 9 jours")
        self.assertContains(reponse, "20 jours et plus")

    def test_desactivation_des_options(self):
        reponse = self.root.post(
            self.URL, self._donnees(), follow=True
        )
        self.assertRedirects(reponse, self.URL)
        self.parametres.refresh_from_db()
        self.assertFalse(self.parametres.code_couleur_actif)
        self.assertFalse(self.parametres.afficher_legende)

    def test_seuils_invalides_conservent_les_valeurs(self):
        reponse = self.root.post(
            self.URL,
            self._donnees(seuil_niveau_2=20, seuil_niveau_3=20),
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertIn("seuil_niveau_3", reponse.context["form"].errors)
        self.assertContains(
            reponse,
            "Le seuil du niveau 3 doit être strictement supérieur au seuil du niveau 2.",
        )
        self.parametres.refresh_from_db()
        self.assertEqual(self.parametres.seuil_niveau_2, 15)
        self.assertEqual(self.parametres.seuil_niveau_3, 30)
        self.assertEqual(self.parametres.couleur_niveau_1, "jaune")

        reponse = self.root.post(
            self.URL, self._donnees(seuil_niveau_2=1)
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertIn("seuil_niveau_2", reponse.context["form"].errors)
        self.parametres.refresh_from_db()
        self.assertEqual(self.parametres.seuil_niveau_2, 15)

    def test_navigation_et_carte_du_tableau_de_bord(self):
        reponse = self.root.get("/administration/")
        self.assertContains(reponse, 'href="/administration/retards/"')
        self.assertContains(reponse, "Paramètres des retards")
        reponse = self.root.get(self.URL)
        navigation = reponse.context["navigation"]
        self.assertEqual(navigation["module_actif"], "administration")
        lien = next(
            lien
            for groupe in navigation["sidebar_groupes"]
            for lien in groupe["liens"]
            if lien["url"] == self.URL
        )
        self.assertTrue(lien["actif"])
