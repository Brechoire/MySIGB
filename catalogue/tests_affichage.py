"""Tests des modes d'affichage de la page Catalogue."""
from django.db import connection
from django.test import Client, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from acces.utilitaires_tests import donner_acces
from accounts.models import Compte, Preferences
from catalogue.models import (
    Auteur,
    Collection,
    Editeur,
    Exemplaire,
    Notice,
    Responsabilite,
    Serie,
    TypeDocument,
)


def _client_connecte(username="lecteur-affichage"):
    compte = Compte.objects.create_user(username=username)
    compte.force_password_change = False
    compte.save(update_fields=["force_password_change"])
    donner_acces(compte, "catalogue_notices", "catalogue_exemplaires")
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

    def test_preferences_pas_creees_par_un_get(self):
        self.compte.preferences.delete()
        reponse = self._get()
        self.assertContains(reponse, 'data-affichage="tableau"')
        self.assertFalse(Preferences.objects.filter(compte=self.compte).exists())

    def test_changement_de_mode_cree_les_preferences_si_absentes(self):
        self.compte.preferences.delete()
        self.client.post(self.url, {"affichage": "cartes", "q": self.q})
        preferences = Preferences.objects.get(compte=self.compte)
        self.assertEqual(preferences.affichage_catalogue, "cartes")

    def test_taille_de_page_suit_la_preference_du_compte(self):
        self.compte.preferences.nb_per_page_search = 3
        self.compte.preferences.save(update_fields=["nb_per_page_search"])
        for identifiant in range(2, 7):
            Notice.objects.create(
                legacy_notice_id=identifiant,
                titre=f"Les Misérables {identifiant:03d}",
            )
        reponse = self._get()
        self.assertEqual(len(reponse.context["page"].object_list), 3)

    def test_taille_de_page_bornee_entre_1_et_100(self):
        self.compte.preferences.nb_per_page_search = 500
        self.compte.preferences.save(update_fields=["nb_per_page_search"])
        self.assertEqual(self._get().context["page"].paginator.per_page, 100)
        self.compte.preferences.nb_per_page_search = 0
        self.compte.preferences.save(update_fields=["nb_per_page_search"])
        self.assertEqual(self._get().context["page"].paginator.per_page, 20)

    def test_taille_de_page_par_defaut_20_pour_un_compte_connecte(self):
        for identifiant in range(2, 26):
            Notice.objects.create(
                legacy_notice_id=identifiant,
                titre=f"Les Misérables {identifiant:03d}",
            )
        reponse = self._get()
        self.assertEqual(reponse.context["page"].paginator.per_page, 20)
        self.assertEqual(len(reponse.context["page"].object_list), 20)
        self.assertContains(reponse, "Notices 1 à 20 sur 25 notices")

    def test_selecteur_taille_page_et_changement_memorise(self):
        contenu = self._get().content.decode()
        for taille in (10, 20, 50):
            with self.subTest(taille=taille):
                self.assertIn(f'name="par_page" value="{taille}"', contenu)
        self.assertRegex(
            contenu,
            r'<button[^>]*name="par_page"[^>]*value="20"[^>]*aria-pressed="true"',
        )
        self.assertRegex(
            contenu,
            r'<button[^>]*name="par_page"[^>]*value="10"[^>]*aria-pressed="false"',
        )
        reponse = self.client.post(
            self.url,
            {"par_page": "50", "q": self.q, "page": "2"},
        )
        self.assertRedirects(
            reponse,
            f"{self.url}?q=Mis%C3%A9rables#resultats",
            fetch_redirect_response=False,
        )
        self.compte.preferences.refresh_from_db()
        self.assertEqual(self.compte.preferences.nb_per_page_search, 50)

    def test_taille_page_invalide_est_ignoree(self):
        reponse = self.client.post(
            self.url, {"par_page": "7", "q": self.q}
        )
        self.assertEqual(reponse.status_code, 302)
        self.compte.preferences.refresh_from_db()
        self.assertEqual(self.compte.preferences.nb_per_page_search, 20)

    def test_taille_personnalisee_reste_proposee_dans_le_selecteur(self):
        self.compte.preferences.nb_per_page_search = 15
        self.compte.preferences.save(update_fields=["nb_per_page_search"])
        contenu = self._get().content.decode()
        self.assertIn('name="par_page" value="15"', contenu)
        self.assertRegex(
            contenu,
            r'<button[^>]*name="par_page"[^>]*value="15"[^>]*aria-pressed="true"',
        )

    def test_tableau_affiche_les_metadonnees_secondaires(self):
        type_livre = TypeDocument.objects.create(
            legacy_idtyp_doc=10, libelle="Roman jeunesse"
        )
        self.exemplaire.type_document = type_livre
        self.exemplaire.save(update_fields=["type_document"])
        serie = Serie.objects.create(legacy_serie_id=1, nom="Naruto")
        collection = Collection.objects.create(
            legacy_collection_id=1, nom="Folio"
        )
        self.notice.serie = serie
        self.notice.collection = collection
        self.notice.numero_volume = "12"
        self.notice.save()
        contenu = self._get().content.decode()
        tableau = contenu[contenu.index('data-presentation="tableau"'):]
        for attendu in (
            "Roman jeunesse",
            "Série Naruto",
            "Collection Folio",
            "Tome 12",
        ):
            with self.subTest(attendu=attendu):
                self.assertIn(attendu, tableau)

    def test_tableau_masque_la_ligne_secondaire_sans_metadonnees(self):
        contenu = self._get().content.decode()
        tableau = contenu[contenu.index('data-presentation="tableau"'):]
        self.assertNotIn("Série ", tableau)
        self.assertNotIn("Collection ", tableau)
        self.assertNotIn("Tome ", tableau)

    def test_compacte_affiche_les_metadonnees_secondaires(self):
        self.exemplaire.type_document = TypeDocument.objects.create(
            legacy_idtyp_doc=11, libelle="Manga"
        )
        self.exemplaire.save(update_fields=["type_document"])
        self.notice.serie = Serie.objects.create(
            legacy_serie_id=2, nom="Naruto"
        )
        self.notice.numero_volume = "3"
        self.notice.save()
        self._enregistrer_mode("compacte")
        reponse = self._get()
        for attendu in ("Manga", "Série Naruto", "Tome 3"):
            with self.subTest(attendu=attendu):
                self.assertContains(reponse, attendu)

    def test_pagination_numerotee_accessible(self):
        for identifiant in range(2, 26):
            Notice.objects.create(
                legacy_notice_id=identifiant,
                titre=f"Les Misérables {identifiant:03d}",
            )
        contenu = self._get().content.decode()
        self.assertIn('aria-current="page"', contenu)
        self.assertIn('aria-label="Page 2"', contenu)
        self.assertIn("page=2", contenu)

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
        self.assertEqual(contenu.count('aria-pressed="true"'), 2)
        self.assertEqual(contenu.count('aria-pressed="false"'), 4)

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

    def test_zone_resultats_garde_un_focus_visible(self):
        reponse = self._get()
        self.assertContains(reponse, 'id="resultats"')
        self.assertContains(reponse, 'tabindex="-1"')
        self.assertNotContains(reponse, "focus:outline-none")

    def test_zone_resultats_autorise_la_reduction_et_la_coupure(self):
        contenu = self._get().content.decode()
        self.assertIn('class="min-w-0 max-w-2xl flex-1"', contenu)
        self.assertIn(
            '<h2 id="resultats-titre" class="break-words">', contenu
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

    def test_cartes_affichent_couverture_ou_placeholder(self):
        self._enregistrer_mode("cartes")
        reponse = self._get()
        self.assertContains(reponse, "Pas de couverture")
        self.notice.couverture_url = "https://exemple.test/couverture.webp"
        self.notice.save(update_fields=["couverture_url"])
        reponse = self._get()
        self.assertContains(
            reponse, 'src="https://exemple.test/couverture.webp"'
        )
        self.assertContains(reponse, 'referrerpolicy="no-referrer"')

    def test_cartes_affichent_le_type_principal_par_bulletin(self):
        from catalogue.models import Bulletin

        bulletin = Bulletin.objects.create(
            legacy_bulletin_id=8, notice=self.notice, numero="2026-08"
        )
        type_dvd = TypeDocument.objects.create(
            legacy_idtyp_doc=64, libelle="DVD"
        )
        Exemplaire.objects.filter(legacy_expl_id=1).update(notice=None)
        Exemplaire.objects.create(
            legacy_expl_id=5,
            bulletin=bulletin,
            code_barres="B0008",
            type_document=type_dvd,
        )
        self._enregistrer_mode("cartes")
        reponse = self._get()
        self.assertContains(reponse, "DVD")
        self.assertContains(reponse, 'data-icone="film"')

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
        self.assertEqual(reponse.context["page"].object_list[0].type_principal, "Livre")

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
        contenu = reponse.content.decode()
        cartes = contenu[contenu.index('data-presentation="cartes"'):]
        for libelle in ("Éditeur", "Collection", "Tome", "Résumé"):
            with self.subTest(libelle=libelle):
                self.assertNotIn(libelle, cartes)

    def test_cartes_borne_le_nombre_de_requetes(self):
        self._enregistrer_mode("cartes")
        # Premier affichage : construit les facettes et options du formulaire.
        self._get()
        with CaptureQueriesContext(connection) as requetes:
            reponse = self._get()
        self.assertEqual(reponse.status_code, 200)
        # Page, annotations, permissions et contrôles de cache.
        self.assertLessEqual(len(requetes), 13)
