"""Tests de la recherche tolérante aux fautes de frappe."""
from django.db import connection
from django.test import Client, SimpleTestCase, TestCase
from django.test.utils import CaptureQueriesContext

from acces.utilitaires_tests import donner_acces
from accounts.models import Compte
from catalogue.models import Notice
from catalogue.services import (
    distance_edition,
    normaliser_mot,
    suggerer_recherche,
    suggerer_termes,
)


class DistanceEditionTest(SimpleTestCase):
    def test_mots_identiques(self):
        self.assertEqual(distance_edition("titeuf", "titeuf"), 0)

    def test_substitution(self):
        self.assertEqual(distance_edition("titeur", "titeuf", 1), 1)

    def test_inversion_adjacente(self):
        self.assertEqual(distance_edition("titefu", "titeuf", 1), 1)

    def test_suppression_et_insertion(self):
        self.assertEqual(distance_edition("titeufs", "titeuf", 1), 1)
        self.assertEqual(distance_edition("titeu", "titeuf", 1), 1)

    def test_limite_depassee(self):
        self.assertEqual(distance_edition("chat", "chien", 1), 2)

    def test_normalisation_accents_et_casse(self):
        self.assertEqual(normaliser_mot("Misérables"), "miserables")
        self.assertEqual(normaliser_mot("ÉTÉ"), "ete")
        self.assertEqual(normaliser_mot("Titeuf"), "titeuf")


def _client_connecte(username="lecteur-recherche"):
    compte = Compte.objects.create_user(username=username)
    compte.force_password_change = False
    compte.save()
    donner_acces(compte, "catalogue_notices", "catalogue_exemplaires")
    client = Client()
    client.force_login(compte)
    return client


class SuggererRechercheTest(TestCase):
    def setUp(self):
        Notice.objects.create(legacy_notice_id=1, titre="Titeuf, tome 1")
        Notice.objects.create(legacy_notice_id=2, titre="Titeuf, tome 2")
        Notice.objects.create(legacy_notice_id=3, titre="Le Tuteur")
        Notice.objects.create(legacy_notice_id=4, titre="Les Misérables")

    def test_faute_en_fin_de_mot_propose_titeuf_en_premier(self):
        suggestions = suggerer_recherche("titeur")
        self.assertTrue(suggestions)
        self.assertEqual(suggestions[0].requete, "titeuf")
        self.assertEqual(suggestions[0].termes, ("titeuf",))
        self.assertEqual(suggestions[0].expression, '"titeuf"*')
        self.assertIn("tuteur", [suggestion.requete for suggestion in suggestions])

    def test_inversion_adjacente_est_corrigee(self):
        suggestions = suggerer_recherche("titefu")
        self.assertTrue(suggestions)
        self.assertEqual(suggestions[0].requete, "titeuf")

    def test_requete_deja_presente_ne_propose_rien(self):
        self.assertEqual(suggerer_recherche("titeuf"), [])
        self.assertEqual(suggerer_recherche("tite"), [])

    def test_codes_numeriques_et_mots_courts_ignores(self):
        self.assertEqual(suggerer_recherche("9782123456789"), [])
        self.assertEqual(suggerer_recherche("zz"), [])
        self.assertEqual(suggerer_recherche("1234567890123"), [])
        self.assertEqual(suggerer_recherche("titeur-9782123456789"), [])

    def test_mot_inconnu_corrige_dans_une_requete_multi_mots(self):
        Notice.objects.create(
            legacy_notice_id=5, titre="Les Titeuf"
        )
        suggestions = suggerer_recherche("les titeur")
        self.assertTrue(suggestions)
        self.assertEqual(suggestions[0].requete, "les titeuf")
        self.assertEqual(
            suggestions[0].expression, '"les"* AND "titeuf"*'
        )

    def test_aucune_suggestion_si_les_mots_ne_coexistent_pas(self):
        self.assertEqual(suggerer_recherche("misérables titeur"), [])

    def test_accents_et_casse_sont_normalises(self):
        suggestions = suggerer_recherche("miserablr")
        self.assertTrue(suggestions)
        self.assertEqual(suggestions[0].requete, "miserables")

    def test_deux_fautes_sur_mot_de_six_lettres(self):
        suggestions = suggerer_recherche("titexx")
        self.assertIn("titeuf", [s.requete for s in suggestions])

    def test_faute_initiale_classee_par_frequence(self):
        for index in range(3):
            Notice.objects.create(
                legacy_notice_id=20 + index, titre=f"Lire, tome {index}"
            )
        Notice.objects.create(legacy_notice_id=30, titre="Zile")
        Notice.objects.create(legacy_notice_id=31, titre="Zaire")
        suggestions = suggerer_recherche("zire")
        self.assertTrue(suggestions)
        self.assertEqual(suggestions[0].requete, "lire")

    def test_mot_de_trois_lettres_corrige(self):
        Notice.objects.create(legacy_notice_id=40, titre="Mer calme")
        suggestions = suggerer_recherche("mre")
        self.assertTrue(suggestions)
        self.assertEqual(suggestions[0].requete, "mer")

    def test_cache_est_invalide_apres_une_nouvelle_notice(self):
        self.assertEqual(suggerer_termes("nouve"), [])
        Notice.objects.create(legacy_notice_id=99, titre="Nouveaute")
        self.assertEqual(suggerer_termes("nouve"), ["nouveaute"])

    def test_suggestions_de_terme_completent_le_dernier_mot(self):
        self.assertEqual(suggerer_termes("tite"), ["titeuf"])
        Notice.objects.create(legacy_notice_id=50, titre="Harry Potter")
        self.assertEqual(suggerer_termes("harry pot"), ["harry potter"])

    def test_suggestion_de_terme_corrige_une_faute(self):
        self.assertEqual(suggerer_termes("titeur")[0], "titeuf")

    def test_suggestions_de_terme_ignorent_mots_courts_et_vides(self):
        self.assertEqual(suggerer_termes(""), [])
        self.assertEqual(suggerer_termes("a"), [])
        self.assertEqual(suggerer_termes("zz"), [])

    def test_operateurs_fts_ne_sont_pas_interpretee(self):
        suggestions = suggerer_recherche('titeur" OR *')
        self.assertEqual(suggestions, [])


class RechercheCorrigeeVueTest(TestCase):
    def setUp(self):
        self.client = _client_connecte()
        self.titeuf_1 = Notice.objects.create(
            legacy_notice_id=1, titre="Titeuf, tome 1"
        )
        self.titeuf_2 = Notice.objects.create(
            legacy_notice_id=2, titre="Titeuf, tome 2"
        )
        self.tuteur = Notice.objects.create(
            legacy_notice_id=3, titre="Le Tuteur"
        )

    def test_recherche_normale_n_interroge_pas_le_vocabulaire(self):
        with CaptureQueriesContext(connection) as requetes:
            reponse = self.client.get("/catalogue/", {"q": "titeuf"})
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Titeuf, tome 1")
        self.assertNotContains(reponse, "Vouliez-vous dire")
        self.assertFalse(
            any(
                "catalogue_notice_vocab" in requete["sql"]
                for requete in requetes.captured_queries
            )
        )

    def test_faute_affiche_les_resultats_corriges_et_le_bandeau(self):
        reponse = self.client.get("/catalogue/", {"q": "titeur"})
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Aucun résultat pour « titeur »")
        self.assertContains(reponse, "Vouliez-vous dire")
        self.assertContains(reponse, "Résultats pour « titeuf »")
        self.assertContains(reponse, "Titeuf, tome 1")
        self.assertContains(reponse, 'value="titeur"')
        self.assertContains(reponse, 'href="/catalogue/?q=titeur&amp;exact=1"')
        self.assertContains(reponse, "Rechercher exactement « titeur »")
        self.assertNotContains(reponse, "Le Tuteur")

    def test_autres_suggestions_sont_cliquables(self):
        reponse = self.client.get("/catalogue/", {"q": "titeur"})
        self.assertContains(reponse, "Autres suggestions")
        self.assertContains(reponse, 'href="/catalogue/?q=tuteur"')

    def test_recherche_exacte_desactive_la_correction(self):
        reponse = self.client.get(
            "/catalogue/", {"q": "titeur", "exact": "1"}
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Aucune notice ne correspond")
        self.assertContains(reponse, "Aucun résultat pour « titeur »")
        self.assertContains(reponse, 'href="/catalogue/?q=titeuf"')
        self.assertNotContains(reponse, "Titeuf, tome 1")
        self.assertNotContains(reponse, "Rechercher exactement")

    def test_aucune_resultat_sans_suggestion_reste_vide(self):
        reponse = self.client.get("/catalogue/", {"q": "zzzzzzzzzz"})
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Aucune notice ne correspond")
        self.assertNotContains(reponse, "Vouliez-vous dire")

    def test_pagination_conserve_la_requete_et_la_correction(self):
        compte = Compte.objects.get(username="lecteur-recherche")
        compte.preferences.nb_per_page_search = 1
        compte.preferences.save(update_fields=["nb_per_page_search"])
        premiere = self.client.get("/catalogue/", {"q": "titeur"})
        self.assertContains(premiere, "Titeuf, tome 1")
        self.assertContains(premiere, "q=titeur&amp;page=2")
        deuxieme = self.client.get(
            "/catalogue/", {"q": "titeur", "page": "2"}
        )
        self.assertContains(deuxieme, "Titeuf, tome 2")
        self.assertContains(deuxieme, "Aucun résultat pour « titeur »")
        self.assertContains(deuxieme, "Résultats pour « titeuf »")


class SuggestionsEndpointTest(TestCase):
    def setUp(self):
        Notice.objects.create(legacy_notice_id=1, titre="Titeuf, tome 1")
        Notice.objects.create(legacy_notice_id=2, titre="Titeuf, tome 2")

    def test_utilisateur_autorise_recoit_des_suggestions_json(self):
        client = _client_connecte()
        reponse = client.get("/catalogue/suggestions/", {"q": "tite"})
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse["Content-Type"], "application/json")
        self.assertIn("no-store", reponse["Cache-Control"])
        self.assertEqual(
            reponse.json(), {"suggestions": ["titeuf"]}
        )
        reponse = client.get("/catalogue/suggestions/", {"q": "titeur"})
        self.assertEqual(reponse.json()["suggestions"][0], "titeuf")

    def test_anonyme_redirige_vers_la_connexion(self):
        reponse = Client().get("/catalogue/suggestions/", {"q": "tite"})
        self.assertRedirects(
            reponse,
            "/comptes/connexion/?next=/catalogue/suggestions/",
            fetch_redirect_response=False,
        )

    def test_compte_sans_acces_refuse(self):
        compte = Compte.objects.create_user(username="sans-acces-suggestions")
        compte.force_password_change = False
        compte.save()
        client = Client()
        client.force_login(compte)
        reponse = client.get("/catalogue/suggestions/", {"q": "tite"})
        self.assertEqual(reponse.status_code, 403)

    def test_methode_post_refusee(self):
        client = _client_connecte()
        reponse = client.post("/catalogue/suggestions/", {"q": "tite"})
        self.assertEqual(reponse.status_code, 405)

    def test_formulaire_charge_le_script_de_suggestions(self):
        client = _client_connecte()
        reponse = client.get("/catalogue/")
        self.assertContains(reponse, "js/suggestions-catalogue.js")
        self.assertContains(reponse, 'data-suggestions-url="/catalogue/suggestions/"')
