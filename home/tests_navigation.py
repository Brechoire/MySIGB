"""Navigation par modules : onglets du header, sidebar et droits d'accès."""
import re

from django.test import Client, TestCase
from django.urls import reverse

from acces.utilitaires_tests import donner_acces
from accounts.models import Compte

TOUTES_LES_PAGES = (
    "catalogue_notices",
    "catalogue_exemplaires",
    "paniers_consultation",
    "adherents_lecteurs",
    "prets_consultation",
    "periodiques_circulation",
    "suivi_travaux",
)


def _client(
    staff=False,
    username="lecteur",
    superuser=False,
    acces=(),
):
    compte = Compte.objects.create_user(username=username)
    compte.force_password_change = False
    compte.is_staff = staff
    compte.is_superuser = superuser
    compte.save()
    if acces and not superuser:
        donner_acces(compte, *acces)
    client = Client()
    client.force_login(compte)
    return client


def _labels_liens(navigation):
    return [
        lien["label"]
        for groupe in navigation["sidebar_groupes"]
        for lien in groupe["liens"]
    ]


class NavigationModulesTest(TestCase):
    def test_accueil_sans_groupe_sidebar_accueil(self):
        reponse = _client().get("/")
        self.assertEqual(reponse.status_code, 200)
        navigation = reponse.context["navigation"]
        self.assertEqual(navigation["module_actif"], "accueil")
        self.assertEqual(
            [module["label"] for module in navigation["modules"]],
            ["Accueil"],
        )
        self.assertEqual(
            [groupe["titre"] for groupe in navigation["sidebar_groupes"]],
            ["Tableau de bord"],
        )
        labels = _labels_liens(navigation)
        for attendu in (
            "Vue d'ensemble",
            "Structures enregistrées",
            "Fonctionnalités",
        ):
            self.assertIn(attendu, labels)
        self.assertNotIn("Suivi des travaux", labels)
        self.assertNotIn("Administration", labels)
        self.assertContains(reponse, "<aside")

    def test_accueil_avec_toutes_les_pages(self):
        reponse = _client(acces=TOUTES_LES_PAGES).get("/")
        navigation = reponse.context["navigation"]
        self.assertEqual(
            [module["label"] for module in navigation["modules"]],
            ["Accueil", "Catalogue", "Circulation", "Suivi"],
        )
        self.assertIn("Suivi des travaux", _labels_liens(navigation))
        self.assertNotIn("Administration", _labels_liens(navigation))

    def test_accueil_staff_ne_voit_pas_le_module_administration(self):
        reponse = _client(staff=True).get("/")
        navigation = reponse.context["navigation"]
        self.assertEqual(
            [module["label"] for module in navigation["modules"]],
            ["Accueil"],
        )
        labels = _labels_liens(navigation)
        self.assertNotIn("Administration", labels)
        self.assertNotContains(reponse, 'href="/administration/"')

    def test_accueil_superuser_voit_le_module_administration(self):
        reponse = _client(staff=True, username="root", superuser=True).get("/")
        navigation = reponse.context["navigation"]
        self.assertEqual(
            [module["label"] for module in navigation["modules"]],
            ["Accueil", "Catalogue", "Circulation", "Suivi", "Administration"],
        )
        self.assertIn("Administration", _labels_liens(navigation))

    def test_connexion_sans_navigation(self):
        reponse = Client().get("/comptes/connexion/")
        self.assertEqual(reponse.context["navigation"]["modules"], [])
        self.assertNotContains(reponse, "<aside")
        self.assertNotContains(reponse, "Tableau de bord")

    def test_changement_mot_de_passe_sans_navigation(self):
        client = _client()
        reponse = client.get("/comptes/mot-de-passe/")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.context["navigation"]["modules"], [])
        self.assertNotContains(reponse, "<aside")

    def test_catalogue_module_actif_et_sidebar(self):
        reponse = _client(acces=TOUTES_LES_PAGES).get("/catalogue/")
        navigation = reponse.context["navigation"]
        self.assertEqual(navigation["module_actif"], "catalogue")
        recherche = navigation["sidebar_groupes"][0]
        self.assertEqual(recherche["titre"], "Recherche")
        self.assertTrue(recherche["ouvert"])
        self.assertEqual(
            [lien["label"] for lien in recherche["liens"]],
            ["Notices", "Exemplaires", "Périodiques"],
        )
        self.assertTrue(recherche["liens"][0]["actif"])
        self.assertFalse(recherche["liens"][1]["actif"])
        documents = next(
            groupe
            for groupe in navigation["sidebar_groupes"]
            if groupe["titre"] == "Documents"
        )
        nouvelle_notice = documents["liens"][0]
        self.assertTrue(nouvelle_notice["a_venir"])
        self.assertIsNone(nouvelle_notice["url"])
        self.assertContains(reponse, "Recherche")
        self.assertContains(reponse, "Menu Catalogue")

    def test_catalogue_exemplaires_active_le_bon_lien(self):
        reponse = _client(acces=TOUTES_LES_PAGES).get("/catalogue/exemplaires/")
        recherche = reponse.context["navigation"]["sidebar_groupes"][0]
        self.assertFalse(recherche["liens"][0]["actif"])
        self.assertTrue(recherche["liens"][1]["actif"])

    def test_catalogue_fiche_auteur_active_le_lien_notices(self):
        from catalogue.models import Auteur

        Auteur.objects.create(legacy_author_id=1, nom="Hugo, Victor")
        reponse = _client(acces=TOUTES_LES_PAGES).get("/catalogue/auteurs/1/")
        self.assertEqual(reponse.status_code, 200)
        navigation = reponse.context["navigation"]
        self.assertEqual(navigation["module_actif"], "catalogue")
        recherche = navigation["sidebar_groupes"][0]
        self.assertTrue(recherche["liens"][0]["actif"])
        self.assertFalse(recherche["liens"][1]["actif"])

    def test_catalogue_notices_seul_masque_exemplaires(self):
        client = _client(acces=("catalogue_notices",))
        accueil = client.get("/")
        modules = {module["id"]: module for module in accueil.context["navigation"]["modules"]}
        self.assertEqual(modules["catalogue"]["url"], "/catalogue/")
        reponse = client.get("/catalogue/")
        self.assertEqual(reponse.status_code, 200)
        recherche = reponse.context["navigation"]["sidebar_groupes"][0]
        self.assertEqual(
            [lien["label"] for lien in recherche["liens"]],
            ["Notices", "Périodiques"],
        )
        self.assertNotContains(reponse, 'href="/catalogue/exemplaires/"')

    def test_exemplaires_seul_dirige_vers_exemplaires(self):
        client = _client(acces=("catalogue_exemplaires",))
        accueil = client.get("/")
        modules = {module["id"]: module for module in accueil.context["navigation"]["modules"]}
        self.assertEqual(modules["catalogue"]["url"], "/catalogue/exemplaires/")
        self.assertContains(accueil, 'href="/catalogue/exemplaires/"')
        self.assertNotContains(accueil, 'href="/catalogue/"')
        reponse = client.get("/catalogue/exemplaires/")
        self.assertEqual(reponse.status_code, 200)
        navigation = reponse.context["navigation"]
        self.assertEqual(navigation["module_actif"], "catalogue")
        recherche = navigation["sidebar_groupes"][0]
        self.assertEqual(
            [lien["label"] for lien in recherche["liens"]],
            ["Exemplaires"],
        )
        self.assertNotContains(reponse, 'href="/catalogue/"')

    def test_panier_lien_visible_et_actif_avec_permission(self):
        client = _client(acces=("catalogue_exemplaires", "paniers_consultation"))
        reponse = client.get("/paniers/")
        self.assertEqual(reponse.status_code, 200)
        navigation = reponse.context["navigation"]
        self.assertEqual(navigation["module_actif"], "catalogue")
        panier = next(
            groupe
            for groupe in navigation["sidebar_groupes"]
            if groupe["titre"] == "Panier"
        )
        self.assertTrue(panier["ouvert"])
        self.assertEqual(
            [lien["label"] for lien in panier["liens"]],
            ["Voir le panier"],
        )
        self.assertEqual(panier["liens"][0]["url"], "/paniers/")
        self.assertTrue(panier["liens"][0]["actif"])

    def test_panier_lien_masque_sans_permission(self):
        reponse = _client(acces=("catalogue_exemplaires",)).get(
            "/catalogue/exemplaires/"
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertNotContains(reponse, 'href="/paniers/"')
        self.assertNotContains(reponse, "Voir le panier")

    def test_compte_limite_aux_paniers_accede_au_module_catalogue(self):
        reponse = _client(acces=("paniers_consultation",)).get("/")
        modules = {
            module["id"]: module
            for module in reponse.context["navigation"]["modules"]
        }
        self.assertEqual(modules["catalogue"]["url"], "/paniers/")
        self.assertContains(reponse, 'href="/paniers/"')
        self.assertNotContains(reponse, "pas encore accès aux pages fonctionnelles")

    def test_sans_droit_aucun_lien_fonctionnel_dans_pied_de_page(self):
        reponse = _client().get("/")
        contenu = reponse.content.decode()
        self.assertNotContains(reponse, 'href="/catalogue/"')
        self.assertNotContains(reponse, 'href="/suivi/"')
        self.assertIn("pas encore accès aux pages fonctionnelles", contenu)

    def test_fiche_compte_reste_dans_le_module_accueil(self):
        Compte.objects.create_user(username="jdupont")
        reponse = _client(staff=True).get("/comptes/jdupont/")
        self.assertEqual(reponse.context["navigation"]["module_actif"], "accueil")

    def test_circulation_sidebar_ordre_et_liens(self):
        reponse = _client(acces=TOUTES_LES_PAGES).get("/adherents/")
        navigation = reponse.context["navigation"]
        self.assertEqual(navigation["module_actif"], "circulation")
        self.assertEqual(
            [module["label"] for module in navigation["modules"]],
            ["Accueil", "Catalogue", "Circulation", "Suivi"],
        )
        groupe = navigation["sidebar_groupes"][0]
        self.assertEqual(groupe["titre"], "Prêt")
        self.assertTrue(groupe["ouvert"])
        self.assertEqual(
            [lien["label"] for lien in groupe["liens"]],
            [
                "Recherche emprunteur",
                "Prêts en cours",
                "Retards",
                "Médiathèques",
            ],
        )
        self.assertTrue(groupe["liens"][0]["actif"])
        self.assertEqual(groupe["liens"][1]["url"], "/prets/")
        self.assertEqual(groupe["liens"][2]["url"], "/prets/retards/")
        periodiques = navigation["sidebar_groupes"][1]
        self.assertEqual(periodiques["titre"], "Périodiques")
        self.assertEqual(
            [lien["label"] for lien in periodiques["liens"]],
            ["Circulation des périodiques"],
        )
        self.assertEqual(periodiques["liens"][0]["url"], "/periodiques/circulation/")
        self.assertFalse(periodiques["liens"][0]["actif"])

    def test_suivi_module_actif_et_sidebar(self):
        reponse = _client(acces=("suivi_travaux",)).get("/suivi/")
        navigation = reponse.context["navigation"]
        self.assertEqual(navigation["module_actif"], "suivi")
        travaux = navigation["sidebar_groupes"][0]
        self.assertEqual(travaux["titre"], "Travaux")
        self.assertTrue(travaux["ouvert"])
        self.assertEqual(
            [lien["label"] for lien in travaux["liens"]],
            ["Vue d'ensemble", "Dernier plan", "Historique"],
        )
        self.assertTrue(travaux["liens"][0]["actif"])


class AdministrationNavigationTest(TestCase):
    def test_staff_non_superuser_recoit_403_sur_administration(self):
        client = _client(staff=True, username="chef")
        reponse = client.get("/administration/")
        self.assertEqual(reponse.status_code, 403)
        self.assertContains(reponse, "Accès refusé", status_code=403)

    def test_anonyme_redirige_vers_la_connexion(self):
        reponse = Client().get("/administration/")
        self.assertRedirects(
            reponse,
            "/comptes/connexion/?next=/administration/",
            fetch_redirect_response=False,
        )

    def test_superuser_voit_les_liens_superuser(self):
        reponse = _client(
            staff=True, username="root", superuser=True
        ).get("/administration/")
        self.assertEqual(reponse.status_code, 200)
        navigation = reponse.context["navigation"]
        labels = _labels_liens(navigation)
        gestion = navigation["sidebar_groupes"][0]
        self.assertEqual(gestion["titre"], "Gestion")
        self.assertEqual(
            [lien["label"] for lien in gestion["liens"]],
            [
                "Vue d'ensemble",
                "Comptes structures",
                "Groupes et permissions",
                "Localisations des comptes",
                "Paniers PMB en attente",
                "Paramètres des retards",
                "Personnalisation",
            ],
        )
        self.assertTrue(gestion["liens"][0]["actif"])
        self.assertIn("Comptes structures", labels)
        self.assertIn("Groupes et permissions", labels)
        self.assertIn("Localisations des comptes", labels)
        self.assertIn("Paniers PMB en attente", labels)
        self.assertIn("Paramètres des retards", labels)
        self.assertIn("Personnalisation", labels)
        self.assertEqual(navigation["module_actif"], "administration")
        self.assertContains(reponse, 'href="/administration/groupes/"')
        self.assertContains(reponse, 'href="/administration/localisations-comptes/"')
        self.assertContains(reponse, 'href="/administration/paniers-pmb/"')
        self.assertContains(reponse, 'href="/administration/retards/"')
        self.assertContains(reponse, 'href="/administration/personnalisation/"')
        self.assertContains(reponse, 'href="/admin/accounts/compte/"')
        self.assertNotContains(reponse, "/admin/auth/group/")

    def test_administration_onglet_et_sidebar_en_rouge(self):
        reponse = _client(staff=True, username="root", superuser=True).get(
            "/administration/"
        )
        navigation = reponse.context["navigation"]
        modules = {module["id"]: module for module in navigation["modules"]}
        self.assertTrue(modules["administration"]["rouge"])
        self.assertFalse(modules["catalogue"]["rouge"])
        self.assertTrue(navigation["rouge"])
        self.assertFalse(navigation["orange"])
        self.assertContains(reponse, '<li class="max-w-full" data-accent="rouge">')
        self.assertContains(
            reponse,
            '<nav aria-label="Navigation Administration" data-accent="rouge">',
        )
        self.assertContains(reponse, '<main id="contenu" tabindex="-1">')

    def test_onglet_administration_reste_rouge_hors_module(self):
        reponse = _client(staff=True, username="root", superuser=True).get(
            "/catalogue/"
        )
        navigation = reponse.context["navigation"]
        modules = {module["id"]: module for module in navigation["modules"]}
        self.assertTrue(modules["administration"]["rouge"])
        self.assertFalse(modules["catalogue"]["rouge"])
        self.assertFalse(navigation["rouge"])
        self.assertContains(reponse, '<li class="max-w-full" data-accent="rouge">')
        self.assertNotContains(
            reponse,
            '<nav aria-label="Navigation Catalogue" data-accent="rouge">',
        )

    def test_administration_reste_rouge_avec_palette_inversee(self):
        client = _client(staff=True, username="root", superuser=True)
        client.post(
            reverse("accounts:couleurs"),
            {"palette": "inverse", "next": "/administration/"},
        )
        reponse = client.get("/administration/")
        navigation = reponse.context["navigation"]
        modules = {module["id"]: module for module in navigation["modules"]}
        self.assertTrue(navigation["rouge"])
        self.assertFalse(navigation["orange"])
        self.assertTrue(modules["administration"]["rouge"])
        self.assertTrue(modules["circulation"]["orange"])
        self.assertContains(
            reponse,
            '<nav aria-label="Navigation Administration" data-accent="rouge">',
        )

    def test_staff_ne_voit_aucun_lien_administration(self):
        reponse = _client(staff=True).get("/")
        contenu = reponse.content.decode()
        for interdit in (
            "/administration/",
            "/administration/groupes/",
            "/administration/localisations-comptes/",
            "/administration/retards/",
            "/administration/personnalisation/",
            "/admin/",
        ):
            with self.subTest(interdit=interdit):
                self.assertNotIn(f'href="{interdit}', contenu)

    def test_superuser_non_staff_voit_la_zone_administration(self):
        reponse = _client(username="root2", superuser=True).get("/administration/")
        self.assertEqual(reponse.status_code, 200)
        labels = _labels_liens(reponse.context["navigation"])
        self.assertIn("Comptes structures", labels)
        self.assertIn("Groupes et permissions", labels)
        self.assertIn("Localisations des comptes", labels)
        self.assertIn("Paramètres des retards", labels)
        self.assertIn("Personnalisation", labels)
        self.assertIn("Admin Django", labels)

    def test_page_administration_liste_les_commandes_import_pmb(self):
        reponse = _client(
            staff=True, username="root", superuser=True
        ).get("/administration/")
        self.assertEqual(reponse.status_code, 200)
        bloc = re.search(
            r"<pre[^>]*><code>(.*?)</code></pre>",
            reponse.content.decode(),
            re.DOTALL,
        )
        self.assertIsNotNone(bloc)
        dump = "sql/nom_de_la_base.sql"
        commandes = [ligne for ligne in bloc.group(1).splitlines() if ligne]
        self.assertEqual(
            commandes,
            [
                "./env/bin/python manage.py migrate",
                f"./env/bin/python manage.py import_pmb_users --source={dump} --apply",
                f"./env/bin/python manage.py import_pmb_catalogue --source={dump} --apply",
                f"./env/bin/python manage.py import_pmb_users --source={dump} --apply",
                f"./env/bin/python manage.py import_pmb_paniers --source={dump} --apply",
                f"./env/bin/python manage.py import_pmb_adherents --source={dump} --apply",
                f"./env/bin/python manage.py import_pmb_prets --source={dump} --apply",
                f"./env/bin/python manage.py import_pmb_periodiques --source={dump} --apply",
            ],
        )

    def test_carte_personnalisation_visible_superuser(self):
        reponse = _client(
            staff=True, username="root", superuser=True
        ).get("/administration/")
        self.assertContains(reponse, 'href="/administration/personnalisation/"')

    def test_personnalisation_inaccessible_au_staff(self):
        client = _client(staff=True, username="chef")
        reponse = client.get("/administration/personnalisation/")
        self.assertEqual(reponse.status_code, 403)
        self.assertNotContains(
            client.get("/"), 'href="/administration/personnalisation/"'
        )
