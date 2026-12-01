"""Tests de l'app catalogue : modèles miroirs PMB (jeu synthétique uniquement)."""
from django.db import IntegrityError, connection, transaction
from django.test import Client, TestCase
from django.test.utils import CaptureQueriesContext

from accounts.models import Compte
from catalogue.models import (
    Auteur,
    Categorie,
    Editeur,
    Exemplaire,
    Notice,
    NoticeCategorie,
    Responsabilite,
    Section,
    Site,
    TypeDocument,
)


class NoticeTest(TestCase):
    def test_identifiant_pmb_conserve(self):
        notice = Notice.objects.create(legacy_notice_id=140577, titre="Les Misérables")
        self.assertEqual(Notice.objects.get(pk=notice.pk).legacy_notice_id, 140577)
        self.assertEqual(str(notice), "Les Misérables")

    def test_identifiant_pmb_unique(self):
        Notice.objects.create(legacy_notice_id=1, titre="Un")
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Notice.objects.create(legacy_notice_id=1, titre="Deux")

    def test_titre_parent_optionnel(self):
        mere = Notice.objects.create(legacy_notice_id=1, titre="Série")
        fille = Notice.objects.create(legacy_notice_id=2, titre="Tome 1", titre_parent=mere)
        self.assertEqual(fille.titre_parent, mere)
        self.assertEqual(mere.sous_notices.get(), fille)

    def test_typdoc_conserve_le_code_deux_caracteres(self):
        notice = Notice.objects.create(legacy_notice_id=3, titre="CD", typdoc="b")
        self.assertEqual(notice.typdoc, "b")


class ExemplaireTest(TestCase):
    def setUp(self):
        self.notice = Notice.objects.create(legacy_notice_id=10, titre="Notice")
        self.type_doc = TypeDocument.objects.create(legacy_idtyp_doc=1, libelle="Livre")

    def test_code_barres_garde_les_zeros_initiaux(self):
        exemplaire = Exemplaire.objects.create(
            legacy_expl_id=1, notice=self.notice, code_barres="000123", type_document=self.type_doc
        )
        self.assertEqual(Exemplaire.objects.get(pk=exemplaire.pk).code_barres, "000123")

    def test_code_barres_unique(self):
        Exemplaire.objects.create(legacy_expl_id=1, notice=self.notice, code_barres="000123")
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Exemplaire.objects.create(legacy_expl_id=2, notice=self.notice, code_barres="000123")

    def test_plusieurs_exemplaires_sans_code_barres(self):
        Exemplaire.objects.create(legacy_expl_id=1, notice=self.notice, code_barres=None)
        Exemplaire.objects.create(legacy_expl_id=2, notice=self.notice, code_barres=None)
        self.assertEqual(Exemplaire.objects.filter(code_barres__isnull=True).count(), 2)

    def test_exemplaire_sans_notice_mais_avec_bulletin(self):
        from catalogue.models import Bulletin

        bulletin = Bulletin.objects.create(legacy_bulletin_id=1, numero="2024-01")
        exemplaire = Exemplaire.objects.create(
            legacy_expl_id=3, bulletin=bulletin, code_barres="B0001"
        )
        self.assertIsNone(exemplaire.notice)
        self.assertEqual(bulletin.exemplaires.get(), exemplaire)


class ResponsabiliteTest(TestCase):
    def test_doublon_metier_refuse(self):
        notice = Notice.objects.create(legacy_notice_id=1, titre="Notice")
        auteur = Auteur.objects.create(legacy_author_id=1, nom="Hugo, Victor")
        Responsabilite.objects.create(notice=notice, auteur=auteur, fonction="070", ordre=1)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Responsabilite.objects.create(notice=notice, auteur=auteur, fonction="070", ordre=1)

    def test_meme_auteur_avec_fonction_differente_accepte(self):
        notice = Notice.objects.create(legacy_notice_id=2, titre="Notice")
        auteur = Auteur.objects.create(legacy_author_id=2, nom="Hugo, Victor")
        Responsabilite.objects.create(notice=notice, auteur=auteur, fonction="070", ordre=1)
        Responsabilite.objects.create(notice=notice, auteur=auteur, fonction="440", ordre=2)
        self.assertEqual(notice.responsabilites.count(), 2)


class NoticeCategorieTest(TestCase):
    def test_relation_unique_par_vedette(self):
        notice = Notice.objects.create(legacy_notice_id=1, titre="Notice")
        categorie = Categorie.objects.create(legacy_num_noeud=5, libelle="Roman")
        NoticeCategorie.objects.create(notice=notice, categorie=categorie, num_vedette=1)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                NoticeCategorie.objects.create(notice=notice, categorie=categorie, num_vedette=1)

    def test_acces_many_to_many(self):
        notice = Notice.objects.create(legacy_notice_id=2, titre="Notice")
        categorie = Categorie.objects.create(legacy_num_noeud=6, libelle="Poésie")
        NoticeCategorie.objects.create(notice=notice, categorie=categorie, num_vedette=1)
        self.assertEqual(list(notice.categories.all()), [categorie])


class ReferentielsTest(TestCase):
    def test_editeur_str(self):
        self.assertEqual(str(Editeur.objects.create(legacy_ed_id=1, nom="Gallimard")), "Gallimard")

    def test_type_document_durees(self):
        type_doc = TypeDocument.objects.create(legacy_idtyp_doc=2, libelle="DVD")
        self.assertEqual(type_doc.duree_pret, 31)
        self.assertEqual(type_doc.duree_resa, 15)


def _client_connecte(username="lecteur"):
    compte = Compte.objects.create_user(username=username)
    compte.force_password_change = False
    compte.save()
    client = Client()
    client.force_login(compte)
    return client


class CatalogueVuesTest(TestCase):
    def setUp(self):
        self.client = _client_connecte()
        self.notice = Notice.objects.create(
            legacy_notice_id=1,
            titre="Les Misérables",
            code="978-2-1234-5678-9",
            annee="1862",
            typdoc="a",
        )

    def test_liste_necessite_connexion(self):
        reponse = Client().get("/catalogue/")
        self.assertEqual(reponse.status_code, 302)
        self.assertIn("/comptes/connexion/", reponse["Location"])

    def test_liste_affiche_les_notices_et_le_nombre_d_exemplaires(self):
        Exemplaire.objects.create(legacy_expl_id=1, notice=self.notice, code_barres="000123")
        Exemplaire.objects.create(legacy_expl_id=2, notice=self.notice, code_barres="000124")
        reponse = self.client.get("/catalogue/")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Les Misérables")
        self.assertContains(reponse, "1862")
        self.assertContains(reponse, 'href="/catalogue/1/"')
        self.assertContains(reponse, "<table")
        self.assertContains(reponse, ">2</span>")

    def test_recherche_par_fragment_de_titre(self):
        Notice.objects.create(legacy_notice_id=2, titre="Notre-Dame de Paris")
        reponse = self.client.get("/catalogue/?q=Notre-Dame")
        self.assertContains(reponse, "Notre-Dame de Paris")
        self.assertNotContains(reponse, "Les Misérables")

    def test_recherche_par_code(self):
        Notice.objects.create(legacy_notice_id=3, titre="Autre", code="2-070-01234-5")
        reponse = self.client.get("/catalogue/?q=2-070-01234")
        self.assertContains(reponse, "Autre")
        self.assertNotContains(reponse, "Les Misérables")

    def test_pagination_limite_a_20_par_page(self):
        for i in range(2, 23):
            Notice.objects.create(legacy_notice_id=i, titre=f"Notice {i:03d}")
        reponse = self.client.get("/catalogue/")
        self.assertContains(reponse, "page=2")

    def test_fiche_affiche_auteurs_categories_et_exemplaires(self):
        auteur = Auteur.objects.create(legacy_author_id=1, nom="Hugo, Victor")
        Responsabilite.objects.create(notice=self.notice, auteur=auteur, fonction="070", ordre=1)
        categorie = Categorie.objects.create(legacy_num_noeud=10, libelle="Roman français")
        NoticeCategorie.objects.create(notice=self.notice, categorie=categorie, num_vedette=1)
        site = Site.objects.create(legacy_idlocation=5, libelle="Médiathèque Antoon Krings")
        section = Section.objects.create(legacy_idsection=1, libelle="Fiction adulte")
        Exemplaire.objects.create(
            legacy_expl_id=1, notice=self.notice, code_barres="000123",
            cote="R HUGO", site=site, section=section,
        )
        reponse = self.client.get("/catalogue/1/")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Hugo, Victor")
        self.assertContains(reponse, "Roman français")
        self.assertContains(reponse, "000123")
        self.assertContains(reponse, "R HUGO")
        self.assertContains(reponse, "Médiathèque Antoon Krings")
        self.assertContains(reponse, "Fiction adulte")

    def test_fiche_inexistante_repond_404(self):
        reponse = self.client.get("/catalogue/999/")
        self.assertEqual(reponse.status_code, 404)

    def test_fiche_ne_requete_pas_par_categorie(self):
        for noeud, libelle in ((20, "Roman"), (21, "Poésie"), (22, "Théâtre")):
            categorie = Categorie.objects.create(legacy_num_noeud=noeud, libelle=libelle)
            NoticeCategorie.objects.create(notice=self.notice, categorie=categorie, num_vedette=1)
        with CaptureQueriesContext(connection) as requetes:
            self.client.get("/catalogue/1/")
        # 8 requêtes attendues : session, utilisateur, identité du réseau,
        # notice, 3 préchargements vides (responsabilités, bulletins,
        # exemplaires) et catégories préchargées.
        self.assertLessEqual(len(requetes), 8)

    def test_liste_exemplaires_recherche_par_code_barres(self):
        Exemplaire.objects.create(legacy_expl_id=1, notice=self.notice, code_barres="000123", cote="R HUGO")
        Exemplaire.objects.create(legacy_expl_id=2, notice=self.notice, code_barres="000456", cote="R ZOLA")
        reponse = self.client.get("/catalogue/exemplaires/?q=000456")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "000456")
        self.assertNotContains(reponse, "000123")

    def test_liste_vide_affiche_un_message(self):
        Notice.objects.all().delete()
        reponse = self.client.get("/catalogue/")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Aucune notice")

    def test_lien_catalogue_present_header_et_footer(self):
        reponse = self.client.get("/")
        contenu = reponse.content.decode()
        # Le header, le footer et les accès rapides de l'accueil pointent
        # vers le catalogue.
        self.assertGreaterEqual(contenu.count('href="/catalogue/"'), 2)


class CatalogueDesignTest(TestCase):
    def setUp(self):
        self.client = _client_connecte(username="design")

    def test_index_hero_recherche_et_resultats(self):
        Notice.objects.create(legacy_notice_id=1, titre="Les Misérables")
        reponse = self.client.get("/catalogue/")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, 'id="catalogue-titre"')
        self.assertContains(reponse, 'role="search"')
        self.assertContains(reponse, 'id="resultats-titre"')
        self.assertContains(reponse, "Consulter les exemplaires")
        self.assertContains(reponse, "Les Misérables")

    def test_index_rappelle_la_recherche_et_propose_effacer(self):
        Notice.objects.create(legacy_notice_id=1, titre="Les Misérables")
        Notice.objects.create(legacy_notice_id=2, titre="Notre-Dame de Paris")
        reponse = self.client.get("/catalogue/?q=Mis%C3%A9rables")
        self.assertContains(reponse, "1 résultat")
        self.assertContains(reponse, "Les Misérables")
        self.assertContains(reponse, "Effacer")
        self.assertContains(reponse, 'href="/catalogue/"')
        self.assertNotContains(reponse, "Notre-Dame de Paris")

    def test_index_etat_vide_avec_recherche(self):
        Notice.objects.create(legacy_notice_id=1, titre="Les Misérables")
        reponse = self.client.get("/catalogue/?q=Introuvable")
        self.assertContains(reponse, "Aucun résultat")
        self.assertContains(reponse, "Aucune notice ne correspond")
        self.assertContains(reponse, "Effacer la recherche")

    def test_index_etat_vide_sans_recherche(self):
        Notice.objects.all().delete()
        reponse = self.client.get("/catalogue/")
        self.assertContains(reponse, "Catalogue vide")
        self.assertContains(reponse, "Aucune notice")

    def test_exemplaires_hero_et_etat_vide(self):
        reponse = self.client.get("/catalogue/exemplaires/")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, 'id="exemplaires-titre"')
        self.assertContains(reponse, 'role="search"')
        self.assertContains(reponse, "Aucun exemplaire")
        self.assertContains(reponse, "Retour au catalogue")

    def test_detail_fil_ariane_et_sections(self):
        auteur = Auteur.objects.create(legacy_author_id=1, nom="Hugo, Victor")
        notice = Notice.objects.create(legacy_notice_id=1, titre="Les Misérables")
        Responsabilite.objects.create(notice=notice, auteur=auteur, fonction="070", ordre=1)
        reponse = self.client.get("/catalogue/1/")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Fil d'Ariane")
        self.assertContains(reponse, 'id="notice-titre"')
        self.assertContains(reponse, "Hugo, Victor")
        for section in ("Notice", "Auteurs", "Catégories", "Exemplaires"):
            self.assertContains(reponse, section)
        self.assertContains(reponse, "Retour au catalogue")

