"""Tests de l'autocomplétion par champ de la recherche avancée."""
from django.test import Client, TestCase

from acces.utilitaires_tests import donner_acces
from accounts.models import Compte
from catalogue.autocompletion import (
    CHAMPS_AUTOCOMPLETION,
    invalider_cache_autocompletion,
    suggerer_champ,
)
from catalogue.models import (
    Auteur,
    Categorie,
    Collection,
    Editeur,
    Exemplaire,
    Notice,
    NoticeCategorie,
    Responsabilite,
    Serie,
    SousCollection,
)


def _client_connecte(username="lecteur-autocompletion"):
    compte = Compte.objects.create_user(username=username)
    compte.force_password_change = False
    compte.save()
    donner_acces(compte, "catalogue_notices", "catalogue_exemplaires")
    client = Client()
    client.force_login(compte)
    return client


class AutocompletionChampsTest(TestCase):
    def setUp(self):
        invalider_cache_autocompletion()
        self.gallimard = Editeur.objects.create(
            legacy_ed_id=1, nom="Gallimard"
        )
        self.gallimard_jeunesse = Editeur.objects.create(
            legacy_ed_id=2, nom="Gallimard Jeunesse"
        )
        self.dargaud = Editeur.objects.create(legacy_ed_id=3, nom="Dargaud")
        self.seuil = Editeur.objects.create(
            legacy_ed_id=4, nom="Éditions du Seuil"
        )
        self.folio = Collection.objects.create(
            legacy_collection_id=1, nom="Folio", editeur=self.gallimard
        )
        self.folio_junior = Collection.objects.create(
            legacy_collection_id=2, nom="Folio Junior", editeur=self.gallimard
        )
        self.poche = SousCollection.objects.create(
            legacy_sub_coll_id=1, nom="Poche", parent=self.folio
        )
        self.serie = Serie.objects.create(legacy_serie_id=1, nom="Ma série")
        self.roman = Categorie.objects.create(
            legacy_num_noeud=1, libelle="Roman"
        )
        self.bd = Categorie.objects.create(
            legacy_num_noeud=2, libelle="Bande dessinée"
        )
        self.hugo = Auteur.objects.create(
            legacy_author_id=1, nom="Hugo, Victor"
        )
        self.herge = Auteur.objects.create(legacy_author_id=2, nom="Hergé")

        self.notice_1 = Notice.objects.create(
            legacy_notice_id=1,
            titre="Les Misérables",
            editeur_1=self.gallimard,
            editeur_2=self.seuil,
            collection=self.folio,
            sous_collection=self.poche,
            serie=self.serie,
        )
        self.notice_2 = Notice.objects.create(
            legacy_notice_id=2,
            titre="Les Misérables",
            editeur_1=self.gallimard,
            collection=self.folio,
        )
        self.notice_3 = Notice.objects.create(
            legacy_notice_id=3,
            titre="Titeuf, tome 1",
            editeur_1=self.gallimard_jeunesse,
            editeur_2=self.gallimard,
            collection=self.folio_junior,
        )
        self.notice_4 = Notice.objects.create(
            legacy_notice_id=4,
            titre="Le Tuteur",
            editeur_1=self.dargaud,
        )
        for notice, auteur in (
            (self.notice_1, self.hugo),
            (self.notice_2, self.hugo),
            (self.notice_3, self.herge),
            (self.notice_4, self.hugo),
        ):
            Responsabilite.objects.create(
                notice=notice, auteur=auteur, fonction="070", ordre=1
            )
        for notice, categorie in (
            (self.notice_1, self.roman),
            (self.notice_2, self.roman),
            (self.notice_3, self.bd),
            (self.notice_4, self.roman),
        ):
            NoticeCategorie.objects.create(
                notice=notice, categorie=categorie, num_vedette=1
            )
        for index, (code, cote) in enumerate(
            (
                ("000123", "R HUGO"),
                ("000124", "R HUGO"),
                ("B2026", "BD TITEUF"),
            ),
            start=1,
        ):
            Exemplaire.objects.create(
                legacy_expl_id=index,
                code_barres=code,
                cote=cote,
            )

    def test_prefixe_editeur_trie_par_frequence(self):
        self.assertEqual(
            suggerer_champ("editeur", "gal"),
            ["Gallimard", "Gallimard Jeunesse"],
        )
        self.assertEqual(suggerer_champ("editeur", "GALL"), ["Gallimard", "Gallimard Jeunesse"])
        self.assertEqual(suggerer_champ("editeur", "  gal  "), ["Gallimard", "Gallimard Jeunesse"])

    def test_accents_et_casse_sont_normalises_pour_la_recherche(self):
        self.assertEqual(
            suggerer_champ("editeur", "edit"), ["Éditions du Seuil"]
        )
        self.assertEqual(
            suggerer_champ("auteur", "herg"), ["Hergé"]
        )
        self.assertEqual(
            suggerer_champ("serie", "ma s"), ["Ma série"]
        )
        self.assertEqual(
            suggerer_champ("categorie", "bande"), ["Bande dessinée"]
        )

    def test_collections_sous_collections_et_auteurs(self):
        self.assertEqual(
            suggerer_champ("collection", "fol"),
            ["Folio", "Folio Junior"],
        )
        self.assertEqual(
            suggerer_champ("sous_collection", "poc"), ["Poche"]
        )
        self.assertEqual(
            suggerer_champ("auteur", "hug"), ["Hugo, Victor"]
        )

    def test_titres_et_frequence(self):
        self.assertEqual(
            suggerer_champ("titre", "les mis"), ["Les Misérables"]
        )
        self.assertEqual(
            suggerer_champ("titre", "tite"), ["Titeuf, tome 1"]
        )

    def test_codes_barres_conservent_les_zeros_initiaux(self):
        self.assertEqual(
            suggerer_champ("code_barres", "0001"),
            ["000123", "000124"],
        )
        self.assertEqual(suggerer_champ("code_barres", "b20"), ["B2026"])

    def test_cotes_triees_par_frequence(self):
        self.assertEqual(
            suggerer_champ("cote", "r h"), ["R HUGO"]
        )
        self.assertEqual(
            suggerer_champ("cote", "bd"), ["BD TITEUF"]
        )

    def test_pas_de_correction_orthographique_sur_codes_et_cotes(self):
        self.assertEqual(suggerer_champ("code_barres", "00012x"), [])
        self.assertEqual(suggerer_champ("cote", "r hugp"), [])

    def test_repli_orthographique_sur_champs_nommes(self):
        self.assertEqual(
            suggerer_champ("editeur", "gallimrd"), ["Gallimard"]
        )
        self.assertEqual(
            suggerer_champ("editeur", "gxllimard"), ["Gallimard"]
        )
        self.assertEqual(
            suggerer_champ("editeur", "xallimard"), ["Gallimard"]
        )
        self.assertEqual(suggerer_champ("editeur", "gxl"), [])

    def test_requetes_courtes_vides_et_inconnues(self):
        self.assertEqual(suggerer_champ("editeur", ""), [])
        self.assertEqual(suggerer_champ("editeur", "g"), [])
        self.assertEqual(suggerer_champ("inconnu", "gal"), [])
        self.assertEqual(suggerer_champ("site", "gal"), [])

    def test_limite_de_suggestions(self):
        for index in range(10):
            Editeur.objects.create(
                legacy_ed_id=100 + index, nom=f"Multi éditeur {index}"
            )
        self.assertEqual(len(suggerer_champ("editeur", "multi")), 8)
        self.assertEqual(
            len(suggerer_champ("editeur", "multi", limite=3)), 3
        )
        self.assertEqual(
            len(suggerer_champ("editeur", "multi", limite=50)), 8
        )

    def test_cache_invalide_apres_ajout(self):
        self.assertEqual(suggerer_champ("serie", "nouvelle"), [])
        nouvelle = Serie.objects.create(
            legacy_serie_id=2, nom="Nouvelle série"
        )
        notice = Notice.objects.create(
            legacy_notice_id=10, titre="Notice liée", serie=nouvelle
        )
        self.assertTrue(notice.pk)
        self.assertEqual(
            suggerer_champ("serie", "nouvelle"), ["Nouvelle série"]
        )

    def test_liste_blanche_des_champs(self):
        self.assertEqual(
            CHAMPS_AUTOCOMPLETION,
            {
                "titre",
                "auteur",
                "categorie",
                "editeur",
                "collection",
                "sous_collection",
                "serie",
                "code_barres",
                "cote",
            },
        )


class AutocompletionEndpointTest(TestCase):
    def setUp(self):
        invalider_cache_autocompletion()
        self.client = _client_connecte()
        self.editeur = Editeur.objects.create(
            legacy_ed_id=1, nom="Gallimard"
        )
        Notice.objects.create(
            legacy_notice_id=1,
            titre="Titeuf, tome 1",
            editeur_1=self.editeur,
        )

    def test_suggestions_par_champ(self):
        reponse = self.client.get(
            "/catalogue/suggestions/", {"champ": "editeur", "q": "gal"}
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse["Content-Type"], "application/json")
        self.assertIn("no-store", reponse["Cache-Control"])
        self.assertEqual(
            reponse.json(), {"suggestions": ["Gallimard"]}
        )

    def test_champ_inconnu_retourne_une_liste_vide(self):
        reponse = self.client.get(
            "/catalogue/suggestions/", {"champ": "inconnu", "q": "gal"}
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.json(), {"suggestions": []})

    def test_champ_q_conserve_les_suggestions_tous_champs(self):
        reponse = self.client.get(
            "/catalogue/suggestions/", {"champ": "q", "q": "tite"}
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(
            reponse.json(), {"suggestions": ["titeuf"]}
        )

    def test_champ_sans_parametre_conserve_le_comportement(self):
        reponse = self.client.get(
            "/catalogue/suggestions/", {"q": "tite"}
        )
        self.assertEqual(reponse.json(), {"suggestions": ["titeuf"]})


class GabaritAutocompletionTest(TestCase):
    def setUp(self):
        self.client = _client_connecte()

    def test_champs_texte_portent_les_attributs_de_suggestions(self):
        reponse = self.client.get("/catalogue/")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(
            reponse.content.decode().count("data-suggestions-conteneur"), 10
        )
        for champ in (
            "q",
            "titre",
            "auteur",
            "categorie",
            "editeur",
            "collection",
            "sous_collection",
            "serie",
            "code_barres",
            "cote",
        ):
            with self.subTest(champ=champ):
                self.assertContains(
                    reponse, f'data-suggestions-champ="{champ}"'
                )
        for champ in ("site", "section", "statut_exemplaire", "type_exemplaire"):
            with self.subTest(champ=champ):
                self.assertNotContains(
                    reponse, f'data-suggestions-champ="{champ}"'
                )
