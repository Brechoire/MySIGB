"""Interface de gestion des groupes et permissions (superusers uniquement)."""
from django.contrib.auth.models import Group, Permission
from django.test import Client, TestCase

from acces.models import PageAcces
from acces.services import synchroniser_pages
from accounts.models import Compte


def _superuser(username="root", staff=True):
    compte = Compte.objects.create_superuser(
        username=username, password="Secret123!"
    )
    compte.force_password_change = False
    compte.is_staff = staff
    compte.is_active = True
    compte.save()
    client = Client()
    client.force_login(compte)
    return client, compte


def _agent(
    username,
    staff=False,
    first_name="",
    last_name="",
    actif=True,
):
    compte = Compte.objects.create_user(
        username=username,
        password="Secret123!",
        first_name=first_name,
        last_name=last_name,
    )
    compte.force_password_change = False
    compte.is_staff = staff
    compte.is_active = actif
    compte.save()
    return compte


def _permission(cle):
    return Permission.objects.get(
        content_type__app_label="acces",
        codename=f"page_{cle}",
    )


def _permission_transversale():
    return Permission.objects.get(
        content_type__app_label="paniers",
        codename="modifier_exemplaires_intersites",
    )


class GestionGroupesTest(TestCase):
    def setUp(self):
        synchroniser_pages()
        self.client, self.root = _superuser()
        self.agent = _agent("agent")
        self.autre_agent = _agent("autre")

    def test_liste_vide_et_page_personnalisee(self):
        reponse = self.client.get("/administration/groupes/")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Aucun groupe pour le moment")
        self.assertContains(reponse, "Créer le premier groupe")
        self.assertContains(reponse, "Comment fonctionnent les accès ?")
        self.assertContains(reponse, "10 pages protégées détectées")
        self.assertContains(
            reponse,
            "La zone Administration (tableau de bord, comptes, groupes, personnalisation) est réservée au compte superadministrateur",
        )
        self.assertNotContains(reponse, "/admin/auth/group/")

    def test_creation_groupe_avec_pages_et_membres(self):
        reponse = self.client.post(
            "/administration/groupes/nouveau/",
            {
                "nom": "Notices",
                "permissions": [str(_permission("catalogue_notices").pk)],
                "membres": [str(self.agent.pk)],
            },
            follow=True,
        )
        groupe = Group.objects.get(name="Notices")
        self.assertRedirects(reponse, f"/administration/groupes/{groupe.pk}/")
        self.assertContains(reponse, "Le groupe « Notices » a été créé.")
        self.assertEqual(
            list(groupe.permissions.values_list("codename", flat=True)),
            ["page_catalogue_notices"],
        )
        self.assertEqual(list(groupe.user_set.all()), [self.agent])
        for attendu in (
            "Notices",
            "1 page autorisée",
            "1 membre",
            "Recherche des notices et consultation",
            "agent",
        ):
            self.assertContains(reponse, attendu)
        self.assertNotContains(reponse, "/admin/auth/group/")

    def test_creation_groupe_avec_permission_transversale_explicite(self):
        permission = _permission_transversale()
        reponse = self.client.post(
            "/administration/groupes/nouveau/",
            {
                "nom": "Paniers réseau",
                "permissions_transversales": [str(permission.pk)],
            },
            follow=True,
        )
        groupe = Group.objects.get(name="Paniers réseau")
        self.assertRedirects(reponse, f"/administration/groupes/{groupe.pk}/")
        self.assertEqual(
            list(groupe.permissions.values_list("codename", flat=True)),
            ["modifier_exemplaires_intersites"],
        )
        self.assertContains(reponse, "Modifier les exemplaires de tous les sites")
        self.assertContains(reponse, "Le partage d&#x27;un panier ne donne jamais ce droit.")
        self.assertEqual(groupe.user_set.count(), 0)

    def test_formulaire_expose_uniquement_les_permissions_transversales_declarees(self):
        reponse = self.client.get("/administration/groupes/nouveau/")
        self.assertEqual(reponse.status_code, 200)
        permission = _permission_transversale()
        for attendu in (
            "Permissions transversales",
            'name="permissions_transversales"',
            f'value="{permission.pk}"',
            "Modifier les exemplaires de tous les sites",
            "Le partage d&#x27;un panier ne donne jamais ce droit.",
            "permissions-transversales-aide",
        ):
            with self.subTest(attendu=attendu):
                self.assertContains(reponse, attendu)
        self.assertNotContains(reponse, "view_compte")
        self.assertNotContains(reponse, "add_compte")

    def test_permission_transversale_etrangere_refusee(self):
        permission_etrangere = Permission.objects.get(
            content_type__app_label="accounts",
            content_type__model="compte",
            codename="view_compte",
        )
        reponse = self.client.post(
            "/administration/groupes/nouveau/",
            {
                "nom": "Groupe forgé",
                "permissions_transversales": [str(permission_etrangere.pk)],
            },
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertTrue(
            reponse.context["form"].errors["permissions_transversales"]
        )
        self.assertFalse(Group.objects.filter(name="Groupe forgé").exists())

    def test_modification_preselectionne_et_retire_la_permission_transversale(self):
        permission_transversale = _permission_transversale()
        permission_etrangere = Permission.objects.get(
            content_type__app_label="accounts",
            content_type__model="compte",
            codename="view_compte",
        )
        groupe = Group.objects.create(name="Paniers")
        groupe.permissions.add(
            _permission("catalogue_notices"),
            permission_transversale,
            permission_etrangere,
        )
        reponse = self.client.get(
            f"/administration/groupes/{groupe.pk}/modifier/"
        )
        self.assertEqual(reponse.status_code, 200)
        entrees = {
            entree["permission"].pk: entree["coche"]
            for entree in reponse.context["permissions_transversales"]
        }
        self.assertTrue(entrees[permission_transversale.pk])
        self.assertContains(
            reponse,
            f'id="permission-transversale-{permission_transversale.pk}"',
        )

        reponse = self.client.post(
            f"/administration/groupes/{groupe.pk}/modifier/",
            {
                "nom": "Paniers",
                "permissions": [str(_permission("catalogue_notices").pk)],
            },
        )
        self.assertRedirects(reponse, f"/administration/groupes/{groupe.pk}/")
        self.assertEqual(
            set(groupe.permissions.values_list("codename", flat=True)),
            {"page_catalogue_notices", "view_compte"},
        )

        reponse = self.client.post(
            f"/administration/groupes/{groupe.pk}/modifier/",
            {
                "nom": "Paniers",
                "permissions": [str(_permission("catalogue_notices").pk)],
                "permissions_transversales": [str(permission_transversale.pk)],
            },
        )
        self.assertRedirects(reponse, f"/administration/groupes/{groupe.pk}/")
        self.assertEqual(
            set(groupe.permissions.values_list("codename", flat=True)),
            {
                "page_catalogue_notices",
                "modifier_exemplaires_intersites",
                "view_compte",
            },
        )

    def test_creation_groupe_sans_page_ni_membre(self):
        reponse = self.client.post(
            "/administration/groupes/nouveau/",
            {"nom": "Communication"},
            follow=True,
        )
        groupe = Group.objects.get(name="Communication")
        self.assertRedirects(reponse, f"/administration/groupes/{groupe.pk}/")
        self.assertEqual(groupe.permissions.count(), 0)
        self.assertEqual(groupe.user_set.count(), 0)
        for attendu in (
            "Aucune page autorisée",
            "Aucun membre",
            "0 pages autorisées",
            "0 membres",
        ):
            self.assertContains(reponse, attendu)

    def test_nom_obligatoire_et_longueur_maximale(self):
        for nom in ("", "   ", "x" * 151):
            with self.subTest(nom=nom[:10]):
                reponse = self.client.post(
                    "/administration/groupes/nouveau/", {"nom": nom}
                )
                self.assertEqual(reponse.status_code, 200)
                self.assertTrue(reponse.context["form"].errors["nom"])
                self.assertFalse(Group.objects.exists())

    def test_nom_unique_insensible_a_la_casse(self):
        Group.objects.create(name="Communication")
        reponse = self.client.post(
            "/administration/groupes/nouveau/",
            {"nom": "  communication  "},
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Un groupe porte déjà ce nom.")
        self.assertEqual(Group.objects.count(), 1)

        groupe = Group.objects.get(name="Communication")
        reponse = self.client.post(
            f"/administration/groupes/{groupe.pk}/modifier/",
            {"nom": "COMMUNICATION"},
        )
        self.assertRedirects(reponse, f"/administration/groupes/{groupe.pk}/")
        groupe.refresh_from_db()
        self.assertEqual(groupe.name, "COMMUNICATION")

    def test_modification_preselectionne_et_met_a_jour(self):
        groupe = Group.objects.create(name="Notices")
        groupe.permissions.add(_permission("catalogue_notices"))
        groupe.user_set.add(self.agent)

        reponse = self.client.get(f"/administration/groupes/{groupe.pk}/modifier/")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, f'href="/administration/groupes/{groupe.pk}/"')
        sections = {
            section["groupe"]: {
                entree["page"].libelle: entree["coche"]
                for entree in section["pages"]
            }
            for section in reponse.context["sections_pages"]
        }
        self.assertEqual(
            sections["Catalogue"],
            {
                "Notices": True,
                "Modification des notices": False,
                "Exemplaires": False,
                "Paniers d'exemplaires": False,
            },
        )
        self.assertEqual(sections["Suivi"], {"Suivi des travaux": False})
        membres = {
            entree["compte"].pk: entree["coche"]
            for entree in reponse.context["membres"]
        }
        self.assertTrue(membres[self.agent.pk])
        self.assertFalse(membres[self.autre_agent.pk])

        reponse = self.client.post(
            f"/administration/groupes/{groupe.pk}/modifier/",
            {
                "nom": "Catalogue",
                "permissions": [str(_permission("catalogue_exemplaires").pk)],
                "membres": [str(self.autre_agent.pk)],
            },
            follow=True,
        )
        self.assertRedirects(reponse, f"/administration/groupes/{groupe.pk}/")
        self.assertContains(reponse, "Le groupe « Catalogue » a été mis à jour.")
        groupe.refresh_from_db()
        self.assertEqual(groupe.name, "Catalogue")
        self.assertEqual(
            list(groupe.permissions.values_list("codename", flat=True)),
            ["page_catalogue_exemplaires"],
        )
        self.assertEqual(list(groupe.user_set.all()), [self.autre_agent])

    def test_modification_preserve_permissions_etrangeres_et_superuser(self):
        groupe = Group.objects.create(name="Communication")
        permission_etrangere = Permission.objects.get(
            content_type__app_label="accounts",
            content_type__model="compte",
            codename="view_compte",
        )
        groupe.permissions.add(permission_etrangere)
        groupe.user_set.add(self.root, self.agent)

        reponse = self.client.get(f"/administration/groupes/{groupe.pk}/modifier/")
        self.assertNotIn(
            self.root.pk,
            [entree["compte"].pk for entree in reponse.context["membres"]],
        )

        reponse = self.client.post(
            f"/administration/groupes/{groupe.pk}/modifier/",
            {"nom": "Communication"},
        )
        self.assertRedirects(reponse, f"/administration/groupes/{groupe.pk}/")
        self.assertEqual(
            list(groupe.permissions.values_list("codename", flat=True)),
            ["view_compte"],
        )
        self.assertEqual(set(groupe.user_set.all()), {self.root})
        self.assertFalse(groupe.user_set.filter(pk=self.agent.pk).exists())
        self.assertFalse(groupe.user_set.filter(is_superuser=False).exists())

    def test_permission_hors_catalogue_refusee(self):
        permission_etrangere = Permission.objects.get(
            content_type__app_label="accounts",
            content_type__model="compte",
            codename="view_compte",
        )
        reponse = self.client.post(
            "/administration/groupes/nouveau/",
            {
                "nom": "Groupe forgé",
                "permissions": [str(permission_etrangere.pk)],
            },
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertTrue(reponse.context["form"].errors["permissions"])
        self.assertFalse(Group.objects.filter(name="Groupe forgé").exists())

    def test_superuser_ne_peut_pas_etre_membre(self):
        reponse = self.client.post(
            "/administration/groupes/nouveau/",
            {
                "nom": "Groupe forgé",
                "membres": [str(self.root.pk)],
            },
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertTrue(reponse.context["form"].errors["membres"])
        self.assertFalse(Group.objects.filter(name="Groupe forgé").exists())

    def test_suppression_confirmation_puis_post(self):
        groupe = Group.objects.create(name="À supprimer")
        groupe.permissions.add(_permission("catalogue_notices"))
        groupe.user_set.add(self.agent)
        url = f"/administration/groupes/{groupe.pk}/supprimer/"

        confirmation = self.client.get(url)
        self.assertEqual(confirmation.status_code, 200)
        self.assertContains(confirmation, "À supprimer")
        self.assertContains(confirmation, "Cette action est définitive")
        self.assertContains(confirmation, "1 compte")
        self.assertContains(confirmation, "Notices")
        self.assertContains(confirmation, f'href="/administration/groupes/{groupe.pk}/"')
        self.assertTrue(Group.objects.filter(pk=groupe.pk).exists())

        reponse = self.client.post(url, follow=True)
        self.assertRedirects(reponse, "/administration/groupes/")
        self.assertContains(reponse, "Le groupe « À supprimer » a été supprimé.")
        self.assertFalse(Group.objects.filter(pk=groupe.pk).exists())
        self.assertTrue(Compte.objects.filter(pk=self.agent.pk).exists())

    def test_formulaire_accessible_et_sans_admin_django(self):
        reponse = self.client.get("/administration/groupes/nouveau/")
        self.assertEqual(reponse.status_code, 200)
        for attendu in (
            "<fieldset",
            "<legend",
            'name="permissions"',
            'name="membres"',
            'for="page-',
            'for="membre-',
            'aria-describedby="pages-aide"',
            'id="pages-aide"',
            'aria-describedby="membres-aide"',
            'id="membres-aide"',
            'autocomplete="off"',
            "Catalogue",
            "Notices",
            "Exemplaires",
            "Suivi des travaux",
            "agent",
            "restent réservées au superadministrateur et ne sont pas listées ici.",
            "border-gray-500 text-blue-700",
            "js/focus-erreur.js",
        ):
            with self.subTest(attendu=attendu):
                self.assertContains(reponse, attendu)
        self.assertNotContains(reponse, "border-gray-400 text-blue-700")
        self.assertNotContains(reponse, "/admin/auth/group")


class ListeEtFicheGroupeTest(TestCase):
    def setUp(self):
        synchroniser_pages()
        self.client, self.root = _superuser()
        self.agent = _agent("agent", first_name="Jeanne", last_name="Dupont")
        self.inactif = _agent("inactif", first_name="Paul", last_name="Martin")
        self.inactif.is_active = False
        self.inactif.save(update_fields=["is_active"])

    def test_liste_en_cartes_cliquables_et_resumes(self):
        groupe = Group.objects.create(name="Médiathèque")
        groupe.permissions.add(
            _permission("catalogue_notices"),
            _permission("catalogue_exemplaires"),
        )
        agent3 = _agent("agent3")
        agent4 = _agent("agent4")
        groupe.user_set.add(self.agent, self.inactif, agent3, agent4)
        vide = Group.objects.create(name="Communication")

        reponse = self.client.get("/administration/groupes/")
        self.assertEqual(reponse.status_code, 200)
        self.assertNotContains(reponse, "<table")
        self.assertContains(reponse, "<article", count=2)
        self.assertContains(
            reponse, "md:grid-cols-2 lg:grid-cols-1 xl:grid-cols-2"
        )
        self.assertContains(reponse, "js/pastilles-membres.js")
        contenu = reponse.content.decode()
        # Lien du titre étendu à la carte + lien explicite « Ouvrir la fiche ».
        self.assertEqual(
            contenu.count(f'href="/administration/groupes/{groupe.pk}/"'), 2
        )
        self.assertEqual(
            contenu.count(f'href="/administration/groupes/{vide.pk}/"'), 2
        )
        self.assertIn(
            f'href="/administration/groupes/{groupe.pk}/" class="relative z-10',
            contenu,
        )
        for attendu in (
            f'href="/administration/groupes/{groupe.pk}/"',
            f'href="/administration/groupes/{groupe.pk}/modifier/"',
            f'href="/administration/groupes/{groupe.pk}/supprimer/"',
            f'href="/administration/groupes/{vide.pk}/"',
            "Médiathèque",
            "Communication",
            "2 pages autorisées",
            "4 membres",
            "+ 1 autre",
            "Aucune page autorisée",
            "Aucun membre",
            "0 pages autorisées",
            "0 membres",
            "Ouvrir la fiche",
            "Modifier",
            "Supprimer",
        ):
            self.assertContains(reponse, attendu)
        self.assertNotContains(reponse, "/admin/auth/group")
        lignes = {ligne["groupe"].name: ligne for ligne in reponse.context["lignes"]}
        resume = lignes["Médiathèque"]
        self.assertEqual(resume["nb_pages"], 2)
        self.assertEqual(resume["nb_membres"], 4)
        self.assertEqual(resume["autres_membres"], 1)
        self.assertEqual(
            [compte.username for compte in resume["membres_apercu"]],
            ["agent", "agent3", "agent4"],
        )
        self.assertEqual(lignes["Communication"]["nb_pages"], 0)
        self.assertEqual(lignes["Communication"]["membres_apercu"], [])

    def test_pastilles_membres_avec_infobulles_accessibles(self):
        groupe = Group.objects.create(name="Équipe")
        groupe.user_set.add(self.agent, self.inactif)

        reponse = self.client.get("/administration/groupes/")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, 'class="relative z-10 flex shrink-0 -space-x-2"')
        self.assertNotContains(
            reponse,
            'class="relative z-10 flex shrink-0 -space-x-2" aria-hidden="true"',
        )
        self.assertContains(
            reponse, 'class="pastille-membre" role="img" tabindex="0"', count=2
        )
        self.assertContains(reponse, 'aria-label="Jeanne Dupont (@agent)"')
        self.assertContains(reponse, 'aria-label="Paul Martin (@inactif), inactif"')
        self.assertContains(reponse, 'class="infobulle-pastille" aria-hidden="true"', count=2)
        self.assertContains(reponse, '<span aria-hidden="true">JD</span>')
        self.assertContains(reponse, '<span aria-hidden="true">PM</span>')
        self.assertContains(
            reponse,
            '<span class="mt-0.5 block text-sm font-normal text-gray-200">@agent</span>',
        )
        self.assertContains(
            reponse,
            '<span class="mt-0.5 block text-sm font-normal text-gray-200">@inactif · Inactif</span>',
        )
        self.assertContains(reponse, "hover:z-10")
        self.assertContains(reponse, "focus-within:z-20")

    def test_fiche_groupe_affiche_pages_autorisees_et_membres(self):
        groupe = Group.objects.create(name="Médiathèque")
        groupe.permissions.add(
            _permission("catalogue_notices"),
            _permission("catalogue_exemplaires"),
        )
        groupe.user_set.add(self.root, self.agent, self.inactif)

        reponse = self.client.get(f"/administration/groupes/{groupe.pk}/")
        self.assertEqual(reponse.status_code, 200)
        for attendu in (
            "Médiathèque",
            "Groupe d'accès",
            "2 pages autorisées",
            "2 membres",
            "Pages autorisées",
            "Catalogue",
            "Notices",
            "Recherche des notices et consultation",
            "Exemplaires",
            "Liste, filtres et recherche des exemplaires.",
            "Membres",
            "Jeanne Dupont",
            "@agent",
            "Paul Martin",
            "@inactif",
            "Inactif",
            'href="/comptes/agent/"',
            'href="/comptes/inactif/"',
            f'href="/administration/groupes/{groupe.pk}/modifier/"',
            f'href="/administration/groupes/{groupe.pk}/supprimer/"',
            'href="/administration/groupes/"',
            "border-red-700",
            "xl:flex-row",
            "flex min-w-0 flex-col gap-3 sm:flex-row",
            "Modifier le groupe",
            "Retour à la liste des groupes",
        ):
            with self.subTest(attendu=attendu):
                self.assertContains(reponse, attendu)
        self.assertNotContains(reponse, "Suivi des travaux")
        self.assertNotContains(reponse, "border-red-300")
        self.assertNotContains(reponse, 'href="/comptes/root/"')
        self.assertNotIn(
            self.root.pk,
            [compte.pk for compte in reponse.context["membres"]],
        )
        self.assertEqual(
            [section["groupe"] for section in reponse.context["sections_pages"]],
            ["Catalogue"],
        )
        navigation = reponse.context["navigation"]
        self.assertEqual(navigation["module_actif"], "administration")
        lien_groupes = next(
            lien
            for groupe_nav in navigation["sidebar_groupes"]
            for lien in groupe_nav["liens"]
            if lien["label"] == "Groupes et permissions"
        )
        self.assertTrue(lien_groupes["actif"])

    def test_fiche_groupe_vide(self):
        groupe = Group.objects.create(name="Communication")
        reponse = self.client.get(f"/administration/groupes/{groupe.pk}/")
        self.assertEqual(reponse.status_code, 200)
        for attendu in (
            "Communication",
            "0 pages autorisées",
            "0 membres",
            "Aucune page autorisée",
            "Aucun membre",
            "Choisir des pages autorisées",
            "Ajouter des membres",
            "Le compte superadministrateur n'apparaît pas",
        ):
            self.assertContains(reponse, attendu)
        self.assertEqual(reponse.context["sections_pages"], [])
        self.assertEqual(reponse.context["membres"], [])

    def test_fiche_groupe_404_et_controle_d_acces(self):
        groupe = Group.objects.create(name="Notices")
        url = f"/administration/groupes/{groupe.pk}/"

        anonyme = Client().get(url)
        self.assertRedirects(
            anonyme,
            f"/comptes/connexion/?next={url}",
            fetch_redirect_response=False,
        )

        staff = _agent("chef", staff=True)
        client_staff = Client()
        client_staff.force_login(staff)
        self.assertEqual(client_staff.get(url).status_code, 403)

        client_root, _ = _superuser(username="root2", staff=False)
        self.assertEqual(client_root.get(url).status_code, 200)
        self.assertEqual(
            client_root.get("/administration/groupes/99999/").status_code, 404
        )


class SecuriteGestionGroupesTest(TestCase):
    def setUp(self):
        synchroniser_pages()
        self.groupe = Group.objects.create(name="Notices")
        self.groupe.permissions.add(_permission("catalogue_notices"))

    def test_staff_non_superuser_recoit_403(self):
        staff = _agent("chef", staff=True)
        client = Client()
        client.force_login(staff)
        for url in (
            "/administration/groupes/",
            "/administration/groupes/nouveau/",
            f"/administration/groupes/{self.groupe.pk}/",
            f"/administration/groupes/{self.groupe.pk}/modifier/",
            f"/administration/groupes/{self.groupe.pk}/supprimer/",
        ):
            with self.subTest(url=url):
                self.assertEqual(client.get(url).status_code, 403)

        creation = client.post(
            "/administration/groupes/nouveau/",
            {"nom": "Interdit"},
        )
        self.assertEqual(creation.status_code, 403)
        self.assertFalse(Group.objects.filter(name="Interdit").exists())

        suppression = client.post(
            f"/administration/groupes/{self.groupe.pk}/supprimer/"
        )
        self.assertEqual(suppression.status_code, 403)
        self.assertTrue(Group.objects.filter(pk=self.groupe.pk).exists())

    def test_anonyme_redirige_vers_la_connexion(self):
        for url in (
            "/administration/groupes/",
            f"/administration/groupes/{self.groupe.pk}/",
        ):
            with self.subTest(url=url):
                reponse = Client().get(url)
                self.assertRedirects(
                    reponse,
                    f"/comptes/connexion/?next={url}",
                    fetch_redirect_response=False,
                )

    def test_superuser_non_staff_accede_a_la_gestion(self):
        client, _ = _superuser(username="root2", staff=False)
        self.assertEqual(client.get("/administration/groupes/").status_code, 200)
        self.assertEqual(
            client.get("/administration/groupes/nouveau/").status_code, 200
        )
        reponse = client.post(
            "/administration/groupes/nouveau/",
            {"nom": "Sans staff"},
        )
        groupe = Group.objects.get(name="Sans staff")
        self.assertRedirects(reponse, f"/administration/groupes/{groupe.pk}/")
        self.assertEqual(client.get(f"/administration/groupes/{groupe.pk}/").status_code, 200)

    def test_post_sans_jeton_csrf_refuse(self):
        client, _ = _superuser(username="root3")
        client = Client(enforce_csrf_checks=True)
        client.force_login(Compte.objects.get(username="root3"))
        reponse = client.post(
            "/administration/groupes/nouveau/",
            {"nom": "Sans CSRF"},
        )
        self.assertEqual(reponse.status_code, 403)
        self.assertFalse(Group.objects.filter(name="Sans CSRF").exists())

    def test_fiche_compte_sans_groupe(self):
        agent = _agent("sansgroupe")
        client, _ = _superuser(username="root4")
        reponse = client.get(f"/comptes/{agent.username}/")
        self.assertContains(reponse, "aucun groupe")
        self.assertContains(reponse, 'href="/administration/groupes/"')

    def test_pages_protegees_synchronisees_apres_creation(self):
        self.assertEqual(
            set(PageAcces.objects.values_list("cle", flat=True)),
            {
                "adherents_lecteurs",
                "adherents_modification",
                "adherents_opac",
                "catalogue_notices",
                "catalogue_modification",
                "catalogue_exemplaires",
                "paniers_consultation",
                "prets_consultation",
                "periodiques_circulation",
                "suivi_travaux",
            },
        )
