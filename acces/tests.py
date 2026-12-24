"""Registre, découverte automatique et synchronisation des pages protégées."""
from types import SimpleNamespace
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth.models import Group, Permission
from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase, TestCase, override_settings

from acces import registre
from acces.checks import verifier_registre_acces
from acces.models import PageAcces
from acces.registre import (
    _construire_catalogue,
    codename_permission,
    est_exclue,
    obtenir_catalogue,
    page_pour_vue,
)
from acces.services import (
    charger_sections_pages,
    comptes_membres_disponibles,
    content_type_pages,
    permissions_pages_qs,
    permissions_transversales,
    synchroniser_pages,
)
from accounts.models import Compte


class RegistreTest(SimpleTestCase):
    def test_pages_declarees_et_regroupements(self):
        catalogue = obtenir_catalogue()
        self.assertEqual(
            [page.cle for page in catalogue.pages],
            [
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
            ],
        )
        par_cle = {page.cle: page for page in catalogue.pages}
        adherents = par_cle["adherents_lecteurs"]
        self.assertEqual(adherents.groupe, "Adhérents")
        self.assertEqual(adherents.libelle, "Adhérents")
        self.assertEqual(
            adherents.vues,
            (
                "adherents:index",
                "adherents:detail",
                "adherents:mediatheques",
                "adherents:suggestions",
            ),
        )
        modification = par_cle["adherents_modification"]
        self.assertEqual(modification.groupe, "Adhérents")
        self.assertEqual(modification.vues, ("adherents:modifier",))
        self.assertEqual(par_cle["adherents_opac"].vues, ("adherents:gerer_opac",))
        notices = par_cle["catalogue_notices"]
        self.assertEqual(notices.groupe, "Catalogue")
        self.assertEqual(notices.libelle, "Notices")
        self.assertEqual(
            notices.vues,
            (
                "catalogue:index",
                "catalogue:notice_detail",
                "catalogue:auteur_detail",
                "catalogue:suggestions",
                "catalogue:periodiques",
                "catalogue:periodiques_suggestions",
            ),
        )
        modification_catalogue = par_cle["catalogue_modification"]
        self.assertEqual(modification_catalogue.groupe, "Catalogue")
        self.assertEqual(
            modification_catalogue.vues, ("catalogue:notice_modifier",)
        )
        self.assertEqual(
            par_cle["catalogue_exemplaires"].vues, ("catalogue:exemplaires",)
        )
        paniers = par_cle["paniers_consultation"]
        self.assertEqual(paniers.groupe, "Catalogue")
        self.assertEqual(paniers.libelle, "Paniers d'exemplaires")
        self.assertEqual(
            paniers.vues,
            (
                "paniers:index",
                "paniers:creer",
                "paniers:detail",
                "paniers:modifier",
                "paniers:supprimer",
                "paniers:ajouter_exemplaire",
                "paniers:pointer_exemplaire",
                "paniers:pointer_scan",
                "paniers:ajouter_scan",
                "paniers:pointer_lignes",
                "paniers:depointer_lignes",
                "paniers:retirer_lignes",
                "paniers:deplacer_lignes",
                "paniers:pointer_non_pointes",
                "paniers:selection_enregistrer",
                "paniers:selection_effacer",
                "paniers:reinitialiser_pointages",
                "paniers:vider",
                "paniers:partages",
                "paniers:ajouter_partage",
                "paniers:modifier_partage",
                "paniers:supprimer_partage",
            ),
        )
        prets = par_cle["prets_consultation"]
        self.assertEqual(prets.groupe, "Prêts")
        self.assertEqual(prets.libelle, "Prêts (encours, retards et historique)")
        self.assertEqual(
            prets.vues,
            (
                "prets:index",
                "prets:retards",
                "prets:adherent",
                "prets:historique",
            ),
        )
        periodiques = par_cle["periodiques_circulation"]
        self.assertEqual(periodiques.groupe, "Périodiques")
        self.assertEqual(periodiques.libelle, "Circulation des périodiques")
        self.assertEqual(periodiques.vues, ("periodiques:circulation",))
        suivi = par_cle["suivi_travaux"]
        self.assertEqual(suivi.groupe, "Suivi")
        self.assertEqual(suivi.vues, ("changelog:index", "changelog:detail"))

    def test_plusieurs_vues_partagent_la_meme_page(self):
        self.assertEqual(page_pour_vue("catalogue:index").cle, "catalogue_notices")
        self.assertEqual(
            page_pour_vue("catalogue:notice_detail").cle, "catalogue_notices"
        )
        self.assertEqual(
            page_pour_vue("catalogue:auteur_detail").cle, "catalogue_notices"
        )
        self.assertEqual(
            page_pour_vue("catalogue:suggestions").cle, "catalogue_notices"
        )
        self.assertEqual(
            page_pour_vue("catalogue:notice_modifier").cle,
            "catalogue_modification",
        )
        self.assertEqual(
            page_pour_vue("catalogue:exemplaires").cle, "catalogue_exemplaires"
        )
        self.assertEqual(
            page_pour_vue("paniers:index").cle, "paniers_consultation"
        )
        self.assertEqual(
            page_pour_vue("paniers:ajouter_exemplaire").cle,
            "paniers_consultation",
        )
        self.assertEqual(page_pour_vue("prets:index").cle, "prets_consultation")
        self.assertEqual(
            page_pour_vue("periodiques:circulation").cle,
            "periodiques_circulation",
        )
        self.assertEqual(page_pour_vue("prets:retards").cle, "prets_consultation")
        self.assertEqual(
            page_pour_vue("prets:adherent").cle, "prets_consultation"
        )
        self.assertEqual(
            page_pour_vue("prets:historique").cle, "prets_consultation"
        )
        self.assertEqual(page_pour_vue("changelog:detail").cle, "suivi_travaux")

    def test_vues_publiques_et_techniques_exclues(self):
        exclues = (
            "home:index",
            "home:accessibilite",
            "home:administration",
            "robots",
            "accounts:login",
            "accounts:logout",
            "accounts:password_change",
            "accounts:password_change_done",
            "accounts:detail",
            "identite:personnalisation",
            "acces:groupes",
            "acces:groupe_detail",
            "acces:groupe_creer",
            "acces:groupe_modifier",
            "acces:groupe_supprimer",
            "paniers_admin:en_attente",
            "paniers_admin:valider",
        )
        for vue in exclues:
            with self.subTest(vue=vue):
                self.assertTrue(est_exclue(vue))
                self.assertIsNone(page_pour_vue(vue))
        self.assertTrue(est_exclue("admin:index"))
        self.assertFalse(est_exclue("catalogue:index"))
        self.assertNotIn("inconnue", page_pour_vue("catalogue:index").vues)

    @override_settings(ROOT_URLCONF="acces.tests_urls")
    def test_decouverte_automatique_d_une_nouvelle_app(self):
        catalogue = obtenir_catalogue()
        par_cle = {page.cle: page for page in catalogue.pages}
        self.assertIn("auto_nouvelle_index", par_cle)
        self.assertIn("auto_nouvelle_detail", par_cle)
        self.assertIn("auto_technique", par_cle)

        index = par_cle["auto_nouvelle_index"]
        self.assertEqual(index.vues, ("nouvelle:index",))
        self.assertEqual(index.groupe, "Nouvelle")
        self.assertEqual(index.libelle, "Page principale")
        self.assertIn("nouvelle:index", index.description)

        detail = par_cle["auto_nouvelle_detail"]
        self.assertEqual(detail.vues, ("nouvelle:detail",))
        self.assertEqual(detail.libelle, "Détail")

        technique = par_cle["auto_technique"]
        self.assertEqual(technique.vues, ("technique",))
        self.assertEqual(technique.groupe, "Application")
        self.assertEqual(technique.libelle, "Technique")
        self.assertEqual(technique.ordre, 1000)

        # Les pages déclarées et les exclusions existantes restent intactes.
        self.assertIn("catalogue_notices", par_cle)
        self.assertTrue(est_exclue("home:index"))
        self.assertIsNone(page_pour_vue("sans_nom"))

    def test_cache_invalide_apres_restauration_urlconf(self):
        with override_settings(ROOT_URLCONF="acces.tests_urls"):
            self.assertIn("auto_nouvelle_index", {p.cle for p in obtenir_catalogue().pages})
        self.assertNotIn("auto_nouvelle_index", {p.cle for p in obtenir_catalogue().pages})

    def test_declaration_en_double_refusee(self):
        config = SimpleNamespace(name="test")
        declarations = (
            [
                (
                    config,
                    {
                        "cle": "premiere_page",
                        "libelle": "Première",
                        "vues": ("catalogue:index",),
                    },
                ),
                (
                    config,
                    {
                        "cle": "seconde_page",
                        "libelle": "Seconde",
                        "vues": ("catalogue:index",),
                    },
                ),
            ],
            set(),
        )
        with patch.object(registre, "_charger_declarations", return_value=declarations):
            with self.assertRaisesMessage(ImproperlyConfigured, "appartient déjà"):
                _construire_catalogue(settings.ROOT_URLCONF)

    def test_cle_invalide_refusee(self):
        config = SimpleNamespace(name="test")
        declarations = (
            [
                (
                    config,
                    {
                        "cle": "Clé-Invalide",
                        "libelle": "Page",
                        "vues": ("catalogue:index",),
                    },
                )
            ],
            set(),
        )
        with patch.object(registre, "_charger_declarations", return_value=declarations):
            with self.assertRaisesMessage(ImproperlyConfigured, "doit être en minuscules"):
                _construire_catalogue(settings.ROOT_URLCONF)

    def test_exclusion_inconnue_refusee(self):
        with patch.object(
            registre,
            "_charger_declarations",
            return_value=([], {"vue:qui_n_existe_pas"}),
        ):
            with self.assertRaisesMessage(ImproperlyConfigured, "introuvable"):
                _construire_catalogue(settings.ROOT_URLCONF)

    def test_check_signale_un_registre_invalide(self):
        with patch(
            "acces.checks.obtenir_catalogue",
            side_effect=ImproperlyConfigured("Registre cassé"),
        ):
            erreurs = verifier_registre_acces(None)
        self.assertEqual(len(erreurs), 1)
        self.assertEqual(erreurs[0].id, "acces.E001")
        self.assertIn("Registre cassé", erreurs[0].msg)

    def test_check_valide_sur_le_projet(self):
        self.assertEqual(verifier_registre_acces(None), [])

    def test_codename_permission(self):
        self.assertEqual(
            codename_permission("catalogue_notices"), "page_catalogue_notices"
        )


class SynchronisationTest(TestCase):
    def test_synchronisation_cree_pages_et_permissions(self):
        synchroniser_pages()
        self.assertEqual(
            list(PageAcces.objects.values_list("cle", flat=True)),
            [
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
            ],
        )
        type_contenu = content_type_pages()
        self.assertEqual(type_contenu.app_label, "acces")
        self.assertEqual(type_contenu.model, "pageacces")
        permissions = {
            permission.codename: permission
            for permission in permissions_pages_qs()
        }
        self.assertEqual(
            set(permissions),
            {
                "page_adherents_lecteurs",
                "page_adherents_modification",
                "page_adherents_opac",
                "page_catalogue_notices",
                "page_catalogue_modification",
                "page_catalogue_exemplaires",
                "page_paniers_consultation",
                "page_prets_consultation",
                "page_periodiques_circulation",
                "page_suivi_travaux",
            },
        )
        for permission in permissions.values():
            self.assertEqual(permission.content_type_id, type_contenu.pk)
        self.assertEqual(
            permissions["page_catalogue_notices"].name,
            "Accès à la page Notices (Catalogue)",
        )

    def test_permissions_transversales_declarees_et_resolues(self):
        entrees = permissions_transversales()
        self.assertEqual(len(entrees), 1)
        entree = entrees[0]
        self.assertEqual(
            entree["permission"].content_type.app_label, "paniers"
        )
        self.assertEqual(
            entree["permission"].codename, "modifier_exemplaires_intersites"
        )
        self.assertEqual(
            entree["libelle"], "Modifier les exemplaires de tous les sites"
        )
        self.assertIn("partage d'un panier", entree["description"])
        self.assertEqual(
            entree["permission"].content_type.natural_key(),
            ("paniers", "panier"),
        )

    def test_synchronisation_idempotente(self):
        synchroniser_pages()
        pks_avant = set(PageAcces.objects.values_list("pk", flat=True))
        permissions_avant = set(
            permissions_pages_qs().values_list("pk", flat=True)
        )
        synchroniser_pages()
        self.assertEqual(set(PageAcces.objects.values_list("pk", flat=True)), pks_avant)
        self.assertEqual(
            set(permissions_pages_qs().values_list("pk", flat=True)),
            permissions_avant,
        )

    def test_synchronisation_met_a_jour_libelles(self):
        PageAcces.objects.filter(cle="catalogue_notices").update(libelle="Ancien")
        Permission.objects.filter(
            content_type=content_type_pages(),
            codename="page_catalogue_notices",
        ).update(name="Ancien nom")
        synchroniser_pages()
        self.assertEqual(
            PageAcces.objects.get(cle="catalogue_notices").libelle, "Notices"
        )
        self.assertEqual(
            Permission.objects.get(
                content_type=content_type_pages(),
                codename="page_catalogue_notices",
            ).name,
            "Accès à la page Notices (Catalogue)",
        )

    def test_synchronisation_supprime_les_permissions_obsoletes(self):
        type_contenu = content_type_pages()
        PageAcces.objects.create(
            cle="ancienne_page", libelle="Ancienne", groupe="Test"
        )
        ancienne = Permission.objects.create(
            content_type=type_contenu,
            codename="page_ancienne_page",
            name="Ancienne permission",
        )
        etrangere = Permission.objects.create(
            content_type=type_contenu,
            codename="permission_etrangere",
            name="Permission étrangère",
        )
        permission_compte = Permission.objects.get(
            content_type__app_label="accounts",
            content_type__model="compte",
            codename="view_compte",
        )
        groupe = Group.objects.create(name="Groupe test")
        groupe.permissions.add(ancienne, etrangere, permission_compte)

        synchroniser_pages()

        self.assertFalse(PageAcces.objects.filter(cle="ancienne_page").exists())
        self.assertFalse(Permission.objects.filter(pk=ancienne.pk).exists())
        self.assertTrue(Permission.objects.filter(pk=etrangere.pk).exists())
        self.assertFalse(groupe.permissions.filter(pk=ancienne.pk).exists())
        self.assertTrue(groupe.permissions.filter(pk=etrangere.pk).exists())
        self.assertTrue(groupe.permissions.filter(pk=permission_compte.pk).exists())

    def test_sections_pages_groupees_pour_le_formulaire(self):
        synchroniser_pages()
        sections = charger_sections_pages()
        self.assertEqual(
            [section["groupe"] for section in sections],
            ["Adhérents", "Catalogue", "Prêts", "Périodiques", "Suivi"],
        )
        self.assertEqual(
            [entree["page"].libelle for entree in sections[0]["pages"]],
            [
                "Adhérents",
                "Modification des adhérents",
                "Gestion des mots de passe OPAC",
            ],
        )
        self.assertEqual(
            [entree["page"].libelle for entree in sections[1]["pages"]],
            [
                "Notices",
                "Modification des notices",
                "Exemplaires",
                "Paniers d'exemplaires",
            ],
        )
        self.assertEqual(
            [entree["page"].libelle for entree in sections[2]["pages"]],
            ["Prêts (encours, retards et historique)"],
        )
        self.assertEqual(
            sections[2]["pages"][0]["permission"].codename,
            "page_prets_consultation",
        )
        self.assertEqual(
            [entree["page"].libelle for entree in sections[3]["pages"]],
            ["Circulation des périodiques"],
        )
        self.assertEqual(
            sections[3]["pages"][0]["permission"].codename,
            "page_periodiques_circulation",
        )
        self.assertEqual(
            sections[4]["pages"][0]["permission"].codename, "page_suivi_travaux"
        )

    def test_comptes_membres_excluent_les_superusers(self):
        Compte.objects.create_superuser(username="root", password="Secret123!")
        agent = Compte.objects.create_user(username="agent")
        self.assertEqual(comptes_membres_disponibles(), [agent])
