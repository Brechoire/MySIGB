"""Tests de l'autocomplétion de la recherche emprunteur."""
from datetime import date

from django.db import connection
from django.test import Client, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from acces import registre
from acces.utilitaires_tests import donner_acces
from accounts.models import Compte
from catalogue.models import Site

from .models import Adherent, CategorieAdherent, StatutAdherent


def _client(acces=("adherents_lecteurs",), username="agent-suggestions", **extra):
    compte = Compte.objects.create_user(username=username, **extra)
    compte.force_password_change = False
    compte.save()
    if acces:
        donner_acces(compte, *acces)
    client = Client()
    client.force_login(compte)
    return client


class SuggestionsAdherentsTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.site_a = Site.objects.create(legacy_idlocation=1, libelle="Site A")
        cls.site_b = Site.objects.create(legacy_idlocation=2, libelle="Site B")
        cls.categorie_adulte = CategorieAdherent.objects.create(
            legacy_id_categ_empr=1, libelle="Adulte"
        )
        cls.categorie_enfant = CategorieAdherent.objects.create(
            legacy_id_categ_empr=2, libelle="Enfant"
        )
        cls.statut_actif = StatutAdherent.objects.create(
            legacy_idstatut=1, libelle="Actif", allow_loan=True
        )
        cls.statut_interdit = StatutAdherent.objects.create(
            legacy_idstatut=2, libelle="Interdit", allow_loan=False
        )
        cls.marie = Adherent.objects.create(
            legacy_empr_id=10,
            code_barres="CB0001",
            nom="Dupont",
            prenom="Marie",
            adresse1="12 rue des Lilas",
            code_postal="59100",
            ville="Roubaix",
            mail="marie.dupont@example.test",
            tel1="0611223344",
            annee_naissance=1985,
            profession="Enseignante",
            categorie=cls.categorie_adulte,
            statut=cls.statut_actif,
            site=cls.site_a,
            date_expiration=date(2026, 1, 15),
        )
        cls.paul = Adherent.objects.create(
            legacy_empr_id=11,
            code_barres="CB0002",
            nom="Martin",
            prenom="Paul",
            ancien_numero="OLD42",
            categorie=cls.categorie_enfant,
            statut=cls.statut_interdit,
            site=cls.site_b,
        )
        cls.alice = Adherent.objects.create(
            legacy_empr_id=12,
            code_barres="CB0003",
            nom="Bernard",
            prenom="Alice",
            categorie=cls.categorie_adulte,
            statut=cls.statut_actif,
            site=cls.site_a,
            date_expiration=date(2027, 1, 1),
        )
        cls.url = reverse("adherents:suggestions")

    def setUp(self):
        self.client_autorise = _client()

    def _ids(self, reponse):
        return [
            int(item["url"].strip("/").split("/")[-1])
            for item in reponse.json()["suggestions"]
        ]

    def _reponse(self, **parametres):
        return self.client_autorise.get(self.url, parametres)

    def test_vue_rattachee_a_la_page_adherents(self):
        self.assertEqual(
            registre.page_pour_vue("adherents:suggestions").cle,
            "adherents_lecteurs",
        )

    def test_acces_protege(self):
        anonyme = Client().get(self.url, {"q": "Dupont"})
        self.assertEqual(anonyme.status_code, 302)
        self.assertIn("/comptes/connexion/", anonyme["Location"])

        sans_droit = _client(acces=(), username="sans-droit-suggestions")
        self.assertEqual(
            sans_droit.get(self.url, {"q": "Dupont"}).status_code, 403
        )

    def test_get_uniquement(self):
        reponse = self.client_autorise.post(self.url, {"q": "Dupont"})
        self.assertEqual(reponse.status_code, 405)

    def test_saisie_vide_ou_trop_courte(self):
        for parametres in ({}, {"q": ""}, {"q": " "}, {"q": "D"}):
            with self.subTest(parametres=parametres):
                reponse = self._reponse(**parametres)
                self.assertEqual(reponse.status_code, 200)
                self.assertEqual(reponse.json(), {"suggestions": []})

    def test_recherche_nom_prenom_code_et_ancien_numero(self):
        cas = {
            "Dupont": [10],
            "Marie Dupont": [10],
            "martin": [11],
            "CB0002": [11],
            "old42": [11],
            "Alice Bernard": [12],
            "Introuvable": [],
        }
        for q, attendus in cas.items():
            with self.subTest(q=q):
                self.assertEqual(self._ids(self._reponse(q=q)), attendus)

    def test_saisie_tres_longue_bornee(self):
        reponse = self._reponse(q="x" * 500)
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.json(), {"suggestions": []})

    def test_sans_filtre_ne_charge_pas_les_referentiels(self):
        with CaptureQueriesContext(connection) as requetes:
            reponse = self._reponse(q="Dupont")
        self.assertEqual(self._ids(reponse), [10])
        sqls = " ".join(requete["sql"].lower() for requete in requetes.captured_queries)
        for table in (
            "adherents_categorieadherent",
            "adherents_statutadherent",
            "catalogue_site",
        ):
            self.assertNotIn(f'from "{table}"', sqls)

    def test_localisation_par_defaut_des_suggestions(self):
        lien = _client(site=self.site_a, username="agent-suggestions-site-a")
        self.assertEqual(
            self._ids(lien.get(self.url, {"q": "CB"})), [12, 10]
        )
        self.assertEqual(
            self._ids(lien.get(self.url, {"q": "CB", "site": self.site_b.pk})),
            [11],
        )
        self.assertEqual(
            self._ids(lien.get(self.url, {"q": "CB", "site": ""})),
            [12, 10, 11],
        )
        root = _client(
            acces=(),
            username="root-suggestions",
            is_staff=True,
            is_superuser=True,
        )
        self.assertEqual(
            self._ids(root.get(self.url, {"q": "CB"})), [12, 10, 11]
        )

    def test_filtres_et_rejet_des_invalides(self):
        cas = (
            (
                {"q": "CB", "site": self.site_a.pk, "statut": "99999", "categorie": "9" * 30},
                [12, 10],
            ),
            ({"q": "CB", "categorie": self.categorie_enfant.pk}, [11]),
            ({"q": "CB", "site": self.site_a.pk}, [12, 10]),
            ({"q": "CB", "statut": self.statut_interdit.pk}, [11]),
            (
                {
                    "q": "CB",
                    "categorie": self.categorie_enfant.pk,
                    "site": self.site_a.pk,
                },
                [],
            ),
            (
                {
                    "q": "CB",
                    "categorie": "99999",
                    "site": "x",
                    "statut": "",
                },
                [12, 10, 11],
            ),
        )
        for parametres, attendus in cas:
            with self.subTest(parametres=parametres):
                self.assertEqual(
                    self._ids(self._reponse(**parametres)), attendus
                )

    def test_tri_et_limite_de_huit_suggestions(self):
        self.assertEqual(self._ids(self._reponse(q="CB")), [12, 10, 11])
        self.assertEqual(
            self._ids(self._reponse(q="CB", tri="code")), [10, 11, 12]
        )
        for index in range(10):
            Adherent.objects.create(
                legacy_empr_id=100 + index,
                nom=f"Zz{index:02d}",
                prenom="Test",
            )
        reponse = self._reponse(q="Zz", tri="nom")
        self.assertEqual(len(reponse.json()["suggestions"]), 8)

    def test_charge_utile_sans_coordonnees_ni_secret(self):
        reponse = self._reponse(q="Dupont")
        self.assertEqual(reponse["Content-Type"], "application/json")
        self.assertIn("no-store", reponse["Cache-Control"])
        self.assertIn("private", reponse["Cache-Control"])
        self.assertEqual(
            reponse.json(),
            {
                "suggestions": [
                    {
                        "url": "/adherents/10/",
                        "nom_complet": "Marie Dupont",
                        "nom": "Dupont",
                        "prenom": "Marie",
                        "code_barres": "CB0001",
                        "site": "Site A",
                        "statut": "Actif",
                        "date_expiration": "15/01/2026",
                    }
                ]
            },
        )
        contenu = reponse.content.decode()
        for donnee in (
            "marie.dupont@example.test",
            "0611223344",
            "12 rue des Lilas",
            "Roubaix",
            "Enseignante",
            "1985",
        ):
            self.assertNotIn(donnee, contenu)

    def test_formulaire_et_script_d_autocompletion(self):
        reponse = self.client_autorise.get(reverse("adherents:index"))
        self.assertContains(reponse, "data-recherche-adherents")
        self.assertContains(
            reponse, f'data-suggestions-url="{self.url}"'
        )
        self.assertContains(reponse, "data-suggestions-conteneur")
        self.assertContains(reponse, "js/suggestions-adherents.js")
        self.assertContains(reponse, 'aria-describedby="recherche-aide"')
        self.assertContains(
            reponse, "Des suggestions s'affichent pendant la saisie"
        )
        self.assertContains(reponse, '<form method="get" action="/adherents/"')
        self.assertContains(reponse, 'name="q"')
        self.assertContains(reponse, 'name="site"')
        self.assertContains(reponse, "Toutes les localisations")
