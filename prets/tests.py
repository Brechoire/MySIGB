"""Tests des prêts : modèles, vues, droits, navigation et admin."""
import re
from datetime import date, timedelta
from html import unescape
from urllib.parse import parse_qs, urlparse

from django.contrib import admin as django_admin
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
from prets.models import Pret, PretArchive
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
        for vue in ("prets:index", "prets:retards", "prets:adherent"):
            with self.subTest(vue=vue):
                page = registre.page_pour_vue(vue)
                self.assertEqual(page.cle, "prets_consultation")
                self.assertEqual(page.groupe, "Prêts")

    def test_anonyme_redirige_vers_la_connexion(self):
        for url in (
            "/prets/",
            "/prets/retards/",
            "/prets/adherents/10/",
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
        ):
            with self.subTest(url=url):
                self.assertEqual(client.get(url).status_code, 403)

    def test_index_liste_les_prets_en_cours_et_compteurs(self):
        reponse = self.client_autorise.get("/prets/")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.context["compteurs"], {"total": 4, "en_retard": 1})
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

    def test_page_retards_ne_liste_que_les_echeances_depassees(self):
        reponse = self.client_autorise.get("/prets/retards/")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(self._ids(reponse), [101])
        self.assertEqual(reponse.context["compteurs"], {"total": 4, "en_retard": 1})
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
        reponse = client.get("/prets/retards/")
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
        reponse = client.get("/prets/retards/")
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
        reponse = root.get("/prets/retards/")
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
        reponse = self.client_autorise.get("/prets/")
        self.assertEqual(len(reponse.context["page"].object_list), 20)
        self.assertTrue(reponse.context["page"].has_next())
        reponse = self.client_autorise.get("/prets/", {"page": 2})
        self.assertEqual(len(reponse.context["page"].object_list), 4)
        self.assertFalse(reponse.context["page"].has_next())

    def test_aucun_n_plus_un_sur_la_liste(self):
        with CaptureQueriesContext(connection) as premieres:
            self.client_autorise.get("/prets/")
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
            self.client_autorise.get("/prets/")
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
        reponse = self.client_autorise.get("/prets/")
        self.assertNotContains(reponse, 'href="/catalogue/501/')
        client = _client(
            acces=("prets_consultation", "catalogue_notices"),
            username="agent-prets-catalogue",
        )
        reponse = client.get("/prets/")
        self.assertContains(reponse, 'href="/catalogue/501/?next=')
        self.assertContains(reponse, 'href="/catalogue/502/?next=')

    def test_pages_vides(self):
        Pret.objects.all().delete()
        reponse = self.client_autorise.get("/prets/")
        self.assertEqual(
            reponse.context["widget_retards"],
            {"nb_retards": 0, "nb_adherents": 0, "retard_max_jours": 0},
        )
        self.assertIsNone(reponse.context["stats_retards"])
        self.assertContains(reponse, "Aucun prêt en cours")
        self.assertContains(reponse, "Aucun prêt en retard")
        self.assertContains(reponse, "Tous les prêts en cours sont dans les délais.")
        reponse = self.client_autorise.get("/prets/retards/")
        self.assertEqual(
            reponse.context["stats_retards"],
            {"nb_retards": 0, "nb_adherents": 0, "retard_max_jours": 0},
        )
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
