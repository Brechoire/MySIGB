"""Tests des partages de paniers et du calcul des rôles (lot 2)."""
from django.contrib.auth.models import Group, Permission
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.test import Client, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from acces.utilitaires_tests import donner_acces
from accounts.models import Compte
from catalogue.models import Exemplaire, Notice, Site
from paniers.models import LigneExemplaire, Panier, PartagePanier, RolePanier
from paniers.services import (
    PERMISSION_INTERSITES,
    ajouter_partage,
    modifier_role_partage,
    paniers_accessibles,
    paniers_ajoutables,
    partages_panier,
    role_effectif,
    role_suffisant,
    supprimer_partage,
)

ACCES_PANIERS = ("paniers_consultation",)


def _compte(
    username="agent",
    *,
    actif=True,
    site=None,
    staff=False,
    superuser=False,
    acces=(),
):
    if superuser:
        compte = Compte.objects.create_superuser(
            username=username, password="Secret123!"
        )
    else:
        compte = Compte.objects.create_user(
            username=username, password="Secret123!"
        )
    compte.force_password_change = False
    compte.is_active = actif
    compte.is_staff = staff
    compte.site = site
    compte.save()
    if acces and not superuser:
        donner_acces(compte, *acces)
    return compte


def _client_pour(compte):
    client = Client()
    client.force_login(compte)
    return client


class BasePartagesTest(TestCase):
    def setUp(self):
        self.site_anor = Site.objects.create(
            legacy_idlocation=1, libelle="Anor"
        )
        self.site_fourmies = Site.objects.create(
            legacy_idlocation=2, libelle="Fourmies"
        )
        self.notice = Notice.objects.create(
            legacy_notice_id=101, titre="Le roman secret"
        )
        self.exemplaire = Exemplaire.objects.create(
            legacy_expl_id=1001,
            code_barres="001234",
            notice=self.notice,
            site=self.site_anor,
        )
        self.agent = _compte(
            "agent",
            site=self.site_anor,
            acces=("paniers_consultation", "catalogue_exemplaires"),
        )
        self.autre = _compte(
            "autre",
            site=self.site_fourmies,
            acces=ACCES_PANIERS,
        )
        self.panier = Panier.objects.create(
            proprietaire=self.agent,
            nom="Inventaire jeunesse",
            commentaire="À vérifier samedi.",
        )


class ModelesPartagesTest(BasePartagesTest):
    def test_permission_intersites_explicite_existe(self):
        permission = Permission.objects.get(
            content_type__app_label="paniers",
            codename="modifier_exemplaires_intersites",
        )
        self.assertEqual(
            permission.name, "Modifier les exemplaires de tous les sites"
        )
        self.assertEqual(
            PERMISSION_INTERSITES, "paniers.modifier_exemplaires_intersites"
        )

    def test_partage_exige_exactement_un_destinataire(self):
        with self.assertRaises(ValidationError):
            PartagePanier.objects.create(
                panier=self.panier,
                role=RolePanier.LECTEUR,
            )
        with self.assertRaises(ValidationError):
            PartagePanier.objects.create(
                panier=self.panier,
                role=RolePanier.LECTEUR,
                compte=self.autre,
                site=self.site_fourmies,
            )
        with self.assertRaises(IntegrityError), transaction.atomic():
            PartagePanier.objects.bulk_create(
                [
                    PartagePanier(
                        panier=self.panier,
                        role=RolePanier.LECTEUR,
                    )
                ]
            )
        with self.assertRaises(IntegrityError), transaction.atomic():
            PartagePanier.objects.bulk_create(
                [
                    PartagePanier(
                        panier=self.panier,
                        role=RolePanier.LECTEUR,
                        compte=self.autre,
                        groupe=Group.objects.create(name="Groupe"),
                    )
                ]
            )
        self.assertEqual(PartagePanier.objects.count(), 0)

    def test_role_livre_refuse_en_base(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            PartagePanier.objects.bulk_create(
                [
                    PartagePanier(
                        panier=self.panier,
                        role="invite",
                        compte=self.autre,
                    )
                ]
            )

    def test_unicite_par_destinataire_et_meme_cible_sur_autre_panier(self):
        groupe = Group.objects.create(name="Équipe")
        partage = PartagePanier.objects.create(
            panier=self.panier,
            role=RolePanier.LECTEUR,
            compte=self.autre,
        )
        with self.assertRaises(IntegrityError), transaction.atomic():
            PartagePanier.objects.create(
                panier=self.panier,
                role=RolePanier.CONTRIBUTEUR,
                compte=self.autre,
            )
        with self.assertRaises(IntegrityError), transaction.atomic():
            PartagePanier.objects.create(
                panier=self.panier,
                role=RolePanier.LECTEUR,
                groupe=groupe,
            )
            PartagePanier.objects.create(
                panier=self.panier,
                role=RolePanier.CONTRIBUTEUR,
                groupe=groupe,
            )
        autre_panier = Panier.objects.create(
            proprietaire=self.agent, nom="Autre panier"
        )
        autre_partage = PartagePanier.objects.create(
            panier=autre_panier,
            role=RolePanier.CONTRIBUTEUR,
            compte=self.autre,
        )
        self.assertNotEqual(partage.pk, autre_partage.pk)
        # Un même panier peut viser le même compte et un groupe distinct.
        partage_groupe = PartagePanier.objects.create(
            panier=self.panier,
            role=RolePanier.GESTIONNAIRE,
            groupe=groupe,
        )
        self.assertEqual(
            PartagePanier.objects.filter(panier=self.panier).count(), 2
        )
        self.assertEqual(partage_groupe.libelle_cible, "Équipe")

    def test_suppressions_en_cascade_des_partages(self):
        groupe = Group.objects.create(name="Équipe")
        partage_compte = PartagePanier.objects.create(
            panier=self.panier,
            role=RolePanier.LECTEUR,
            compte=self.autre,
        )
        partage_groupe = PartagePanier.objects.create(
            panier=self.panier,
            role=RolePanier.LECTEUR,
            groupe=groupe,
        )
        partage_site = PartagePanier.objects.create(
            panier=self.panier,
            role=RolePanier.LECTEUR,
            site=self.site_fourmies,
        )
        self.autre.delete()
        self.assertFalse(
            PartagePanier.objects.filter(pk=partage_compte.pk).exists()
        )
        groupe.delete()
        self.assertFalse(
            PartagePanier.objects.filter(pk=partage_groupe.pk).exists()
        )
        self.site_fourmies.delete()
        self.assertFalse(
            PartagePanier.objects.filter(pk=partage_site.pk).exists()
        )
        PartagePanier.objects.create(
            panier=self.panier,
            role=RolePanier.LECTEUR,
            site=self.site_anor,
        )
        self.panier.delete()
        self.assertEqual(PartagePanier.objects.count(), 0)

    def test_libelles_de_cible(self):
        self.autre.first_name = "Jeanne"
        self.autre.last_name = "Dupont"
        self.autre.save()
        partage_compte = PartagePanier.objects.create(
            panier=self.panier,
            role=RolePanier.LECTEUR,
            compte=self.autre,
        )
        partage_site = PartagePanier.objects.create(
            panier=self.panier,
            role=RolePanier.CONTRIBUTEUR,
            site=self.site_anor,
        )
        self.assertEqual(partage_compte.libelle_cible, "Jeanne Dupont (@autre)")
        self.assertEqual(partage_compte.type_cible, "compte")
        self.assertEqual(partage_site.libelle_cible, "Anor")
        self.assertEqual(partage_site.type_cible, "site")


class RolesPartagesTest(BasePartagesTest):
    def test_proprietaire_a_toujours_le_role_proprietaire(self):
        self.assertEqual(
            role_effectif(self.panier, self.agent), RolePanier.PROPRIETAIRE
        )
        self.assertIsNone(role_effectif(self.panier, self.autre))

    def test_role_direct_et_hierarchie(self):
        for role in RolePanier:
            with self.subTest(role=role):
                partage = PartagePanier.objects.create(
                    panier=self.panier,
                    role=role,
                    compte=self.autre,
                )
                self.assertEqual(role_effectif(self.panier, self.autre), role)
                partage.delete()
        self.assertTrue(role_suffisant("gestionnaire", "contributeur"))
        self.assertFalse(role_suffisant("lecteur", "contributeur"))
        self.assertFalse(role_suffisant(None, "lecteur"))

    def test_role_par_groupe_et_revocation_immediate(self):
        groupe = Group.objects.create(name="Équipe")
        self.autre.groups.add(groupe)
        partage = PartagePanier.objects.create(
            panier=self.panier,
            role=RolePanier.CONTRIBUTEUR,
            groupe=groupe,
        )
        self.assertEqual(
            role_effectif(self.panier, self.autre), RolePanier.CONTRIBUTEUR
        )
        self.autre.groups.remove(groupe)
        self.assertIsNone(role_effectif(self.panier, self.autre))
        self.autre.groups.add(groupe)
        partage.delete()
        self.assertIsNone(role_effectif(self.panier, self.autre))

    def test_role_par_site_et_changement_de_site(self):
        PartagePanier.objects.create(
            panier=self.panier,
            role=RolePanier.LECTEUR,
            site=self.site_fourmies,
        )
        self.assertEqual(
            role_effectif(self.panier, self.autre), RolePanier.LECTEUR
        )
        self.autre.site = self.site_anor
        self.autre.save(update_fields=["site"])
        self.assertIsNone(role_effectif(self.panier, self.autre))
        self.autre.site = None
        self.autre.save(update_fields=["site"])
        self.assertIsNone(role_effectif(self.panier, self.autre))

    def test_role_le_plus_eleve_parmi_plusieurs_partages(self):
        groupe = Group.objects.create(name="Équipe")
        self.autre.groups.add(groupe)
        PartagePanier.objects.create(
            panier=self.panier,
            role=RolePanier.LECTEUR,
            compte=self.autre,
        )
        partage_groupe = PartagePanier.objects.create(
            panier=self.panier,
            role=RolePanier.GESTIONNAIRE,
            groupe=groupe,
        )
        PartagePanier.objects.create(
            panier=self.panier,
            role=RolePanier.CONTRIBUTEUR,
            site=self.site_fourmies,
        )
        self.assertEqual(
            role_effectif(self.panier, self.autre),
            RolePanier.GESTIONNAIRE,
        )
        partage_groupe.delete()
        self.assertEqual(
            role_effectif(self.panier, self.autre),
            RolePanier.CONTRIBUTEUR,
        )

    def test_compte_inactif_sans_role_ni_panier_accessible(self):
        PartagePanier.objects.create(
            panier=self.panier,
            role=RolePanier.PROPRIETAIRE,
            compte=self.autre,
        )
        self.autre.is_active = False
        self.autre.save(update_fields=["is_active"])
        self.assertIsNone(role_effectif(self.panier, self.autre))
        self.assertFalse(
            paniers_accessibles(self.autre).filter(pk=self.panier.pk).exists()
        )
        self.autre.is_active = True
        self.autre.save(update_fields=["is_active"])
        self.assertEqual(
            role_effectif(self.panier, self.autre), RolePanier.PROPRIETAIRE
        )

    def test_paniers_accessibles_avec_role_sans_doublon(self):
        partage_groupe = Group.objects.create(name="Équipe")
        self.autre.groups.add(partage_groupe)
        PartagePanier.objects.create(
            panier=self.panier,
            role=RolePanier.LECTEUR,
            compte=self.autre,
        )
        PartagePanier.objects.create(
            panier=self.panier,
            role=RolePanier.CONTRIBUTEUR,
            groupe=partage_groupe,
        )
        PartagePanier.objects.create(
            panier=self.panier,
            role=RolePanier.GESTIONNAIRE,
            site=self.site_fourmies,
        )
        autre_panier = Panier.objects.create(
            proprietaire=self.agent, nom="Panier de l'agent"
        )
        paniers = list(paniers_accessibles(self.autre))
        self.assertEqual([p.pk for p in paniers], [self.panier.pk])
        self.assertEqual(
            paniers[0].role_effectif, RolePanier.GESTIONNAIRE
        )
        self.assertEqual(
            set(paniers_accessibles(self.agent).values_list("pk", flat=True)),
            {self.panier.pk, autre_panier.pk},
        )
        self.assertFalse(
            paniers_accessibles(self.autre)
            .filter(pk=autre_panier.pk)
            .exists()
        )

    def test_filtres_par_role_minimum(self):
        PartagePanier.objects.create(
            panier=self.panier,
            role=RolePanier.LECTEUR,
            compte=self.autre,
        )
        self.assertFalse(paniers_ajoutables(self.autre).exists())
        self.assertFalse(
            paniers_accessibles(self.autre, RolePanier.CONTRIBUTEUR).exists()
        )
        PartagePanier.objects.filter(panier=self.panier).update(
            role=RolePanier.CONTRIBUTEUR
        )
        self.assertEqual(
            list(paniers_ajoutables(self.autre).values_list("pk", flat=True)),
            [self.panier.pk],
        )
        self.assertFalse(
            paniers_accessibles(self.autre, RolePanier.GESTIONNAIRE).exists()
        )

    def test_superuser_ne_contourne_pas_la_confidentialite(self):
        root = _compte("root", superuser=True)
        self.assertFalse(paniers_accessibles(root).exists())
        self.assertIsNone(role_effectif(self.panier, root))
        PartagePanier.objects.create(
            panier=self.panier,
            role=RolePanier.PROPRIETAIRE,
            compte=root,
        )
        self.assertEqual(
            role_effectif(self.panier, root), RolePanier.PROPRIETAIRE
        )


class ServicesPartagesTest(BasePartagesTest):
    def test_ajouter_modifier_et_supprimer_un_partage(self):
        ancien = self.panier.modifie_le
        partage = ajouter_partage(
            self.panier, RolePanier.LECTEUR, compte=self.autre
        )
        self.assertEqual(partage.role, RolePanier.LECTEUR)
        self.panier.refresh_from_db()
        self.assertGreaterEqual(self.panier.modifie_le, ancien)
        modifier_role_partage(partage, RolePanier.GESTIONNAIRE)
        partage.refresh_from_db()
        self.assertEqual(partage.role, RolePanier.GESTIONNAIRE)
        supprimer_partage(partage)
        self.assertEqual(partages_panier(self.panier).count(), 0)

    def test_ajout_d_un_doublon_refuse_par_validation(self):
        ajouter_partage(self.panier, RolePanier.LECTEUR, compte=self.autre)
        with self.assertRaises(ValidationError):
            ajouter_partage(
                self.panier, RolePanier.CONTRIBUTEUR, compte=self.autre
            )
        self.assertEqual(
            partages_panier(self.panier).get().role, RolePanier.LECTEUR
        )

    def test_ajout_avec_plusieurs_cibles_refuse(self):
        with self.assertRaises(ValidationError):
            ajouter_partage(
                self.panier,
                RolePanier.LECTEUR,
                compte=self.autre,
                site=self.site_fourmies,
            )

    def test_partages_panier_charge_les_cibles_sans_requete_supplementaire(self):
        groupe = Group.objects.create(name="Équipe")
        ajouter_partage(
            self.panier, RolePanier.LECTEUR, compte=self.autre
        )
        ajouter_partage(
            self.panier, RolePanier.CONTRIBUTEUR, groupe=groupe
        )
        ajouter_partage(
            self.panier, RolePanier.GESTIONNAIRE, site=self.site_fourmies
        )
        with self.assertNumQueries(1):
            partages = list(partages_panier(self.panier))
            self.assertEqual(
                {partage.libelle_cible for partage in partages},
                {"@autre", "Équipe", "Fourmies"},
            )

    def test_client_panier_accessible_par_partage(self):
        ajouter_partage(
            self.panier, RolePanier.LECTEUR, compte=self.autre
        )
        client = Client()
        client.force_login(self.autre)
        reponse = client.get(f"/paniers/{self.panier.pk}/")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Inventaire jeunesse")


class AccesVuesPartagesTest(BasePartagesTest):
    def _partager(self, role, compte):
        return PartagePanier.objects.create(
            panier=self.panier,
            role=role,
            compte=compte,
        )

    def _url_modifier(self):
        return reverse("paniers:modifier", args=[self.panier.pk])

    def _url_supprimer(self):
        return reverse("paniers:supprimer", args=[self.panier.pk])

    def _url_partages(self):
        return reverse("paniers:partages", args=[self.panier.pk])

    def test_lecteur_consulte_sans_pouvoir_agir(self):
        self._partager(RolePanier.LECTEUR, self.autre)
        cible = _compte("cible", acces=ACCES_PANIERS)
        partage_cible = PartagePanier.objects.create(
            panier=self.panier,
            role=RolePanier.LECTEUR,
            compte=cible,
        )
        client = _client_pour(self.autre)

        detail = client.get(reverse("paniers:detail", args=[self.panier.pk]))
        self.assertEqual(detail.status_code, 200)
        self.assertContains(detail, "Rôle : Lecteur")
        self.assertContains(detail, "Inventaire jeunesse")
        for url in (
            self._url_modifier(),
            self._url_supprimer(),
            self._url_partages(),
        ):
            self.assertNotContains(detail, url)

        self.assertEqual(client.get(self._url_modifier()).status_code, 403)
        self.assertEqual(
            client.post(self._url_modifier(), {"nom": "Détourné"}).status_code,
            403,
        )
        self.assertEqual(client.get(self._url_supprimer()).status_code, 403)
        self.assertEqual(
            client.post(self._url_supprimer()).status_code, 403
        )
        self.assertEqual(client.get(self._url_partages()).status_code, 403)
        self.assertEqual(
            client.post(
                reverse("paniers:ajouter_partage", args=[self.panier.pk]),
                {"destinataire": f"compte:{cible.pk}", "role": "lecteur"},
            ).status_code,
            403,
        )
        self.assertEqual(
            client.post(
                reverse(
                    "paniers:modifier_partage",
                    args=[self.panier.pk, partage_cible.pk],
                ),
                {"role": "gestionnaire"},
            ).status_code,
            403,
        )
        self.assertEqual(
            client.post(
                reverse(
                    "paniers:supprimer_partage",
                    args=[self.panier.pk, partage_cible.pk],
                )
            ).status_code,
            403,
        )

        ajout = client.post(
            reverse("paniers:ajouter_exemplaire"),
            {"exemplaire": self.exemplaire.pk, "panier": self.panier.pk},
        )
        self.assertEqual(ajout.status_code, 200)
        self.assertContains(ajout, "Aucun panier disponible")
        self.assertNotContains(ajout, "Inventaire jeunesse")
        self.assertEqual(LigneExemplaire.objects.count(), 0)

        page_ajout = client.get(
            reverse("paniers:ajouter_exemplaire"),
            {"exemplaire": self.exemplaire.pk},
        )
        self.assertEqual(page_ajout.status_code, 200)
        self.assertNotContains(page_ajout, "Inventaire jeunesse")
        self.assertContains(page_ajout, "Aucun panier disponible")

    def test_contributeur_ajoute_sans_modifier_supprimer_ni_partager(self):
        self._partager(RolePanier.CONTRIBUTEUR, self.autre)
        client = _client_pour(self.autre)
        url_ajout = reverse("paniers:ajouter_exemplaire")

        page_ajout = client.get(
            url_ajout, {"exemplaire": self.exemplaire.pk}
        )
        self.assertEqual(page_ajout.status_code, 200)
        self.assertContains(page_ajout, "Inventaire jeunesse")

        reponse = client.post(
            url_ajout,
            {"exemplaire": self.exemplaire.pk, "panier": self.panier.pk},
        )
        self.assertRedirects(
            reponse, reverse("paniers:detail", args=[self.panier.pk])
        )
        ligne = LigneExemplaire.objects.get()
        self.assertEqual(ligne.panier, self.panier)
        self.assertEqual(ligne.ajoute_par, self.autre)

        self.assertEqual(client.get(self._url_modifier()).status_code, 403)
        self.assertEqual(
            client.post(self._url_modifier(), {"nom": "Détourné"}).status_code,
            403,
        )
        self.assertEqual(client.get(self._url_supprimer()).status_code, 403)
        self.assertEqual(
            client.post(self._url_supprimer()).status_code, 403
        )
        self.assertEqual(client.get(self._url_partages()).status_code, 403)

    def test_gestionnaire_modifie_sans_supprimer_ni_partager(self):
        self._partager(RolePanier.GESTIONNAIRE, self.autre)
        client = _client_pour(self.autre)
        detail = client.get(reverse("paniers:detail", args=[self.panier.pk]))
        self.assertEqual(detail.status_code, 200)
        self.assertContains(detail, self._url_modifier())
        self.assertNotContains(detail, self._url_supprimer())
        self.assertNotContains(detail, self._url_partages())

        reponse = client.post(
            self._url_modifier(),
            {"nom": "Inventaire adulte", "commentaire": "Relu."},
        )
        self.assertRedirects(
            reponse, reverse("paniers:detail", args=[self.panier.pk])
        )
        self.panier.refresh_from_db()
        self.assertEqual(self.panier.nom, "Inventaire adulte")
        self.assertEqual(self.panier.proprietaire, self.agent)

        self.assertEqual(client.get(self._url_supprimer()).status_code, 403)
        self.assertEqual(
            client.post(self._url_supprimer()).status_code, 403
        )
        self.assertEqual(client.get(self._url_partages()).status_code, 403)

    def test_proprietaire_partage_puis_supprime_le_panier(self):
        self._partager(RolePanier.PROPRIETAIRE, self.autre)
        cible = _compte("cible", acces=ACCES_PANIERS)
        client = _client_pour(self.autre)
        url_partages = self._url_partages()

        page = client.get(url_partages)
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "Gérer les partages")

        reponse = client.post(
            reverse("paniers:ajouter_partage", args=[self.panier.pk]),
            {"destinataire": f"compte:{cible.pk}", "role": "lecteur"},
        )
        self.assertRedirects(reponse, url_partages)
        partage = PartagePanier.objects.get(panier=self.panier, compte=cible)

        reponse = client.post(
            reverse(
                "paniers:modifier_partage",
                args=[self.panier.pk, partage.pk],
            ),
            {"role": "gestionnaire"},
        )
        self.assertRedirects(reponse, url_partages)
        partage.refresh_from_db()
        self.assertEqual(partage.role, RolePanier.GESTIONNAIRE)

        reponse = client.post(
            reverse(
                "paniers:supprimer_partage",
                args=[self.panier.pk, partage.pk],
            )
        )
        self.assertRedirects(reponse, url_partages)
        self.assertFalse(PartagePanier.objects.filter(pk=partage.pk).exists())

        reponse = client.post(self._url_supprimer())
        self.assertRedirects(reponse, reverse("paniers:index"))
        self.assertFalse(Panier.objects.filter(pk=self.panier.pk).exists())

    def test_personnel_sans_privilege_et_compte_inactif_refuses(self):
        staff = _compte("chef", staff=True)
        self._partager(RolePanier.PROPRIETAIRE, staff)
        self.assertEqual(
            _client_pour(staff)
            .get(reverse("paniers:detail", args=[self.panier.pk]))
            .status_code,
            403,
        )

        inactif = _compte("inactif", actif=False, acces=ACCES_PANIERS)
        self._partager(RolePanier.PROPRIETAIRE, inactif)
        self.assertIn(
            _client_pour(inactif)
            .get(reverse("paniers:detail", args=[self.panier.pk]))
            .status_code,
            (302, 403),
        )

    def test_aucun_acces_renvoie_404_meme_pour_superuser(self):
        temoin = _compte("temoin", acces=ACCES_PANIERS)
        root = _compte("root", superuser=True)
        urls = (
            self._url_modifier(),
            self._url_supprimer(),
            self._url_partages(),
        )
        for client in (_client_pour(temoin), _client_pour(root)):
            detail = client.get(
                reverse("paniers:detail", args=[self.panier.pk])
            )
            self.assertEqual(detail.status_code, 404)
            for url in urls:
                self.assertEqual(client.get(url).status_code, 404)
        self.assertEqual(
            _client_pour(root)
            .post(
                reverse("paniers:ajouter_partage", args=[self.panier.pk]),
                {"destinataire": f"compte:{temoin.pk}", "role": "lecteur"},
            )
            .status_code,
            404,
        )

    def test_partage_ne_donne_pas_le_droit_de_modifier_une_notice(self):
        porteur = _compte("porteur", acces=ACCES_PANIERS)
        self._partager(RolePanier.PROPRIETAIRE, porteur)
        self.assertFalse(
            porteur.has_perm("acces.page_catalogue_modification")
        )
        self.assertFalse(porteur.has_perm(PERMISSION_INTERSITES))
        reponse = _client_pour(porteur).get(
            reverse(
                "catalogue:notice_modifier",
                args=[self.notice.legacy_notice_id],
            )
        )
        self.assertEqual(reponse.status_code, 403)

    def test_cumul_et_revocation_de_groupe_en_vue(self):
        groupe = Group.objects.create(name="Équipe")
        self.autre.groups.add(groupe)
        self._partager(RolePanier.LECTEUR, self.autre)
        partage_groupe = PartagePanier.objects.create(
            panier=self.panier,
            role=RolePanier.GESTIONNAIRE,
            groupe=groupe,
        )
        client = _client_pour(self.autre)
        self.assertEqual(client.get(self._url_modifier()).status_code, 200)

        self.autre.groups.remove(groupe)
        self.assertEqual(client.get(self._url_modifier()).status_code, 403)
        self.assertEqual(
            client.get(
                reverse("paniers:detail", args=[self.panier.pk])
            ).status_code,
            200,
        )
        partage_groupe.delete()
        self.autre.groups.add(groupe)
        self.assertEqual(client.get(self._url_modifier()).status_code, 403)
        PartagePanier.objects.filter(
            panier=self.panier, compte=self.autre
        ).delete()
        self.assertEqual(
            client.get(
                reverse("paniers:detail", args=[self.panier.pk])
            ).status_code,
            404,
        )

    def test_changement_de_site_met_a_jour_l_acces(self):
        PartagePanier.objects.create(
            panier=self.panier,
            role=RolePanier.LECTEUR,
            site=self.site_fourmies,
        )
        client = _client_pour(self.autre)
        url = reverse("paniers:detail", args=[self.panier.pk])
        self.assertEqual(client.get(url).status_code, 200)
        self.autre.site = self.site_anor
        self.autre.save(update_fields=["site"])
        self.assertEqual(client.get(url).status_code, 404)

    def test_index_affiche_le_role_le_plus_eleve_sans_doublon(self):
        groupe = Group.objects.create(name="Équipe")
        self.autre.groups.add(groupe)
        self._partager(RolePanier.LECTEUR, self.autre)
        PartagePanier.objects.create(
            panier=self.panier,
            role=RolePanier.GESTIONNAIRE,
            groupe=groupe,
        )
        reponse = _client_pour(self.autre).get(reverse("paniers:index"))
        self.assertEqual(reponse.status_code, 200)
        paniers = list(reponse.context["page"].object_list)
        self.assertEqual([panier.pk for panier in paniers], [self.panier.pk])
        self.assertEqual(paniers[0].role_effectif, RolePanier.GESTIONNAIRE)
        contenu = reponse.content.decode()
        self.assertEqual(contenu.count("Inventaire jeunesse"), 1)
        self.assertContains(reponse, "Gestionnaire")
        self.assertContains(reponse, "Partagé par agent")

    def test_ajouter_exemplaire_propose_les_paniers_contributeur(self):
        panier_lecture = Panier.objects.create(
            proprietaire=self.agent,
            nom="Lecture seule",
        )
        PartagePanier.objects.create(
            panier=panier_lecture,
            role=RolePanier.LECTEUR,
            compte=self.autre,
        )
        self._partager(RolePanier.CONTRIBUTEUR, self.autre)
        client = _client_pour(self.autre)
        url = reverse("paniers:ajouter_exemplaire")
        page = client.get(url, {"exemplaire": self.exemplaire.pk})
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "Inventaire jeunesse")
        self.assertNotContains(page, "Lecture seule")

        refuse = client.post(
            url,
            {"exemplaire": self.exemplaire.pk, "panier": panier_lecture.pk},
        )
        self.assertEqual(refuse.status_code, 200)
        self.assertEqual(LigneExemplaire.objects.count(), 0)

        accepte = client.post(
            url,
            {"exemplaire": self.exemplaire.pk, "panier": self.panier.pk},
        )
        self.assertRedirects(
            accepte, reverse("paniers:detail", args=[self.panier.pk])
        )
        self.assertEqual(
            LigneExemplaire.objects.get().panier_id, self.panier.pk
        )


class GestionPartagesVuesTest(BasePartagesTest):
    def setUp(self):
        super().setUp()
        self.client = _client_pour(self.agent)
        self.url_partages = reverse(
            "paniers:partages", args=[self.panier.pk]
        )

    def _ajouter_url(self):
        return reverse("paniers:ajouter_partage", args=[self.panier.pk])

    def _modifier_url(self, partage):
        return reverse(
            "paniers:modifier_partage",
            args=[self.panier.pk, partage.pk],
        )

    def _supprimer_url(self, partage):
        return reverse(
            "paniers:supprimer_partage",
            args=[self.panier.pk, partage.pk],
        )

    def test_page_partages_vide_structuree_et_accessible(self):
        reponse = self.client.get(self.url_partages)
        self.assertEqual(reponse.status_code, 200)
        for attendu in (
            "Partages du panier",
            "Ce panier est privé",
            "Niveaux de partage",
            'for="id_destinataire"',
            'id="id_destinataire"',
            'for="id_role"',
            'id="id_role"',
            'aria-describedby="destinataire-aide"',
            'aria-describedby="role-aide"',
            'id="destinataire-aide"',
            'id="role-aide"',
            "<caption",
            'scope="col"',
            'scope="row"',
            'role="region"',
            'tabindex="0"',
            'aria-label="Niveaux de partage d\'un panier"',
            "Lecteur",
            "Contributeur",
            "Gestionnaire",
            "Propriétaire",
        ):
            with self.subTest(attendu=attendu):
                self.assertContains(reponse, attendu)
        self.assertContains(
            reponse,
            f'action="{self._ajouter_url()}"',
            count=1,
        )
        self.assertNotContains(reponse, "retirer le partage")
        navigation = reponse.context["navigation"]
        self.assertEqual(navigation["module_actif"], "catalogue")
        panier = next(
            groupe
            for groupe in navigation["sidebar_groupes"]
            if groupe["titre"] == "Panier"
        )
        self.assertTrue(panier["liens"][0]["actif"])

    def test_ajout_partage_compte_groupe_et_site(self):
        groupe = Group.objects.create(name="Équipe")
        reponse = self.client.post(
            self._ajouter_url(),
            {
                "destinataire": f"compte:{self.autre.pk}",
                "role": RolePanier.CONTRIBUTEUR,
            },
        )
        self.assertRedirects(reponse, self.url_partages)
        self.assertTrue(
            PartagePanier.objects.filter(
                panier=self.panier,
                compte=self.autre,
                role=RolePanier.CONTRIBUTEUR,
            ).exists()
        )

        reponse = self.client.post(
            self._ajouter_url(),
            {
                "destinataire": f"groupe:{groupe.pk}",
                "role": RolePanier.GESTIONNAIRE,
            },
        )
        self.assertRedirects(reponse, self.url_partages)
        self.assertTrue(
            PartagePanier.objects.filter(
                panier=self.panier,
                groupe=groupe,
                role=RolePanier.GESTIONNAIRE,
            ).exists()
        )

        reponse = self.client.post(
            self._ajouter_url(),
            {
                "destinataire": f"site:{self.site_fourmies.pk}",
                "role": RolePanier.LECTEUR,
            },
        )
        self.assertRedirects(reponse, self.url_partages)
        self.assertTrue(
            PartagePanier.objects.filter(
                panier=self.panier,
                site=self.site_fourmies,
                role=RolePanier.LECTEUR,
            ).exists()
        )
        self.assertEqual(
            role_effectif(self.panier, self.autre),
            RolePanier.CONTRIBUTEUR,
        )

    def test_ajout_partage_refuse_doublon_cible_et_role_invalides(self):
        PartagePanier.objects.create(
            panier=self.panier,
            role=RolePanier.LECTEUR,
            compte=self.autre,
        )
        cible = _compte("cible", acces=ACCES_PANIERS)

        reponse = self.client.post(
            self._ajouter_url(),
            {
                "destinataire": f"compte:{self.autre.pk}",
                "role": RolePanier.GESTIONNAIRE,
            },
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertTrue(reponse.context["form"].errors["destinataire"])
        self.assertEqual(PartagePanier.objects.count(), 1)

        for destinataire in (
            "",
            "compte:999999",
            f"compte:{self.agent.pk}",
        ):
            with self.subTest(destinataire=destinataire):
                reponse = self.client.post(
                    self._ajouter_url(),
                    {
                        "destinataire": destinataire,
                        "role": RolePanier.LECTEUR,
                    },
                )
                self.assertEqual(reponse.status_code, 200)
                self.assertTrue(reponse.context["form"].errors["destinataire"])
        self.assertEqual(PartagePanier.objects.count(), 1)

        reponse = self.client.post(
            self._ajouter_url(),
            {
                "destinataire": f"compte:{cible.pk}",
                "role": "invite",
            },
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertTrue(reponse.context["form"].errors["role"])
        self.assertEqual(PartagePanier.objects.count(), 1)

    def test_modification_role_et_role_invalide(self):
        partage = PartagePanier.objects.create(
            panier=self.panier,
            role=RolePanier.LECTEUR,
            compte=self.autre,
        )
        url = self._modifier_url(partage)
        reponse = self.client.post(url, {"role": RolePanier.GESTIONNAIRE})
        self.assertRedirects(reponse, self.url_partages)
        partage.refresh_from_db()
        self.assertEqual(partage.role, RolePanier.GESTIONNAIRE)

        reponse = self.client.post(url, {"role": "invite"}, follow=True)
        self.assertRedirects(reponse, self.url_partages)
        self.assertContains(reponse, "Le rôle choisi est invalide.")
        partage.refresh_from_db()
        self.assertEqual(partage.role, RolePanier.GESTIONNAIRE)

        self.assertEqual(self.client.get(url).status_code, 405)

    def test_suppression_partage_retire_acces_et_delegue_perd_le_sien(self):
        partage = PartagePanier.objects.create(
            panier=self.panier,
            role=RolePanier.LECTEUR,
            compte=self.autre,
        )
        client_autre = _client_pour(self.autre)
        detail = reverse("paniers:detail", args=[self.panier.pk])
        self.assertEqual(client_autre.get(detail).status_code, 200)

        reponse = self.client.post(self._supprimer_url(partage))
        self.assertRedirects(reponse, self.url_partages)
        self.assertFalse(PartagePanier.objects.filter(pk=partage.pk).exists())
        self.assertEqual(client_autre.get(detail).status_code, 404)

        delegue = _compte("delegue", acces=ACCES_PANIERS)
        partage_delegue = PartagePanier.objects.create(
            panier=self.panier,
            role=RolePanier.PROPRIETAIRE,
            compte=delegue,
        )
        client_delegue = _client_pour(delegue)
        self.assertEqual(client_delegue.get(self.url_partages).status_code, 200)
        reponse = client_delegue.post(self._supprimer_url(partage_delegue))
        self.assertRedirects(reponse, reverse("paniers:index"))
        self.assertEqual(client_delegue.get(self.url_partages).status_code, 404)

    def test_actions_refusees_aux_roles_inferieurs_et_hors_panier(self):
        cible = _compte("cible", acces=ACCES_PANIERS)
        partage_cible = PartagePanier.objects.create(
            panier=self.panier,
            role=RolePanier.LECTEUR,
            compte=cible,
        )
        for index, role in enumerate(
            (
                RolePanier.LECTEUR,
                RolePanier.CONTRIBUTEUR,
                RolePanier.GESTIONNAIRE,
            )
        ):
            utilisateur = _compte(
                f"role-{index}",
                acces=ACCES_PANIERS,
            )
            PartagePanier.objects.create(
                panier=self.panier,
                role=role,
                compte=utilisateur,
            )
            client = _client_pour(utilisateur)
            with self.subTest(role=role):
                self.assertEqual(client.get(self.url_partages).status_code, 403)
                self.assertEqual(
                    client.post(
                        self._ajouter_url(),
                        {"destinataire": "", "role": "lecteur"},
                    ).status_code,
                    403,
                )
                self.assertEqual(
                    client.post(
                        self._modifier_url(partage_cible),
                        {"role": "gestionnaire"},
                    ).status_code,
                    403,
                )
                self.assertEqual(
                    client.post(self._supprimer_url(partage_cible)).status_code,
                    403,
                )
        partage_cible.refresh_from_db()
        self.assertEqual(partage_cible.role, RolePanier.LECTEUR)

        sans_partage = _compte("sans-partage", acces=ACCES_PANIERS)
        client = _client_pour(sans_partage)
        self.assertEqual(client.get(self.url_partages).status_code, 404)
        self.assertEqual(
            client.post(
                self._ajouter_url(),
                {"destinataire": f"compte:{cible.pk}", "role": "lecteur"},
            ).status_code,
            404,
        )
        self.assertEqual(
            client.post(
                self._modifier_url(partage_cible),
                {"role": "gestionnaire"},
            ).status_code,
            404,
        )

        autre_panier = Panier.objects.create(
            proprietaire=self.autre,
            nom="Panier voisin",
        )
        partage_voisin = PartagePanier.objects.create(
            panier=autre_panier,
            role=RolePanier.LECTEUR,
            compte=cible,
        )
        reponse = self.client.post(
            reverse(
                "paniers:supprimer_partage",
                args=[self.panier.pk, partage_voisin.pk],
            )
        )
        self.assertEqual(reponse.status_code, 404)
        self.assertTrue(
            PartagePanier.objects.filter(pk=partage_voisin.pk).exists()
        )

    def test_vues_de_partage_post_uniquement_et_csrf(self):
        partage = PartagePanier.objects.create(
            panier=self.panier,
            role=RolePanier.LECTEUR,
            compte=self.autre,
        )
        self.assertEqual(self.client.get(self._ajouter_url()).status_code, 405)
        self.assertEqual(
            self.client.get(self._modifier_url(partage)).status_code, 405
        )
        self.assertEqual(
            self.client.get(self._supprimer_url(partage)).status_code, 405
        )

        client_csrf = Client(enforce_csrf_checks=True)
        client_csrf.force_login(self.agent)
        cible = _compte("cible-csrf", acces=ACCES_PANIERS)
        self.assertEqual(
            client_csrf.post(
                self._ajouter_url(),
                {"destinataire": f"compte:{cible.pk}", "role": "lecteur"},
            ).status_code,
            403,
        )
        self.assertEqual(
            client_csrf.post(
                self._modifier_url(partage),
                {"role": RolePanier.GESTIONNAIRE},
            ).status_code,
            403,
        )
        self.assertEqual(
            client_csrf.post(self._supprimer_url(partage)).status_code,
            403,
        )
        partage.refresh_from_db()
        self.assertEqual(partage.role, RolePanier.LECTEUR)
        self.assertEqual(PartagePanier.objects.count(), 1)

    def test_formulaire_exclut_owner_inactif_et_deja_partage(self):
        inactif = _compte("inactif", actif=False)
        PartagePanier.objects.create(
            panier=self.panier,
            role=RolePanier.LECTEUR,
            compte=self.autre,
        )
        reponse = self.client.get(self.url_partages)
        self.assertEqual(reponse.status_code, 200)
        choix = reponse.context["form"].fields["destinataire"].choices

        valeurs = set()

        def _collecter(elements):
            for valeur, libelle in elements:
                if isinstance(libelle, (list, tuple)):
                    _collecter(libelle)
                elif valeur:
                    valeurs.add(valeur)

        _collecter(choix)
        self.assertNotIn(f"compte:{self.agent.pk}", valeurs)
        self.assertNotIn(f"compte:{inactif.pk}", valeurs)
        self.assertNotIn(f"compte:{self.autre.pk}", valeurs)
        self.assertIn(f"site:{self.site_fourmies.pk}", valeurs)


class RequetesPartagesTest(BasePartagesTest):
    def test_index_des_paniers_partages_garde_un_nombre_de_requetes_constant(self):
        PartagePanier.objects.create(
            panier=self.panier,
            role=RolePanier.LECTEUR,
            compte=self.autre,
        )
        client = _client_pour(self.autre)
        with CaptureQueriesContext(connection) as premieres:
            reponse = client.get(reverse("paniers:index"))
        self.assertEqual(reponse.status_code, 200)
        for index in range(12):
            panier = Panier.objects.create(
                proprietaire=self.agent,
                nom=f"Panier partagé {index}",
            )
            PartagePanier.objects.create(
                panier=panier,
                role=RolePanier.LECTEUR,
                compte=self.autre,
            )
        with CaptureQueriesContext(connection) as secondes:
            reponse = client.get(reverse("paniers:index"))
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(len(secondes), len(premieres))
        self.assertLessEqual(len(premieres), 7)
        self.assertLessEqual(len(secondes), 7)

    def test_detail_et_partages_gardent_un_nombre_de_requetes_constant(self):
        PartagePanier.objects.create(
            panier=self.panier,
            role=RolePanier.LECTEUR,
            compte=self.autre,
        )
        client = _client_pour(self.autre)
        url_detail = reverse("paniers:detail", args=[self.panier.pk])
        with CaptureQueriesContext(connection) as premieres_detail:
            reponse = client.get(url_detail)
        self.assertEqual(reponse.status_code, 200)
        for index in range(12):
            groupe = Group.objects.create(name=f"Groupe {index}")
            PartagePanier.objects.create(
                panier=self.panier,
                role=RolePanier.LECTEUR,
                groupe=groupe,
            )
        with CaptureQueriesContext(connection) as secondes_detail:
            reponse = client.get(url_detail)
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(len(secondes_detail), len(premieres_detail))
        self.assertLessEqual(len(premieres_detail), 7)
        self.assertLessEqual(len(secondes_detail), 7)

        client_owner = _client_pour(self.agent)
        url_partages = reverse("paniers:partages", args=[self.panier.pk])
        with CaptureQueriesContext(connection) as premieres_partages:
            reponse = client_owner.get(url_partages)
        self.assertEqual(reponse.status_code, 200)
        for index in range(12):
            compte = _compte(f"destinataire-{index}")
            PartagePanier.objects.create(
                panier=self.panier,
                role=RolePanier.LECTEUR,
                compte=compte,
            )
        with CaptureQueriesContext(connection) as secondes_partages:
            reponse = client_owner.get(url_partages)
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(len(secondes_partages), len(premieres_partages))
        self.assertLessEqual(len(premieres_partages), 13)
        self.assertLessEqual(len(secondes_partages), 13)

