"""Contrôle d'accès par page et découverte automatique des nouvelles apps."""
from types import SimpleNamespace

from django.contrib.auth.models import Group, Permission
from django.core.exceptions import PermissionDenied
from django.test import Client, RequestFactory, TestCase, override_settings

from acces.middleware import AccesPageMiddleware
from acces.services import synchroniser_pages
from acces.utilitaires_tests import donner_acces
from accounts.models import Compte
from catalogue.models import Auteur, Exemplaire, Notice


def _compte(
    username="agent",
    actif=True,
    staff=False,
    superuser=False,
    force_password_change=False,
):
    if superuser:
        compte = Compte.objects.create_superuser(
            username=username, password="Secret123!"
        )
    else:
        compte = Compte.objects.create_user(
            username=username, password="Secret123!"
        )
    compte.force_password_change = force_password_change
    compte.is_active = actif
    compte.is_staff = staff
    compte.is_superuser = superuser
    compte.save()
    return compte


def _client(compte=None, acces=()):
    compte = compte or _compte()
    if acces:
        donner_acces(compte, *acces)
    client = Client()
    client.force_login(compte)
    return client, compte


class ControleAccesTest(TestCase):
    def setUp(self):
        self.notice = Notice.objects.create(
            legacy_notice_id=1, titre="Les Misérables"
        )
        self.exemplaire = Exemplaire.objects.create(
            legacy_expl_id=1,
            notice=self.notice,
            code_barres="A001",
        )
        self.auteur = Auteur.objects.create(
            legacy_author_id=1, nom="Hugo, Victor"
        )

    def test_superuser_accede_a_tout_sans_groupe(self):
        root = _compte(username="root", superuser=True, staff=False)
        self.assertEqual(root.groups.count(), 0)
        client = Client()
        client.force_login(root)
        for url in (
            "/",
            "/catalogue/?q=Misérables",
            "/catalogue/1/",
            "/catalogue/auteurs/1/",
            "/catalogue/exemplaires/",
            "/suivi/",
            "/administration/",
            "/administration/groupes/",
        ):
            with self.subTest(url=url):
                self.assertEqual(client.get(url).status_code, 200)

    def test_groupe_notices_accede_aux_notices_sans_exemplaires(self):
        client, _ = _client(acces=("catalogue_notices",))
        self.assertEqual(client.get("/catalogue/").status_code, 200)
        self.assertEqual(client.get("/catalogue/1/").status_code, 200)
        self.assertEqual(client.get("/catalogue/auteurs/1/").status_code, 200)
        refus = client.get("/catalogue/exemplaires/")
        self.assertEqual(refus.status_code, 403)
        self.assertContains(refus, "Accès refusé", status_code=403)
        self.assertNotContains(
            refus, 'href="/catalogue/exemplaires/"', status_code=403
        )
        self.assertEqual(client.get("/suivi/").status_code, 403)

    def test_groupe_exemplaires_seul(self):
        client, _ = _client(acces=("catalogue_exemplaires",))
        accueil = client.get("/")
        self.assertEqual(accueil.status_code, 200)
        modules = {
            module["id"]: module
            for module in accueil.context["navigation"]["modules"]
        }
        self.assertEqual(modules["catalogue"]["url"], "/catalogue/exemplaires/")
        self.assertNotIn("suivi", modules)
        self.assertContains(accueil, 'href="/catalogue/exemplaires/"')
        self.assertNotContains(accueil, 'href="/catalogue/"')

        reponse = client.get("/catalogue/exemplaires/")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Les Misérables")
        self.assertNotContains(reponse, 'href="/catalogue/1/"')
        self.assertNotContains(reponse, "Consulter les notices")
        self.assertNotContains(reponse, 'href="/catalogue/"')

        self.assertEqual(client.get("/catalogue/").status_code, 403)
        self.assertEqual(client.get("/catalogue/1/").status_code, 403)
        self.assertEqual(client.get("/catalogue/auteurs/1/").status_code, 403)

    def test_groupe_sans_catalogue_bloque_toutes_ses_pages(self):
        compte = _compte(username="comm")
        groupe = Group.objects.create(name="Communication")
        compte.groups.add(groupe)
        client = Client()
        client.force_login(compte)

        accueil = client.get("/")
        self.assertEqual(accueil.status_code, 200)
        self.assertContains(accueil, "pas encore accès aux pages fonctionnelles")
        self.assertNotContains(accueil, 'href="/catalogue/"')
        self.assertNotContains(accueil, 'href="/suivi/"')
        for url in (
            "/catalogue/",
            "/catalogue/1/",
            "/catalogue/auteurs/1/",
            "/catalogue/exemplaires/",
            "/suivi/",
        ):
            with self.subTest(url=url):
                self.assertEqual(client.get(url).status_code, 403)

    def test_union_des_groupes_et_retrait_immediat(self):
        compte = _compte(username="multi")
        groupe_notices = donner_acces(compte, "catalogue_notices")
        donner_acces(compte, "suivi_travaux")
        client = Client()
        client.force_login(compte)

        self.assertEqual(client.get("/catalogue/").status_code, 200)
        self.assertEqual(client.get("/suivi/").status_code, 200)
        self.assertEqual(client.get("/catalogue/exemplaires/").status_code, 403)

        groupe_notices.user_set.remove(compte)

        self.assertEqual(client.get("/catalogue/").status_code, 403)
        self.assertEqual(client.get("/suivi/").status_code, 200)
        self.assertNotContains(client.get("/"), 'href="/catalogue/"')

    def test_staff_non_superuser_ne_contourne_pas_les_pages_ni_l_administration(self):
        client, _ = _client(_compte(username="chef", staff=True))
        self.assertEqual(client.get("/catalogue/").status_code, 403)
        self.assertEqual(client.get("/catalogue/auteurs/1/").status_code, 403)
        self.assertEqual(client.get("/catalogue/exemplaires/").status_code, 403)
        self.assertEqual(client.get("/suivi/").status_code, 403)
        self.assertEqual(client.get("/administration/").status_code, 403)
        self.assertEqual(client.get("/administration/groupes/").status_code, 403)
        accueil = client.get("/")
        self.assertEqual(accueil.status_code, 200)
        self.assertNotContains(accueil, 'href="/administration/"')
        self.assertNotContains(accueil, 'href="/comptes/chef/"')

    def test_compte_inactif_refuse(self):
        compte = _compte(username="inactif", actif=False)
        donner_acces(compte, "catalogue_notices")
        client = Client()
        client.force_login(compte)
        self.assertIn(client.get("/catalogue/").status_code, (302, 403))

    def test_changement_de_mot_de_passe_force_prioritaire(self):
        client, _ = _client(_compte(username="nouveau", force_password_change=True))
        reponse = client.get("/catalogue/")
        self.assertEqual(reponse.status_code, 302)
        self.assertEqual(reponse["Location"], "/comptes/mot-de-passe/")

    def test_anonyme_redirige_et_pages_publiques_inchangees(self):
        reponse = Client().get("/catalogue/")
        self.assertRedirects(
            reponse,
            "/comptes/connexion/?next=/catalogue/",
            fetch_redirect_response=False,
        )
        self.assertEqual(Client().get("/accessibilite/").status_code, 200)
        self.assertEqual(Client().get("/robots.txt").status_code, 200)
        self.assertEqual(Client().get("/comptes/connexion/").status_code, 200)


class MiddlewareUnitaireTest(TestCase):
    def setUp(self):
        self.middleware = AccesPageMiddleware(lambda request: None)
        self.factory = RequestFactory()

    def _requete(self, chemin="/inconnue/", vue="inconnue", user=None):
        request = self.factory.get(chemin)
        request.user = user or _compte(username="agent-middleware")
        request.resolver_match = SimpleNamespace(view_name=vue)
        return request

    def test_vue_inconnue_ou_sans_nom_refusee(self):
        agent = _compte(username="agent-middleware")
        for vue in ("inconnue", ""):
            with self.subTest(vue=vue):
                request = self._requete(vue=vue, user=agent)
                with self.assertRaises(PermissionDenied):
                    self.middleware.process_view(request, lambda r: None, (), {})

    def test_superuser_et_namespace_admin_autorises(self):
        root = _compte(username="root-middleware", superuser=True)
        request = self._requete(vue="inconnue", user=root)
        self.assertIsNone(
            self.middleware.process_view(request, lambda r: None, (), {})
        )
        staff = _compte(username="staff-middleware", staff=True)
        request = self._requete(vue="admin:index", user=staff)
        self.assertIsNone(
            self.middleware.process_view(request, lambda r: None, (), {})
        )

    def test_ressource_statique_non_concernee(self):
        request = self._requete(
            chemin="/static/css/app.css",
            vue="",
            user=_compte(username="agent-statique"),
        )
        self.assertIsNone(
            self.middleware.process_view(request, lambda r: None, (), {})
        )

    def test_utilisateur_non_enregistre_sans_permission(self):
        from acces.regles import utilisateur_peut_voir_vue

        self.assertFalse(
            utilisateur_peut_voir_vue(Compte(username="brouillon"), "catalogue:index")
        )


@override_settings(ROOT_URLCONF="acces.tests_urls")
class DecouverteAutomatiqueTest(TestCase):
    def test_nouvelle_app_protegee_et_accordable_sans_metadata(self):
        synchroniser_pages()
        compte = _compte(username="agent-nouvelle")
        client = Client()
        client.force_login(compte)

        self.assertEqual(client.get("/nouvelle/").status_code, 403)
        self.assertEqual(client.get("/nouvelle/5/").status_code, 403)
        self.assertEqual(client.get("/technique/").status_code, 403)
        self.assertEqual(client.get("/sans-nom/").status_code, 403)

        type_contenu = Permission.objects.get(
            content_type__app_label="acces",
            codename="page_auto_nouvelle_index",
        ).content_type
        groupe = Group.objects.create(name="Nouvelle page principale")
        index = Permission.objects.get(
            content_type=type_contenu, codename="page_auto_nouvelle_index"
        )
        detail = Permission.objects.get(
            content_type=type_contenu, codename="page_auto_nouvelle_detail"
        )
        technique = Permission.objects.get(
            content_type=type_contenu, codename="page_auto_technique"
        )
        groupe.permissions.add(index)
        compte.groups.add(groupe)

        reponse = client.get("/nouvelle/")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "nouvelle index")
        self.assertEqual(client.get("/nouvelle/5/").status_code, 403)
        self.assertEqual(client.get("/technique/").status_code, 403)

        groupe.permissions.add(detail, technique)
        self.assertEqual(client.get("/nouvelle/5/").status_code, 200)
        self.assertEqual(client.get("/technique/").status_code, 200)
        # Une route sans nom n'est jamais accordable à un non-superuser.
        self.assertEqual(client.get("/sans-nom/").status_code, 403)

    def test_superuser_accede_aux_nouvelles_routes(self):
        root = _compte(username="root-nouvelle", superuser=True)
        client = Client()
        client.force_login(root)
        self.assertEqual(client.get("/nouvelle/").status_code, 200)
        self.assertEqual(client.get("/technique/").status_code, 200)
        self.assertEqual(client.get("/sans-nom/").status_code, 200)

    def test_nouvelles_pages_visibles_dans_le_formulaire(self):
        root = _compte(username="root-formulaire", superuser=True)
        client = Client()
        client.force_login(root)
        reponse = client.get("/administration/groupes/nouveau/")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Nouvelle")
        self.assertContains(reponse, "Page principale")
        self.assertContains(reponse, "Détail")
        self.assertContains(reponse, "Technique")


class NavigationEtGabaritsTest(TestCase):
    def setUp(self):
        self.notice = Notice.objects.create(
            legacy_notice_id=1, titre="Les Misérables"
        )

    def test_notices_seul_masque_exemplaires_et_suivi(self):
        client, _ = _client(acces=("catalogue_notices",))
        accueil = client.get("/")
        self.assertContains(accueil, "Rechercher dans le catalogue")
        self.assertContains(accueil, 'href="/catalogue/"')
        self.assertNotContains(accueil, "Consulter le suivi")
        self.assertNotContains(accueil, "Consulter les exemplaires")
        self.assertNotContains(accueil, 'href="/suivi/"')
        self.assertNotContains(accueil, "Dernier plan")

        catalogue = client.get("/catalogue/")
        self.assertEqual(catalogue.status_code, 200)
        self.assertNotContains(catalogue, "Consulter les exemplaires")
        self.assertNotContains(catalogue, 'href="/catalogue/exemplaires/"')

    def test_exemplaires_seul_propose_la_bonne_entree(self):
        client, _ = _client(acces=("catalogue_exemplaires",))
        accueil = client.get("/")
        self.assertContains(accueil, "Consulter les exemplaires")
        self.assertContains(accueil, 'href="/catalogue/exemplaires/"')
        self.assertNotContains(accueil, "Rechercher dans le catalogue")
        self.assertNotContains(accueil, "Consulter le suivi")
        self.assertNotContains(accueil, 'href="/catalogue/"')
        self.assertNotContains(accueil, "Dernier plan")

    def test_suivi_seul_masque_catalogue(self):
        client, _ = _client(acces=("suivi_travaux",))
        accueil = client.get("/")
        self.assertContains(accueil, "Consulter le suivi")
        self.assertContains(accueil, 'href="/suivi/"')
        self.assertNotContains(accueil, "Rechercher dans le catalogue")
        self.assertNotContains(accueil, 'href="/catalogue/"')

    def test_fiche_compte_reservee_au_superuser(self):
        agent = _compte(username="agent-fiche")
        groupe = donner_acces(agent, "catalogue_notices")
        staff = _compte(username="staff-fiche", staff=True)
        client = Client()
        client.force_login(staff)
        self.assertEqual(client.get("/comptes/agent-fiche/").status_code, 403)

        root = _compte(username="root-fiche", superuser=True)
        client.force_login(root)
        reponse = client.get("/comptes/agent-fiche/")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Groupes et accès")
        self.assertContains(reponse, groupe.name)
        self.assertContains(reponse, 'href="/administration/groupes/"')
