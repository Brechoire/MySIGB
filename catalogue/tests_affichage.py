"""Tests des modes d'affichage de la page Catalogue."""
from django.db import connection
from django.test import Client, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from accounts.models import Compte, Preferences
from catalogue.models import (
    Auteur,
    Collection,
    Editeur,
    Exemplaire,
    Notice,
    Responsabilite,
    TypeDocument,
)


def _client_connecte(username="lecteur-affichage"):
    compte = Compte.objects.create_user(username=username)
    compte.force_password_change = False
    compte.save(update_fields=["force_password_change"])
    client = Client()
    client.force_login(compte)
    return client, compte


class AffichageCatalogueTest(TestCase):
    def setUp(self):
        self.client, self.compte = _client_connecte()
        self.url = reverse("catalogue:index")
        self.q = "Misérables"
        self.notice = Notice.objects.create(
            legacy_notice_id=1,
            titre="Les Misérables",
            annee="1862",
            code="978-2-1234-5678-9",
        )
        auteur = Auteur.objects.create(legacy_author_id=1, nom="Hugo, Victor")
        Responsabilite.objects.create(
            notice=self.notice, auteur=auteur, fonction="070", ordre=1
        )
        self.exemplaire = Exemplaire.objects.create(
            legacy_expl_id=1, notice=self.notice, code_barres="000123"
        )
    def _get(self):
        return self.client.get(self.url, {"q": self.q})

    def _enregistrer_mode(self, mode):
        self.compte.preferences.affichage_catalogue = mode
        self.compte.preferences.save(update_fields=["affichage_catalogue"])

    def test_mode_tableau_par_defaut(self):
        reponse = self._get()
        self.assertContains(reponse, 'data-affichage="tableau"')
        self.assertContains(reponse, 'data-presentation="tableau"')
        self.assertContains(reponse, "<table")

    def test_mode_cartes_rendu(self):
        self._enregistrer_mode("cartes")
        reponse = self._get()
        self.assertContains(reponse, 'data-affichage="cartes"')
        self.assertContains(reponse, 'data-presentation="cartes"')
        self.assertContains(reponse, "<article")
        self.assertNotContains(reponse, "<table")

    def test_mode_compacte_rendu(self):
        self._enregistrer_mode("compacte")
        reponse = self._get()
        self.assertContains(reponse, 'data-affichage="compacte"')
        self.assertContains(reponse, 'data-presentation="compacte"')
        self.assertContains(reponse, "<ul")
        self.assertNotContains(reponse, "<table")

    def test_changement_de_mode_est_memorise(self):
        reponse = self.client.post(
            self.url, {"affichage": "cartes", "q": self.q}
        )
        self.assertRedirects(
            reponse,
            f"{self.url}?q=Mis%C3%A9rables#resultats",
            fetch_redirect_response=False,
        )
        self.compte.preferences.refresh_from_db()
        self.assertEqual(self.compte.preferences.affichage_catalogue, "cartes")
        self.assertContains(self._get(), 'data-affichage="cartes"')

    def test_mode_memorise_pour_le_compte_sur_un_autre_client(self):
        self.client.post(self.url, {"affichage": "compacte", "q": self.q})
        autre_client = Client()
        autre_client.force_login(self.compte)
        reponse = autre_client.get(self.url, {"q": self.q})
        self.assertContains(reponse, 'data-affichage="compacte"')

    def test_mode_invalide_est_ignore(self):
        self.client.post(self.url, {"affichage": "mosaique", "q": self.q})
        self.compte.preferences.refresh_from_db()
        self.assertEqual(self.compte.preferences.affichage_catalogue, "tableau")

    def test_mode_stocke_invalide_retombe_sur_tableau(self):
        preferences = self.compte.preferences
        preferences.affichage_catalogue = "mosaique"
        preferences.save(update_fields=["affichage_catalogue"])
        reponse = self._get()
        self.assertContains(reponse, 'data-affichage="tableau"')

    def test_preferences_creees_si_absentes(self):
        self.compte.preferences.delete()
        reponse = self._get()
        self.assertContains(reponse, 'data-affichage="tableau"')
        self.assertTrue(Preferences.objects.filter(compte=self.compte).exists())

    def test_changement_ignore_une_page_invalide(self):
        reponse = self.client.post(
            self.url,
            {"affichage": "cartes", "q": self.q, "page": "abc"},
        )
        self.assertEqual(reponse.status_code, 302)
        self.assertIn("q=Mis%C3%A9rables", reponse["Location"])
        self.assertNotIn("page=", reponse["Location"])

    def test_changement_conserve_recherche_et_page(self):
        for identifiant in range(2, 23):
            Notice.objects.create(
                legacy_notice_id=identifiant,
                titre=f"Les Misérables {identifiant:03d}",
            )
        reponse = self.client.post(
            self.url,
            {"affichage": "cartes", "q": self.q, "page": "2"},
        )
        self.assertEqual(reponse.status_code, 302)
        self.assertIn("q=Mis%C3%A9rables", reponse["Location"])
        self.assertIn("page=2", reponse["Location"])

    def test_selecteur_avec_icones_et_libelles(self):
        contenu = self._get().content.decode()
        for mode, libelle, icone in (
            ("tableau", "Tableau", "tableau"),
            ("cartes", "Cartes", "cartes"),
            ("compacte", "Compacte", "compacte"),
        ):
            with self.subTest(mode=mode):
                self.assertIn(f'data-mode="{mode}"', contenu)
                self.assertIn(f'data-icone="{icone}"', contenu)
                self.assertIn(libelle, contenu)
        self.assertIn('id="affichage-label"', contenu)
        self.assertIn('aria-labelledby="affichage-label"', contenu)
        self.assertEqual(contenu.count('aria-pressed="true"'), 1)
        self.assertEqual(contenu.count('aria-pressed="false"'), 2)

    def test_mode_actif_est_annonce_dans_le_selecteur(self):
        contenu = self._get().content.decode()
        self.assertRegex(
            contenu,
            r'<button[^>]*data-mode="tableau"[^>]*aria-pressed="true"',
        )
        self.assertRegex(
            contenu,
            r'<button[^>]*data-mode="cartes"[^>]*aria-pressed="false"',
        )
        self.assertRegex(
            contenu,
            r'<button[^>]*data-mode="compacte"[^>]*aria-pressed="false"',
        )

    def test_selecteur_absent_sans_resultat(self):
        reponse = self.client.get(self.url, {"q": "introuvable"})
        self.assertNotContains(reponse, 'id="affichage-label"')
        reponse = self.client.get(self.url)
        self.assertNotContains(reponse, 'id="affichage-label"')

    def test_zone_resultats_sans_anneau_de_focus(self):
        contenu = self._get().content.decode()
        self.assertRegex(
            contenu,
            r'<section id="resultats"[^>]*class="focus:outline-none"',
        )

    def test_cartes_affichent_auteur_annee_code_et_exemplaires(self):
        self._enregistrer_mode("cartes")
        reponse = self._get()
        self.assertContains(reponse, "Hugo, Victor")
        self.assertContains(reponse, "1862")
        self.assertContains(reponse, "978-2-1234-5678-9")
        self.assertContains(reponse, "1 exemplaire")

    def test_compacte_affiche_titre_auteur_annee_et_exemplaires(self):
        self._enregistrer_mode("compacte")
        reponse = self._get()
        self.assertContains(reponse, "Les Misérables")
        self.assertContains(reponse, "Hugo, Victor")
        self.assertContains(reponse, "1862")
        self.assertContains(reponse, "1 exemplaire")

    def test_cartes_explicitent_les_metadonnees(self):
        self._enregistrer_mode("cartes")
        reponse = self._get()
        for libelle in ("Auteur(s)", "Année", "ISBN/ISSN"):
            with self.subTest(libelle=libelle):
                self.assertContains(reponse, libelle)

    def test_cartes_affichent_le_type_principal_et_son_icone(self):
        type_dvd = TypeDocument.objects.create(
            legacy_idtyp_doc=63, libelle="DVD"
        )
        self.exemplaire.type_document = type_dvd
        self.exemplaire.save(update_fields=["type_document"])
        self._enregistrer_mode("cartes")
        reponse = self._get()
        self.assertContains(reponse, "DVD")
        self.assertContains(reponse, 'data-icone="film"')

    def test_cartes_choisissent_le_type_le_plus_frequent(self):
        type_livre = TypeDocument.objects.create(
            legacy_idtyp_doc=42, libelle="Livre"
        )
        type_dvd = TypeDocument.objects.create(
            legacy_idtyp_doc=63, libelle="DVD"
        )
        self.exemplaire.type_document = type_livre
        self.exemplaire.save(update_fields=["type_document"])
        Exemplaire.objects.create(
            legacy_expl_id=2,
            notice=self.notice,
            code_barres="000124",
            type_document=type_livre,
        )
        Exemplaire.objects.create(
            legacy_expl_id=3,
            notice=self.notice,
            code_barres="000125",
            type_document=type_dvd,
        )
        self._enregistrer_mode("cartes")
        reponse = self._get()
        self.assertContains(reponse, "Livre")
        self.assertContains(reponse, 'data-icone="livre"')
        self.assertNotContains(reponse, "DVD")

    def test_cartes_affichent_editeur_collection_tome_et_resume(self):
        editeur = Editeur.objects.create(legacy_ed_id=1, nom="Glénat")
        collection = Collection.objects.create(
            legacy_collection_id=1, nom="Titeuf"
        )
        self.notice.editeur_1 = editeur
        self.notice.collection = collection
        self.notice.numero_volume = "42"
        self.notice.resume = "Un résumé unique pour la carte."
        self.notice.save()
        self._enregistrer_mode("cartes")
        reponse = self._get()
        for texte in (
            "Éditeur",
            "Glénat",
            "Collection",
            "Titeuf",
            "Tome",
            "42",
            "Résumé",
            "Un résumé unique pour la carte.",
        ):
            with self.subTest(texte=texte):
                self.assertContains(reponse, texte)

    def test_cartes_masquent_les_lignes_sans_donnees(self):
        self._enregistrer_mode("cartes")
        reponse = self._get()
        for libelle in ("Éditeur", "Collection", "Tome", "Résumé"):
            with self.subTest(libelle=libelle):
                self.assertNotContains(reponse, libelle)

    def test_cartes_borne_le_nombre_de_requetes(self):
        self._enregistrer_mode("cartes")
        with CaptureQueriesContext(connection) as requetes:
            reponse = self._get()
        self.assertEqual(reponse.status_code, 200)
        self.assertLessEqual(len(requetes), 8)
