"""Recherche et consultation des périodiques, sur données synthétiques."""
from datetime import date

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from acces.utilitaires_tests import donner_acces
from accounts.models import Compte

from .models import Bulletin, Notice
from .periodiques import page_periodiques, rechercher_periodiques, suggerer_periodiques


class PeriodiquesTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.url = reverse("catalogue:periodiques")
        cls.suggestions = reverse("catalogue:periodiques_suggestions")
        cls.compte = Compte.objects.create_user(username="lecteur", force_password_change=False)
        donner_acces(cls.compte, "catalogue_notices")
        cls.revue = Notice.objects.create(
            legacy_notice_id=1, niveau_biblio="s", titre="Échos du monde",
            titre_complement_3="Océans", titre_complement="Magazine", code="1234.567X",
        )
        Notice.objects.create(
            legacy_notice_id=2, niveau_biblio="s", titre="Revue sans bulletin",
            titre_complement="Magazine",
        )
        Notice.objects.create(legacy_notice_id=3, titre="Échos du monde hors série", code="1234-567X")
        for identifiant, jour in enumerate([1, 2, 2, None], start=1):
            Bulletin.objects.create(
                legacy_bulletin_id=identifiant, notice=cls.revue, numero=str(identifiant),
                date=date(2025, 5, jour) if jour else None,
            )

    def setUp(self):
        self.client.force_login(self.compte)

    def test_ouverture_et_recherche_vide_sans_requete_catalogue(self):
        for params in ({}, {"titre": "  ", "issn": ""}, {"tri": "date", "page": 2}):
            with self.subTest(params=params), CaptureQueriesContext(connection) as requetes:
                reponse = self.client.get(self.url, params)
                self.assertNotContains(reponse, 'id="resultats"')
                self.assertNotContains(reponse, 'name="par_page"')
                self.assertNotContains(reponse, "Échos du monde")
                self.assertContains(reponse, 'name="titre"')
                self.assertFalse(any("catalogue_notice" in r["sql"] or "catalogue_bulletin" in r["sql"]
                                     for r in requetes))

    def test_navigation_et_resultats(self):
        reponse = self.client.get(self.url, {"titre": "magazine"})
        self.assertContains(reponse, "2 périodiques trouvés")
        self.assertContains(reponse, "Aucun numéro")
        self.assertContains(reponse, "Non renseigné")
        self.assertContains(reponse, "Échos du monde", count=1)
        self.assertNotContains(reponse, "hors série")
        self.assertContains(reponse, "N° 3")
        self.assertContains(reponse, "2 mai 2025")
        self.assertEqual(list(reponse.context["page"])[1].nb_numeros, 4)
        liens = reponse.context["navigation"]["sidebar_groupes"][0]["liens"]
        self.assertEqual([lien["label"] for lien in liens if lien["actif"]], ["Périodiques"])
        self.assertContains(reponse, 'data-suggestions-champ="issn"')
        self.assertContains(reponse, 'data-suggestions-champ="titre"')

    def test_dates_absentes(self):
        Bulletin.objects.update(date=None)
        self.assertContains(self.client.get(self.url, {"issn": "1234"}), "Date inconnue")

    def test_numero_deja_prefixe(self):
        Bulletin.objects.filter(legacy_bulletin_id=3).update(numero="N° 123")
        reponse = self.client.get(self.url, {"titre": "monde"})
        self.assertContains(reponse, "N° 123")
        self.assertNotContains(reponse, "N° N°")

    def test_titre_long_tient_compte_de_tous_les_mots(self):
        titre = "monde " * 10 + "inconnu"
        self.assertFalse(rechercher_periodiques(titre).exists())

    def test_tous_les_mots_et_issn(self):
        for issn in ("1234567x", "1234-567X", "1234 567", "34.56"):
            with self.subTest(issn=issn):
                reponse = self.client.get(self.url, {"titre": "OCEAN ech mon", "issn": issn})
                self.assertEqual(reponse.context["page"].paginator.count, 1)
                self.assertContains(reponse, "1234.567X")
        for params in ({"titre": "1234"}, {"titre": "ech inconnu"}, {"titre": "***"},
                       {"titre": "ech", "issn": "99"}, {"issn": "-."}):
            with self.subTest(params=params):
                self.assertContains(self.client.get(self.url, params), "Aucun périodique ne correspond")

    def test_suggestions_filtrees(self):
        for champ, q, attendu in (
            ("titre", "ech", ["Échos du monde"]), ("titre", "é", []),
            ("issn", "12345", ["1234.567X"]), ("auteur", "ech", []),
        ):
            with self.subTest(champ=champ):
                reponse = self.client.get(self.suggestions, {"champ": champ, "q": q})
                self.assertEqual(reponse.json(), {"suggestions": attendu})
        self.assertEqual(self.client.post(self.suggestions).status_code, 405)

    def test_droits(self):
        compte = Compte.objects.create_user(username="autre", force_password_change=False)
        donner_acces(compte, "catalogue_exemplaires")
        self.client.force_login(compte)
        for url in (self.url, self.suggestions):
            self.assertEqual(self.client.get(url).status_code, 403)
        self.client.logout()
        for url in (self.url, self.suggestions):
            self.assertEqual(self.client.get(url).status_code, 302)

    def test_pagination_et_retour(self):
        Notice.objects.bulk_create([
            Notice(legacy_notice_id=i, titre=f"Revue {i}", niveau_biblio="s")
            for i in range(10, 22)
        ])
        reponse = self.client.post(self.url, {"par_page": "10", "titre": "revue", "page": "2"})
        self.assertEqual(reponse.url, self.url + "?titre=revue#resultats")
        reponse = self.client.get(self.url, {"titre": "revue", "page": 2})
        self.assertEqual(len(reponse.context["page"]), 3)
        self.assertContains(reponse, "?next=/catalogue/periodiques/%3Ftitre%3Drevue%26page%3D2")
        retour = self.url + "?titre=revue&page=2"
        fiche = self.client.get(reverse("catalogue:notice_detail", args=[20]), {"next": retour})
        self.assertEqual(fiche.context["retour_url"], retour)
        self.assertContains(fiche, "Retour aux périodiques")

    def test_tris_et_valeurs_absentes_en_dernier(self):
        autre = Notice.objects.create(
            legacy_notice_id=4, titre="Autre magazine", niveau_biblio="s", code="2345-6789",
        )
        Bulletin.objects.create(
            legacy_bulletin_id=5, notice=autre, date=date(2026, 1, 1), numero="1",
        )
        for tri, croissant, decroissant in (
            ("titre", [4, 2, 1], [1, 2, 4]),
            ("issn", [1, 4, 2], [4, 1, 2]),
            ("numeros", [2, 4, 1], [1, 4, 2]),
            ("date", [1, 4, 2], [4, 1, 2]),
        ):
            for ordre, attendu in (("asc", croissant), ("desc", decroissant)):
                with self.subTest(tri=tri, ordre=ordre):
                    params = {"titre": "mag", "tri": tri, "ordre": ordre}
                    reponse = self.client.get(self.url, params)
                    self.assertEqual([n.legacy_notice_id for n in reponse.context["page"]], attendu)
                    with self.assertNumQueries(2):
                        page = page_periodiques(rechercher_periodiques("mag"), 2, 1, tri, ordre)
                        self.assertEqual(page[0].legacy_notice_id, attendu[1])

    def test_tri_conserve_et_page_reinitialisee(self):
        params = {"titre": "mag", "tri": "date", "ordre": "desc"}
        reponse = self.client.get(self.url, {**params, "page": 2})
        self.assertContains(reponse, '?titre=mag&amp;tri=date&amp;ordre=asc#resultats')
        self.assertContains(reponse, '?titre=mag&amp;tri=numeros&amp;ordre=asc#resultats')
        self.assertContains(reponse, 'type="hidden" name="ordre" value="desc"')
        redirection = self.client.post(self.url, {**params, "page": 2, "par_page": "50"})
        self.assertEqual(redirection.url, self.url + "?titre=mag&tri=date&ordre=desc#resultats")
        reponse = self.client.get(self.url, {"titre": "mag", "tri": "inconnu", "ordre": "??"})
        self.assertEqual((reponse.context["tri"], reponse.context["ordre"]), ("titre", "asc"))

    def test_budget_requetes_et_dedoublonnage(self):
        Notice.objects.bulk_create([
            Notice(legacy_notice_id=i, titre=f"Revue {i // 2}", niveau_biblio="s")
            for i in range(10, 80)
        ])
        with self.assertNumQueries(1):
            titres = suggerer_periodiques("titre", "rev")
        self.assertEqual(len(set(titres)), 8)
        for taille in (10, 50):
            with self.assertNumQueries(2):
                page = page_periodiques(rechercher_periodiques("rev"), 1, taille)
                self.assertEqual(len(page), taille)
                self.assertTrue(all(revue.nb_numeros == 0 for revue in page))
