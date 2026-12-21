"""Tests de la recherche avancée du catalogue."""
from datetime import date

from django.db import connection
from django.test import Client, TestCase
from django.test.utils import CaptureQueriesContext

from acces.utilitaires_tests import donner_acces
from accounts.models import Compte
from catalogue.forms import RechercheAvanceeForm
from catalogue.models import (
    Auteur,
    Bulletin,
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
    SousCollection,
    StatutExemplaire,
    TypeDocument,
)
from catalogue.recherche_avancee import (
    bornes_date_souple,
    construire_queryset_recherche,
    facettes_notices,
)


def _client_connecte(username="lecteur-avance"):
    compte = Compte.objects.create_user(username=username)
    compte.force_password_change = False
    compte.save()
    donner_acces(compte, "catalogue_notices", "catalogue_exemplaires")
    client = Client()
    client.force_login(compte)
    return client


class JeuRechercheAvanceeMixin:
    def _creer_jeu(self):
        self.site_1 = Site.objects.create(legacy_idlocation=1, libelle="Site A")
        self.site_2 = Site.objects.create(legacy_idlocation=2, libelle="Site B")
        self.section_1 = Section.objects.create(
            legacy_idsection=1, libelle="Section A"
        )
        self.section_2 = Section.objects.create(
            legacy_idsection=2, libelle="Section B"
        )
        self.type_livre = TypeDocument.objects.create(
            legacy_idtyp_doc=1, libelle="Livre"
        )
        self.type_dvd = TypeDocument.objects.create(
            legacy_idtyp_doc=2, libelle="DVD"
        )
        self.statut_empruntable = StatutExemplaire.objects.create(
            legacy_idstatut=1, libelle="Empruntable"
        )
        self.statut_perdu = StatutExemplaire.objects.create(
            legacy_idstatut=2, libelle="Perdu"
        )
        self.ed_gallimard = Editeur.objects.create(
            legacy_ed_id=1, nom="Gallimard"
        )
        self.ed_dargaud = Editeur.objects.create(
            legacy_ed_id=2, nom="Dargaud"
        )
        self.collection_folio = Collection.objects.create(
            legacy_collection_id=1, nom="Folio", editeur=self.ed_gallimard
        )
        self.sous_collection_poche = SousCollection.objects.create(
            legacy_sub_coll_id=1, nom="Poche", parent=self.collection_folio
        )
        self.serie = Serie.objects.create(legacy_serie_id=1, nom="Ma série")
        self.cat_roman = Categorie.objects.create(
            legacy_num_noeud=1, libelle="Roman"
        )
        self.cat_bd = Categorie.objects.create(
            legacy_num_noeud=2, libelle="Bande dessinée"
        )
        self.auteur_hugo = Auteur.objects.create(
            legacy_author_id=1, nom="Hugo, Victor"
        )
        self.auteur_herge = Auteur.objects.create(
            legacy_author_id=2, nom="Hergé"
        )
        self.notice_1 = Notice.objects.create(
            legacy_notice_id=1,
            titre="Les Misérables",
            typdoc="a",
            statut=1,
            date_parution=date(1862, 1, 1),
            code="978-2-1234",
            editeur_1=self.ed_gallimard,
            collection=self.collection_folio,
            sous_collection=self.sous_collection_poche,
            serie=self.serie,
        )
        self.notice_2 = Notice.objects.create(
            legacy_notice_id=2,
            titre="Titeuf, tome 1",
            typdoc="g",
            statut=1,
            date_parution=date(2020, 5, 15),
            code="978-2-9999",
            editeur_1=self.ed_dargaud,
        )
        self.notice_3 = Notice.objects.create(
            legacy_notice_id=3,
            titre="Le Tuteur",
            typdoc="c",
            statut=4,
            date_parution=date(2021, 6, 1),
        )
        for notice, auteur in (
            (self.notice_1, self.auteur_hugo),
            (self.notice_2, self.auteur_herge),
            (self.notice_3, self.auteur_hugo),
        ):
            Responsabilite.objects.create(
                notice=notice, auteur=auteur, fonction="070", ordre=1
            )
        for notice, categorie in (
            (self.notice_1, self.cat_roman),
            (self.notice_2, self.cat_bd),
            (self.notice_3, self.cat_roman),
        ):
            NoticeCategorie.objects.create(
                notice=notice, categorie=categorie, num_vedette=1
            )
        self.exemplaire_1 = Exemplaire.objects.create(
            legacy_expl_id=1,
            notice=self.notice_1,
            code_barres="000123",
            cote="R HUGO",
            site=self.site_1,
            section=self.section_1,
            type_document=self.type_livre,
            statut=self.statut_empruntable,
        )
        self.exemplaire_2 = Exemplaire.objects.create(
            legacy_expl_id=2,
            notice=self.notice_2,
            code_barres="000124",
            cote="BD TITEUF",
            site=self.site_2,
            section=self.section_1,
            type_document=self.type_livre,
            statut=self.statut_perdu,
        )
        self.bulletin_3 = Bulletin.objects.create(
            legacy_bulletin_id=1,
            notice=self.notice_3,
            numero="2026-01",
        )
        self.exemplaire_bulletin = Exemplaire.objects.create(
            legacy_expl_id=3,
            bulletin=self.bulletin_3,
            code_barres="B2026",
            cote="REV",
            site=self.site_1,
            section=self.section_2,
            type_document=self.type_dvd,
            statut=self.statut_empruntable,
        )


class FormulaireRechercheAvanceeTest(JeuRechercheAvanceeMixin, TestCase):
    def setUp(self):
        self._creer_jeu()

    def _form(self, params):
        form = RechercheAvanceeForm(params)
        return form

    def _ids(self, params):
        form = self._form(params)
        self.assertTrue(form.is_valid(), form.errors.as_text())
        self.assertTrue(form.a_des_criteres())
        qs = construire_queryset_recherche(
            form.cleaned_data, form.date_min, form.date_max
        )
        return list(
            qs.order_by("legacy_notice_id").values_list(
                "legacy_notice_id", flat=True
            )
        )

    def test_tous_champs_couvre_titre_auteur_categorie_editeur(self):
        self.assertEqual(self._ids({"q": "misérables"}), [1])
        self.assertEqual(self._ids({"q": "hugo"}), [1, 3])
        self.assertEqual(self._ids({"q": "Roman"}), [1, 3])
        self.assertEqual(self._ids({"q": "Gallimard"}), [1])
        self.assertEqual(self._ids({"q": "Folio"}), [1])
        self.assertEqual(self._ids({"q": "hergé"}), [2])

    def test_champs_specifiques(self):
        cas = [
            ({"titre": "misérables"}, [1]),
            ({"auteur": "hugo"}, [1, 3]),
            ({"categorie": "bande"}, [2]),
            ({"editeur": "gallimard"}, [1]),
            ({"collection": "folio"}, [1]),
            ({"sous_collection": "poche"}, [1]),
            ({"serie": "ma série"}, [1]),
        ]
        for params, attendu in cas:
            with self.subTest(params=params):
                self.assertEqual(self._ids(params), attendu)

    def test_types_et_statuts_multiples(self):
        self.assertEqual(self._ids({"type_notice": ["a", "c"]}), [1, 3])
        self.assertEqual(self._ids({"statut_notice": ["4"]}), [3])
        self.assertEqual(
            self._ids({"type_notice": ["a", "c"], "statut_notice": ["4"]}),
            [3],
        )

    def test_dates(self):
        self.assertEqual(
            self._ids({"date_mode": "exacte", "date_debut": "2020"}), [2]
        )
        self.assertEqual(
            self._ids(
                {"date_mode": "exacte", "date_debut": "15/05/2020"}
            ),
            [2],
        )
        self.assertEqual(
            self._ids(
                {
                    "date_mode": "periode",
                    "date_debut": "2000",
                    "date_fin": "2020",
                }
            ),
            [2],
        )

    def test_dates_invalides(self):
        form = self._form({"date_mode": "exacte", "date_debut": "31/02/2020"})
        self.assertFalse(form.is_valid())
        self.assertIn("date_debut", form.errors)

        form = self._form(
            {
                "date_mode": "periode",
                "date_debut": "2022",
                "date_fin": "2020",
            }
        )
        self.assertFalse(form.is_valid())
        self.assertIn("date_fin", form.errors)

    def test_bornes_date_souple(self):
        self.assertEqual(
            bornes_date_souple("2020"), (date(2020, 1, 1), date(2020, 12, 31))
        )
        self.assertEqual(
            bornes_date_souple("02/2020"),
            (date(2020, 2, 1), date(2020, 2, 29)),
        )
        self.assertEqual(
            bornes_date_souple("15/05/2020"),
            (date(2020, 5, 15), date(2020, 5, 15)),
        )

    def test_code_et_identifiant(self):
        self.assertEqual(self._ids({"code": "978-2-1234"}), [1])
        self.assertEqual(self._ids({"identifiant": "2"}), [2])
        form = self._form({"identifiant": "abc"})
        self.assertFalse(form.is_valid())
        self.assertIn("identifiant", form.errors)

    def test_exemplaire_par_code_cote_site_section_type_statut(self):
        self.assertEqual(self._ids({"code_barres": "000123"}), [1])
        self.assertEqual(self._ids({"cote": "HUGO"}), [1])
        self.assertEqual(
            self._ids({"site": str(self.site_1.pk)}), [1, 3]
        )
        self.assertEqual(
            self._ids({"section": str(self.section_2.pk)}), [3]
        )
        self.assertEqual(
            self._ids({"type_exemplaire": str(self.type_dvd.pk)}), [3]
        )
        self.assertEqual(
            self._ids({"statut_exemplaire": str(self.statut_perdu.pk)}),
            [2],
        )

    def test_exemplaire_rattache_par_bulletin(self):
        self.assertEqual(self._ids({"code_barres": "B2026"}), [3])

    def test_combinaison_et_absence_de_doublon(self):
        second_hugo = Auteur.objects.create(
            legacy_author_id=3, nom="Victor Hugo"
        )
        Responsabilite.objects.create(
            notice=self.notice_1,
            auteur=second_hugo,
            fonction="070",
            ordre=2,
        )
        second_roman = Categorie.objects.create(
            legacy_num_noeud=3, libelle="Roman historique"
        )
        NoticeCategorie.objects.create(
            notice=self.notice_1,
            categorie=second_roman,
            num_vedette=1,
        )
        ids = self._ids(
            {
                "auteur": "hugo",
                "categorie": "roman",
                "site": str(self.site_1.pk),
            }
        )
        self.assertEqual(ids, [1, 3])
        self.assertEqual(
            self._ids({"q": "hugo", "type_notice": ["c"]}), [3]
        )

    def test_facettes_et_libelles(self):
        facettes = facettes_notices()
        types = {facette.code: facette for facette in facettes["types"]}
        statuts = {facette.code: facette for facette in facettes["statuts"]}
        self.assertEqual(types["a"].libelle, "Texte imprimé")
        self.assertEqual(types["a"].nombre, 1)
        self.assertEqual(types["c"].libelle, "Partition musicale imprimée")
        self.assertEqual(statuts["1"].libelle, "Visible à l’OPAC")
        self.assertEqual(statuts["4"].nombre, 1)

    def test_criteres_actifs_et_onglet(self):
        form = self._form(
            {
                "auteur": "hugo",
                "site": str(self.site_1.pk),
                "type_notice": ["a"],
            }
        )
        self.assertTrue(form.is_valid())
        self.assertEqual(form.onglet_actif(), "exemplaire")
        criteres = {critere["nom"]: critere for critere in form.criteres_actifs()}
        self.assertIn("auteur", criteres)
        self.assertIn("site", criteres)
        self.assertIn("type_notice", criteres)
        self.assertEqual(criteres["site"]["valeur"], "Site A")


class VueRechercheAvanceeTest(JeuRechercheAvanceeMixin, TestCase):
    def setUp(self):
        self._creer_jeu()
        self.client = _client_connecte()

    def test_formulaire_affiche_onglets_champs_et_scripts(self):
        reponse = self.client.get("/catalogue/")
        self.assertEqual(reponse.status_code, 200)
        for attendu in (
            "data-recherche-avancee",
            'data-onglet-cible="notice"',
            'data-onglet-cible="editeur"',
            'data-onglet-cible="exemplaire"',
            'name="titre"',
            'name="auteur"',
            'name="categorie"',
            'name="editeur"',
            'name="collection"',
            'name="sous_collection"',
            'name="serie"',
            'name="type_notice"',
            'name="statut_notice"',
            'name="date_debut"',
            'name="site"',
            'name="type_exemplaire"',
            "Texte imprimé",
            "Visible à l’OPAC",
            "js/recherche-avancee.js",
            "js/suggestions-catalogue.js",
        ):
            with self.subTest(attendu=attendu):
                self.assertContains(reponse, attendu)

    def test_effacer_recherche_dans_entete_seulement_apres_recherche(self):
        reponse = self.client.get("/catalogue/")
        self.assertNotContains(reponse, "Effacer la recherche")
        reponse = self.client.get("/catalogue/", {"auteur": "hugo"})
        self.assertContains(reponse, "ml-auto inline-flex min-h-11 shrink-0")
        self.assertEqual(reponse.content.decode().count("Effacer la recherche"), 2)

    def test_resultats_sont_cibles_par_ancre_et_script(self):
        reponse = self.client.get("/catalogue/", {"q": "Hergé"})
        self.assertContains(reponse, 'action="/catalogue/#resultats-cible"')
        self.assertContains(reponse, 'id="resultats-cible"')
        self.assertContains(reponse, 'id="resultats"')
        self.assertContains(reponse, "scroll-mt-32")
        self.assertContains(reponse, "js/resultats-catalogue.js")

    def test_recherche_par_auteur(self):
        reponse = self.client.get("/catalogue/", {"auteur": "hugo"})
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Les Misérables")
        self.assertContains(reponse, "Le Tuteur")
        self.assertNotContains(reponse, "Titeuf, tome 1")
        self.assertContains(reponse, "Résultats de la recherche")
        self.assertContains(reponse, "Auteur : hugo")
        self.assertContains(reponse, "data-onglet-actif=\"notice\"")

    def test_recherche_par_exemplaire_et_onglet_actif(self):
        reponse = self.client.get(
            "/catalogue/", {"code_barres": "B2026", "site": self.site_1.pk}
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Le Tuteur")
        self.assertNotContains(reponse, "Les Misérables")
        self.assertContains(reponse, 'data-onglet-actif="exemplaire"')

    def test_recherche_simple_tous_champs_trouve_un_auteur(self):
        reponse = self.client.get("/catalogue/", {"q": "Hergé"})
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Titeuf, tome 1")
        self.assertContains(reponse, "Résultats pour « Hergé »")
        self.assertNotContains(reponse, "Aucun résultat")

    def test_aucun_resultat_avance_affiche_les_criteres(self):
        reponse = self.client.get("/catalogue/", {"auteur": "personne"})
        self.assertContains(reponse, "Aucune notice ne correspond à ces critères")
        self.assertContains(reponse, "Auteur : personne")
        self.assertNotContains(reponse, "Aucun résultat pour")

    def test_erreur_identifiant_est_affichee_sans_recherche(self):
        reponse = self.client.get("/catalogue/", {"identifiant": "abc"})
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Certains critères sont invalides")
        self.assertContains(reponse, "Identifiant numérique attendu")
        self.assertIsNone(reponse.context["page"])
        self.assertNotContains(reponse, "Résultats de la recherche")

    def test_pagination_conserve_les_criteres(self):
        compte = Compte.objects.get(username="lecteur-avance")
        compte.preferences.nb_per_page_search = 1
        compte.preferences.save(update_fields=["nb_per_page_search"])
        reponse = self.client.get("/catalogue/", {"type_notice": ["a", "c"]})
        self.assertContains(reponse, "type_notice=a")
        self.assertContains(reponse, "type_notice=c")
        self.assertContains(reponse, "page=2")

    def test_changement_de_mode_conserve_les_criteres(self):
        reponse = self.client.post(
            "/catalogue/",
            {
                "affichage": "cartes",
                "auteur": "hugo",
                "site": str(self.site_1.pk),
            },
        )
        self.assertEqual(reponse.status_code, 302)
        self.assertIn("auteur=hugo", reponse["Location"])
        self.assertIn(f"site={self.site_1.pk}", reponse["Location"])
        self.assertNotIn("affichage=", reponse["Location"])

    def test_requete_bornee_avec_cache_chaud(self):
        self.client.get("/catalogue/")
        with CaptureQueriesContext(connection) as requetes:
            reponse = self.client.get(
                "/catalogue/",
                {"auteur": "hugo", "categorie": "roman", "type_notice": ["a", "c"]},
            )
        self.assertEqual(reponse.status_code, 200)
        self.assertLessEqual(len(requetes), 18)
