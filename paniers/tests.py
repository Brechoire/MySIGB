"""Tests des paniers privés d'exemplaires (modèles, vues, droits, SQL)."""
import re
from datetime import timedelta
from html import unescape
from urllib.parse import parse_qs, urlparse

from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.test import Client, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from acces.utilitaires_tests import donner_acces
from accounts.models import Compte
from catalogue.models import (
    Bulletin,
    Exemplaire,
    Notice,
    Section,
    Site,
    StatutExemplaire,
    TypeDocument,
)
from paniers.models import LigneExemplaire, Panier, TypePanier
from paniers.services import ajouter_exemplaire, paniers_prives

ACCES_PANIERS = ("paniers_consultation",)
ACCES_COMPLET = (
    "paniers_consultation",
    "catalogue_notices",
    "catalogue_exemplaires",
)


def _compte(username="agent", acces=(), superuser=False):
    if superuser:
        compte = Compte.objects.create_superuser(
            username=username, password="Secret123!"
        )
    else:
        compte = Compte.objects.create_user(
            username=username, password="Secret123!"
        )
    compte.force_password_change = False
    compte.save()
    if acces and not superuser:
        donner_acces(compte, *acces)
    return compte


def _client_pour(compte):
    client = Client()
    client.force_login(compte)
    return client


class BasePaniersTest(TestCase):
    def setUp(self):
        self.site = Site.objects.create(legacy_idlocation=1, libelle="Anor")
        self.section = Section.objects.create(
            legacy_idsection=1, libelle="Adulte"
        )
        self.type_document = TypeDocument.objects.create(
            legacy_idtyp_doc=1, libelle="Livre"
        )
        self.statut = StatutExemplaire.objects.create(
            legacy_idstatut=1, libelle="Empruntable"
        )
        self.notice = Notice.objects.create(
            legacy_notice_id=101, titre="Le roman secret"
        )
        self.notice_periodique = Notice.objects.create(
            legacy_notice_id=102, titre="Revue de test"
        )
        self.bulletin = Bulletin.objects.create(
            legacy_bulletin_id=201,
            notice=self.notice_periodique,
            titre="Revue de test",
            numero="12",
        )
        self.exemplaire = Exemplaire.objects.create(
            legacy_expl_id=1001,
            code_barres="001234",
            notice=self.notice,
            cote="ROM-A",
            site=self.site,
            section=self.section,
            statut=self.statut,
            type_document=self.type_document,
        )
        self.exemplaire_bulletin = Exemplaire.objects.create(
            legacy_expl_id=1002,
            code_barres="001235",
            bulletin=self.bulletin,
            cote="PER-B",
            site=self.site,
        )
        self.exemplaire_sans_notice = Exemplaire.objects.create(
            legacy_expl_id=1003,
            code_barres="001236",
            cote="DIVERS-C",
            site=self.site,
        )
        self.agent = _compte("agent", ACCES_COMPLET)
        self.autre = _compte("autre", ACCES_COMPLET)
        self.root = _compte("root", superuser=True)
        self.client_agent = _client_pour(self.agent)
        self.client_autre = _client_pour(self.autre)
        self.client_root = _client_pour(self.root)
        self.panier = Panier.objects.create(
            proprietaire=self.agent,
            nom="Inventaire jeunesse",
            commentaire="À vérifier samedi.",
        )
        self.panier_autre = Panier.objects.create(
            proprietaire=self.autre,
            nom="Panier confidentiel autre agent",
        )

    def _ajouter(self, panier=None, exemplaire=None, agent=None):
        return ajouter_exemplaire(
            panier or self.panier,
            exemplaire or self.exemplaire,
            agent or self.agent,
        )


class ModelesPaniersTest(BasePaniersTest):
    def test_type_par_defaut_et_choices_livres(self):
        self.assertEqual(self.panier.type, TypePanier.EXEMPLAIRES)
        self.assertEqual(
            [valeur for valeur, _libelle in TypePanier.choices],
            ["exemplaires"],
        )
        self.assertIsNotNone(self.panier.cree_le)
        self.assertIsNotNone(self.panier.modifie_le)

    def test_type_de_panier_limite_en_base(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Panier.objects.create(
                proprietaire=self.agent,
                type="notices",
                nom="Type non livré",
            )

    def test_ligne_refusee_si_le_type_du_panier_est_incompatible(self):
        panier_incompatible = Panier(
            pk=self.panier.pk,
            proprietaire=self.agent,
            type="notices",
            nom="Panier de notices",
        )
        with self.assertRaises(ValidationError):
            LigneExemplaire.objects.create(
                panier=panier_incompatible,
                exemplaire=self.exemplaire,
            )
        with self.assertRaises(ValidationError):
            ajouter_exemplaire(
                panier_incompatible, self.exemplaire, self.agent
            )
        self.assertEqual(LigneExemplaire.objects.count(), 0)

    def test_unicite_du_couple_panier_exemplaire(self):
        self._ajouter()
        with self.assertRaises(IntegrityError), transaction.atomic():
            LigneExemplaire.objects.create(
                panier=self.panier,
                exemplaire=self.exemplaire,
            )

    def test_ajout_idempotent_conserve_la_ligne_et_son_pointage(self):
        ligne, creee = self._ajouter()
        self.assertTrue(creee)
        self.assertFalse(ligne.pointe)
        self.assertIsNone(ligne.pointe_par)
        self.assertIsNone(ligne.pointe_le)
        self.assertEqual(ligne.ajoute_par, self.agent)
        self.assertIsNotNone(ligne.ajoute_le)

        ligne.pointe = True
        ligne.pointe_par = self.agent
        ligne.pointe_le = timezone.now()
        ligne.save()
        ancien_ajoute_le = ligne.ajoute_le
        ancien_modifie = self.panier.modifie_le

        autre_ligne, creee_encore = self._ajouter(agent=self.autre)
        self.assertFalse(creee_encore)
        self.assertEqual(autre_ligne.pk, ligne.pk)
        autre_ligne.refresh_from_db()
        self.assertTrue(autre_ligne.pointe)
        self.assertEqual(autre_ligne.pointe_par, self.agent)
        self.assertIsNotNone(autre_ligne.pointe_le)
        self.assertEqual(autre_ligne.ajoute_par, self.agent)
        self.assertEqual(autre_ligne.ajoute_le, ancien_ajoute_le)
        self.panier.refresh_from_db()
        self.assertEqual(self.panier.modifie_le, ancien_modifie)
        self.assertEqual(LigneExemplaire.objects.count(), 1)

    def test_supprimer_le_panier_conserve_la_fiche_exemplaire(self):
        self._ajouter()
        nb_exemplaires = Exemplaire.objects.count()
        self.panier.delete()
        self.assertFalse(Panier.objects.filter(pk=self.panier.pk).exists())
        self.assertEqual(LigneExemplaire.objects.count(), 0)
        self.assertEqual(Exemplaire.objects.count(), nb_exemplaires)
        self.exemplaire.refresh_from_db()
        self.assertEqual(self.exemplaire.code_barres, "001234")
        self.assertEqual(self.exemplaire.cote, "ROM-A")

    def test_supprimer_l_exemplaire_supprime_sa_ligne(self):
        self._ajouter()
        self.exemplaire.delete()
        self.assertEqual(LigneExemplaire.objects.count(), 0)
        self.assertTrue(Panier.objects.filter(pk=self.panier.pk).exists())

    def test_supprimer_le_compte_agent_conserve_la_ligne(self):
        contributeur = _compte("contributeur", ACCES_PANIERS)
        self._ajouter(agent=contributeur)
        contributeur.delete()
        ligne = LigneExemplaire.objects.get()
        self.assertIsNone(ligne.ajoute_par)
        self.assertTrue(Panier.objects.filter(pk=self.panier.pk).exists())


class AccesPaniersTest(BasePaniersTest):
    def test_anonyme_redirige_vers_la_connexion(self):
        urls = (
            reverse("paniers:index"),
            reverse("paniers:creer"),
            reverse("paniers:detail", args=[self.panier.pk]),
            reverse("paniers:modifier", args=[self.panier.pk]),
            reverse("paniers:supprimer", args=[self.panier.pk]),
            reverse("paniers:ajouter_exemplaire")
            + f"?exemplaire={self.exemplaire.pk}",
        )
        for url in urls:
            with self.subTest(url=url):
                reponse = Client().get(url)
                self.assertEqual(reponse.status_code, 302)
                self.assertIn("/comptes/connexion/", reponse["Location"])

    def test_sans_permission_toutes_les_vues_sont_refusees(self):
        sans_droit = _compte("sans-droit")
        client = _client_pour(sans_droit)
        urls = (
            ("get", reverse("paniers:index")),
            ("get", reverse("paniers:creer")),
            ("get", reverse("paniers:detail", args=[self.panier.pk])),
            ("get", reverse("paniers:modifier", args=[self.panier.pk])),
            ("get", reverse("paniers:supprimer", args=[self.panier.pk])),
            (
                "get",
                reverse("paniers:ajouter_exemplaire")
                + f"?exemplaire={self.exemplaire.pk}",
            ),
        )
        for methode, url in urls:
            with self.subTest(methode=methode, url=url):
                self.assertEqual(getattr(client, methode)(url).status_code, 403)
        self.assertEqual(
            client.post(reverse("paniers:creer"), {"nom": "Interdit"}).status_code,
            403,
        )
        self.assertEqual(
            client.post(
                reverse("paniers:ajouter_exemplaire"),
                {"exemplaire": self.exemplaire.pk, "panier": self.panier.pk},
            ).status_code,
            403,
        )
        self.assertEqual(Panier.objects.filter(nom="Interdit").count(), 0)

    def test_liste_et_compteurs_limites_aux_paniers_du_compte(self):
        for index in range(3):
            exemplaire = Exemplaire.objects.create(
                legacy_expl_id=1500 + index,
                code_barres=f"0015{index:02d}",
                notice=self.notice,
            )
            LigneExemplaire.objects.create(
                panier=self.panier_autre,
                exemplaire=exemplaire,
            )
        self._ajouter()
        reponse = self.client_agent.get(reverse("paniers:index"))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Inventaire jeunesse")
        self.assertNotContains(reponse, "Panier confidentiel autre agent")
        paniers = list(reponse.context["page"].object_list)
        self.assertEqual([panier.pk for panier in paniers], [self.panier.pk])
        self.assertEqual(paniers[0].nb_lignes, 1)
        self.assertEqual(paniers[0].nb_pointes, 0)

        reponse_autre = self.client_autre.get(reverse("paniers:index"))
        self.assertNotContains(reponse_autre, "Inventaire jeunesse")
        self.assertContains(reponse_autre, "Panier confidentiel autre agent")

    def test_un_autre_agent_ne_peut_pas_ouvrir_modifier_supprimer_le_panier(self):
        self._ajouter()
        urls = (
            reverse("paniers:detail", args=[self.panier.pk]),
            reverse("paniers:modifier", args=[self.panier.pk]),
            reverse("paniers:supprimer", args=[self.panier.pk]),
        )
        for client in (self.client_autre, self.client_root):
            for url in urls:
                with self.subTest(client=client, url=url):
                    reponse = client.get(url)
                    self.assertEqual(reponse.status_code, 404)
                    self.assertNotContains(
                        reponse,
                        "Inventaire jeunesse",
                        status_code=404,
                    )
        self.assertEqual(
            self.client_autre.post(
                reverse("paniers:modifier", args=[self.panier.pk]),
                {"nom": "Détourné", "commentaire": ""},
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client_autre.post(
                reverse("paniers:supprimer", args=[self.panier.pk])
            ).status_code,
            404,
        )
        self.panier.refresh_from_db()
        self.assertEqual(self.panier.nom, "Inventaire jeunesse")
        self.assertEqual(self.panier.lignes_exemplaires.count(), 1)

    def test_ajout_dans_le_panier_d_un_autre_refuse_sans_fuite(self):
        autre_panier = Panier.objects.create(
            proprietaire=self.autre,
            nom="Cible secrète",
        )
        reponse = self.client_agent.post(
            reverse("paniers:ajouter_exemplaire"),
            {"exemplaire": self.exemplaire.pk, "panier": autre_panier.pk},
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertNotContains(reponse, "Cible secrète")
        self.assertEqual(autre_panier.lignes_exemplaires.count(), 0)
        self.assertEqual(self.panier.lignes_exemplaires.count(), 0)
        self.assertContains(reponse, "Choisissez un panier de destination.")

    def test_csrf_obligatoire_pour_les_ecritures(self):
        self._ajouter()
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.agent)
        self.assertEqual(
            client.post(
                reverse("paniers:creer"), {"nom": "Sans jeton"}
            ).status_code,
            403,
        )
        self.assertEqual(
            client.post(
                reverse("paniers:ajouter_exemplaire"),
                {"exemplaire": self.exemplaire.pk, "panier": self.panier.pk},
            ).status_code,
            403,
        )
        self.assertEqual(
            client.post(
                reverse("paniers:supprimer", args=[self.panier.pk])
            ).status_code,
            403,
        )
        self.assertEqual(Panier.objects.filter(nom="Sans jeton").count(), 0)
        self.assertTrue(Panier.objects.filter(pk=self.panier.pk).exists())


class VuesPaniersTest(BasePaniersTest):
    def test_creation_force_proprietaire_et_type(self):
        reponse = self.client_agent.post(
            reverse("paniers:creer"),
            {
                "nom": "Liste de désherbage",
                "commentaire": "Romans à examiner.",
                "proprietaire": self.autre.pk,
                "type": "notices",
            },
        )
        panier = Panier.objects.get(nom="Liste de désherbage")
        self.assertRedirects(reponse, reverse("paniers:detail", args=[panier.pk]))
        self.assertEqual(panier.proprietaire, self.agent)
        self.assertEqual(panier.type, TypePanier.EXEMPLAIRES)
        self.assertEqual(panier.commentaire, "Romans à examiner.")
        self.assertFalse(Panier.objects.filter(proprietaire=self.autre, nom="Liste de désherbage").exists())

    def test_creation_nom_vide_refusee(self):
        nb_avant = Panier.objects.count()
        reponse = self.client_agent.post(
            reverse("paniers:creer"),
            {"nom": "   ", "commentaire": "Sans nom"},
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, 'role="alert"')
        self.assertContains(reponse, "Ce champ est obligatoire")
        self.assertEqual(Panier.objects.count(), nb_avant)

    def test_creation_redirige_vers_next_local_et_ignore_next_externe(self):
        reponse = self.client_agent.post(
            reverse("paniers:creer"),
            {
                "nom": "Retour catalogue",
                "commentaire": "",
                "next": "/catalogue/exemplaires/?q=001234",
            },
        )
        self.assertRedirects(
            reponse, "/catalogue/exemplaires/?q=001234", fetch_redirect_response=False
        )

        reponse = self.client_agent.post(
            reverse("paniers:creer"),
            {
                "nom": "Retour sûr",
                "commentaire": "",
                "next": "https://exemple.invalid/piege",
            },
        )
        panier = Panier.objects.get(nom="Retour sûr")
        self.assertRedirects(
            reponse, reverse("paniers:detail", args=[panier.pk])
        )

    def test_modification_du_nom_et_du_commentaire(self):
        url = reverse("paniers:modifier", args=[self.panier.pk])
        reponse = self.client_agent.get(url)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Inventaire jeunesse")
        self.assertContains(reponse, "À vérifier samedi.")

        reponse = self.client_agent.post(
            url,
            {
                "nom": "Inventaire adulte",
                "commentaire": "Nouveau commentaire.",
                "proprietaire": self.autre.pk,
                "type": "notices",
            },
            follow=True,
        )
        self.assertRedirects(
            reponse, reverse("paniers:detail", args=[self.panier.pk])
        )
        self.assertContains(reponse, "Le panier a été mis à jour.")
        self.panier.refresh_from_db()
        self.assertEqual(self.panier.nom, "Inventaire adulte")
        self.assertEqual(self.panier.commentaire, "Nouveau commentaire.")
        self.assertEqual(self.panier.proprietaire, self.agent)
        self.assertEqual(self.panier.type, TypePanier.EXEMPLAIRES)

    def test_modification_sans_changement_message_information(self):
        url = reverse("paniers:modifier", args=[self.panier.pk])
        reponse = self.client_agent.post(
            url,
            {"nom": self.panier.nom, "commentaire": self.panier.commentaire},
            follow=True,
        )
        self.assertContains(reponse, "Aucune modification à enregistrer.")

    def test_suppression_get_confirmation_puis_post(self):
        self._ajouter()
        url = reverse("paniers:supprimer", args=[self.panier.pk])
        reponse = self.client_agent.get(url)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Inventaire jeunesse")
        self.assertContains(reponse, "sa ligne d'exemplaire")
        self.assertTrue(Panier.objects.filter(pk=self.panier.pk).exists())

        reponse = self.client_agent.post(url, follow=True)
        self.assertRedirects(reponse, reverse("paniers:index"))
        self.assertContains(reponse, "Les fiches des exemplaires sont conservées.")
        self.assertFalse(Panier.objects.filter(pk=self.panier.pk).exists())
        self.assertEqual(LigneExemplaire.objects.count(), 0)
        self.assertTrue(Exemplaire.objects.filter(pk=self.exemplaire.pk).exists())

    def test_ajout_et_doublon_depuis_la_page_d_ajout(self):
        url = reverse("paniers:ajouter_exemplaire")
        reponse = self.client_agent.get(
            url,
            {
                "exemplaire": self.exemplaire.pk,
                "next": "/catalogue/exemplaires/?q=001234",
            },
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "001234")
        self.assertContains(reponse, "Le roman secret")
        self.assertContains(reponse, "Inventaire jeunesse")
        self.assertContains(reponse, 'role="alert"', count=0)

        reponse = self.client_agent.post(
            url,
            {
                "exemplaire": self.exemplaire.pk,
                "panier": self.panier.pk,
                "next": "/catalogue/exemplaires/?q=001234",
            },
            follow=True,
        )
        self.assertRedirects(
            reponse, reverse("paniers:detail", args=[self.panier.pk])
        )
        self.assertContains(reponse, "Exemplaire ajouté au panier « Inventaire jeunesse ».")
        ligne = LigneExemplaire.objects.get(panier=self.panier)
        self.assertEqual(ligne.exemplaire, self.exemplaire)
        self.assertEqual(ligne.ajoute_par, self.agent)
        self.assertContains(reponse, "001234")
        self.assertContains(reponse, "ROM-A")
        self.assertContains(reponse, "Le roman secret")
        self.assertContains(
            reponse,
            f'href="{reverse("catalogue:notice_detail", args=[self.notice.legacy_notice_id])}#exemplaires"',
        )
        self.panier.refresh_from_db()
        self.assertIsNotNone(self.panier.modifie_le)

        reponse = self.client_agent.post(
            url,
            {
                "exemplaire": self.exemplaire.pk,
                "panier": self.panier.pk,
            },
            follow=True,
        )
        self.assertRedirects(
            reponse, reverse("paniers:detail", args=[self.panier.pk])
        )
        self.assertContains(
            reponse,
            "Cet exemplaire est déjà présent dans le panier « Inventaire jeunesse ».",
        )
        self.assertEqual(LigneExemplaire.objects.count(), 1)

    def test_ajout_panier_vide_propose_la_creation_puis_revient(self):
        self.panier.delete()
        url = reverse("paniers:ajouter_exemplaire")
        reponse = self.client_agent.get(
            url, {"exemplaire": self.exemplaire.pk}
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Aucun panier disponible")
        self.assertContains(reponse, reverse("paniers:creer"))

        reponse = self.client_agent.post(
            reverse("paniers:creer"),
            {
                "nom": "Premier panier",
                "commentaire": "",
                "next": f"{url}?exemplaire={self.exemplaire.pk}",
            },
        )
        self.assertRedirects(
            reponse,
            f"{url}?exemplaire={self.exemplaire.pk}",
            fetch_redirect_response=False,
        )
        panier = Panier.objects.get(nom="Premier panier")
        reponse = self.client_agent.get(
            url, {"exemplaire": self.exemplaire.pk}
        )
        self.assertContains(reponse, "Premier panier")

        reponse = self.client_agent.post(
            url, {"exemplaire": self.exemplaire.pk, "panier": panier.pk}
        )
        self.assertRedirects(
            reponse, reverse("paniers:detail", args=[panier.pk])
        )

    def test_ajout_sans_selection_ou_sans_panier_refuse(self):
        url = reverse("paniers:ajouter_exemplaire")
        reponse = self.client_agent.post(
            url, {"exemplaire": self.exemplaire.pk}
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, 'role="alert"')
        self.assertEqual(LigneExemplaire.objects.count(), 0)

        self.panier.delete()
        reponse = self.client_agent.post(
            url, {"exemplaire": self.exemplaire.pk, "panier": 999999}
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Aucun panier disponible")
        self.assertEqual(LigneExemplaire.objects.count(), 0)

    def test_ajout_exemplaire_inexistant_ou_identifiant_invalide_404(self):
        url = reverse("paniers:ajouter_exemplaire")
        for valeur in ("abc", "", "0", "-1", "999999"):
            with self.subTest(valeur=valeur):
                reponse = self.client_agent.get(url, {"exemplaire": valeur})
                self.assertEqual(reponse.status_code, 404)
        self.assertEqual(
            self.client_agent.post(
                url, {"exemplaire": "abc", "panier": self.panier.pk}
            ).status_code,
            404,
        )
        self.assertEqual(LigneExemplaire.objects.count(), 0)

    def test_ajout_ignore_next_externe_et_protege_le_lien_retour(self):
        url = reverse("paniers:ajouter_exemplaire")
        reponse = self.client_agent.get(
            url,
            {
                "exemplaire": self.exemplaire.pk,
                "next": "https://exemple.invalid/piege",
            },
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertNotContains(reponse, "exemple.invalid")
        self.assertContains(reponse, 'href="/paniers/"')

    def test_lien_fiche_notice_du_bulletin_et_exemplaire_sans_notice(self):
        self._ajouter(exemplaire=self.exemplaire_bulletin)
        self._ajouter(exemplaire=self.exemplaire_sans_notice)
        reponse = self.client_agent.get(
            reverse("paniers:detail", args=[self.panier.pk])
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(
            reponse,
            f'href="{reverse("catalogue:notice_detail", args=[self.notice_periodique.legacy_notice_id])}#exemplaires"',
        )
        self.assertContains(reponse, "Revue de test")
        self.assertContains(reponse, "DIVERS-C")

    def test_lien_fiche_masque_sans_droit_notices_et_paginations(self):
        for index in range(25):
            exemplaire = Exemplaire.objects.create(
                legacy_expl_id=2000 + index,
                code_barres=f"002{index:03d}",
                notice=self.notice,
                cote=f"COTE-{index:02d}",
            )
            self._ajouter(exemplaire=exemplaire)
        reponse = self.client_agent.get(
            reverse("paniers:detail", args=[self.panier.pk])
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.context["nb_lignes"], 25)
        self.assertEqual(len(reponse.context["page"].object_list), 20)
        self.assertContains(reponse, "Page 1 sur 2")
        self.assertContains(reponse, "?page=2")
        self.assertContains(reponse, "002024")
        self.assertNotContains(reponse, "002000")

        reponse_page_2 = self.client_agent.get(
            reverse("paniers:detail", args=[self.panier.pk]), {"page": 2}
        )
        self.assertEqual(len(reponse_page_2.context["page"].object_list), 5)
        self.assertContains(reponse_page_2, "002000")

        autre = _compte("agent-paniers-seuls", ACCES_PANIERS)
        panier_seul = Panier.objects.create(
            proprietaire=autre, nom="Panier sans droit notices"
        )
        ajouter_exemplaire(panier_seul, self.exemplaire, autre)
        client_sans_notices = _client_pour(autre)
        reponse = client_sans_notices.get(
            reverse("paniers:detail", args=[panier_seul.pk])
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Le roman secret")
        self.assertNotContains(
            reponse,
            f'href="{reverse("catalogue:notice_detail", args=[self.notice.legacy_notice_id])}#exemplaires"',
        )

    def test_etat_vide_des_paniers(self):
        self.panier.delete()
        reponse = self.client_agent.get(reverse("paniers:index"))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Aucun panier pour le moment")
        self.assertContains(reponse, reverse("paniers:creer"))

    def test_structure_accessibles_des_pages(self):
        self._ajouter()
        reponse = self.client_agent.get(
            reverse("paniers:detail", args=[self.panier.pk])
        )
        self.assertContains(reponse, "<caption")
        self.assertContains(reponse, 'scope="col"')
        self.assertContains(reponse, 'role="region"')
        self.assertContains(reponse, 'tabindex="0"')
        self.assertContains(reponse, 'aria-label="Exemplaires du panier"')

        reponse = self.client_agent.get(reverse("paniers:modifier", args=[self.panier.pk]))
        self.assertContains(reponse, 'for="id_nom"')
        self.assertContains(reponse, 'for="id_commentaire"')

        reponse = self.client_agent.post(
            reverse("paniers:creer"), {"nom": ""}
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, 'role="alert"')
        self.assertContains(reponse, 'href="#id_nom"')


class CataloguePaniersTest(BasePaniersTest):
    def test_liens_ajout_visibles_uniquement_avec_la_permission_paniers(self):
        client = _client_pour(
            _compte(
                "catalogue-paniers",
                ("catalogue_exemplaires", "catalogue_notices", "paniers_consultation"),
            )
        )
        reponse = client.get(reverse("catalogue:exemplaires"))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Ajouter au panier")
        self.assertContains(reponse, "<th scope=\"col\">Panier</th>")
        self.assertContains(
            reponse,
            f'href="{reverse("paniers:ajouter_exemplaire")}?exemplaire={self.exemplaire.pk}&amp;next=',
        )

        reponse = client.get(
            reverse("catalogue:notice_detail", args=[self.notice.legacy_notice_id])
        )
        self.assertContains(reponse, "Ajouter au panier")
        self.assertContains(
            reponse,
            f'exemplaire={self.exemplaire.pk}',
        )

        client_sans_paniers = _client_pour(
            _compte(
                "catalogue-seul",
                ("catalogue_exemplaires", "catalogue_notices"),
            )
        )
        reponse = client_sans_paniers.get(reverse("catalogue:exemplaires"))
        self.assertNotContains(reponse, "Ajouter au panier")
        self.assertNotContains(reponse, "<th scope=\"col\">Panier</th>")
        self.assertNotContains(reponse, reverse("paniers:ajouter_exemplaire"))

        reponse = client_sans_paniers.get(
            reverse("catalogue:notice_detail", args=[self.notice.legacy_notice_id])
        )
        self.assertNotContains(reponse, "Ajouter au panier")
        self.assertNotContains(reponse, reverse("paniers:ajouter_exemplaire"))

    def test_parcours_catalogue_ajout_panier_fiche_notice(self):
        url_liste = reverse("catalogue:exemplaires")
        reponse = self.client_agent.get(url_liste)
        contenu = unescape(reponse.content.decode())
        motif = (
            rf'href="({re.escape(reverse("paniers:ajouter_exemplaire"))}'
            rf'\?exemplaire={self.exemplaire.pk}&next=[^"]+)"'
        )
        correspondance = re.search(motif, contenu)
        self.assertIsNotNone(correspondance)
        lien_ajout = correspondance.group(1)
        parametres = parse_qs(urlparse(lien_ajout).query)
        self.assertEqual(parametres["exemplaire"], [str(self.exemplaire.pk)])
        self.assertEqual(parametres["next"], [url_liste])

        reponse = self.client_agent.get(lien_ajout)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, self.exemplaire.code_barres)
        self.assertContains(reponse, self.panier.nom)
        self.assertContains(reponse, f'href="{url_liste}"')

        reponse = self.client_agent.post(
            reverse("paniers:ajouter_exemplaire"),
            {
                "exemplaire": self.exemplaire.pk,
                "panier": self.panier.pk,
                "next": url_liste,
            },
            follow=True,
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(
            reponse,
            f'href="{reverse("catalogue:notice_detail", args=[self.notice.legacy_notice_id])}#exemplaires"',
        )
        url_fiche = reverse(
            "catalogue:notice_detail", args=[self.notice.legacy_notice_id]
        )
        reponse_fiche = self.client_agent.get(url_fiche)
        self.assertEqual(reponse_fiche.status_code, 200)
        self.assertContains(reponse_fiche, self.exemplaire.code_barres)
        self.assertContains(reponse_fiche, 'id="exemplaires"')


class RequetesPaniersTest(BasePaniersTest):
    def test_liste_des_paniers_garde_un_nombre_de_requetes_constant(self):
        self._ajouter()
        with CaptureQueriesContext(connection) as premieres:
            reponse = self.client_agent.get(reverse("paniers:index"))
        self.assertEqual(reponse.status_code, 200)
        for index in range(12):
            panier = Panier.objects.create(
                proprietaire=self.agent, nom=f"Panier {index}"
            )
            LigneExemplaire.objects.create(
                panier=panier, exemplaire=self.exemplaire
            )
        with CaptureQueriesContext(connection) as secondes:
            reponse = self.client_agent.get(reverse("paniers:index"))
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(len(secondes), len(premieres))
        self.assertLessEqual(len(premieres), 7)
        self.assertLessEqual(len(secondes), 7)

    def test_detail_garde_un_nombre_de_requetes_constant(self):
        self._ajouter()
        url = reverse("paniers:detail", args=[self.panier.pk])
        with CaptureQueriesContext(connection) as premieres:
            reponse = self.client_agent.get(url)
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.context["nb_lignes"], 1)

        maintenant = timezone.now()
        lignes = []
        for index in range(60):
            exemplaire = Exemplaire.objects.create(
                legacy_expl_id=3000 + index,
                code_barres=f"003{index:03d}",
                notice=self.notice,
                cote=f"COTE-{index:02d}",
                site=self.site,
                section=self.section,
                statut=self.statut,
                type_document=self.type_document,
            )
            lignes.append(
                LigneExemplaire(
                    panier=self.panier,
                    exemplaire=exemplaire,
                    ajoute_par=self.agent,
                    ajoute_le=maintenant - timedelta(seconds=index),
                )
            )
        # auto_now_add ignore la valeur fournie : les lignes sont insérées
        # puis datées explicitement pour tester une page pleine et plusieurs
        # pages avec un ordre déterministe.
        LigneExemplaire.objects.bulk_create(lignes)
        LigneExemplaire.objects.filter(panier=self.panier).exclude(
            exemplaire=self.exemplaire
        ).update(ajoute_le=maintenant)
        with CaptureQueriesContext(connection) as secondes:
            reponse = self.client_agent.get(url)
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.context["nb_lignes"], 61)
        self.assertEqual(len(reponse.context["page"].object_list), 20)
        self.assertEqual(len(secondes), len(premieres))
        self.assertLessEqual(len(premieres), 8)
        self.assertLessEqual(len(secondes), 8)

        with CaptureQueriesContext(connection) as page_deux:
            reponse = self.client_agent.get(url, {"page": 2})
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(len(page_deux), len(premieres))
        self.assertLessEqual(len(page_deux), 8)

    def test_plan_sql_detail_utilise_l_index_de_parcours(self):
        self._ajouter()
        requete = (
            LigneExemplaire.objects.filter(panier=self.panier)
            .order_by("-ajoute_le", "-pk")
        )
        plan = str(requete.explain())
        self.assertIn("ligne_panier_ajout_idx", plan)

    def test_plan_sql_liste_utilise_l_index_proprietaire(self):
        self._ajouter()
        requete = paniers_prives(self.agent).order_by("-modifie_le", "-pk")
        plan = str(requete.explain())
        self.assertIn("panier_proprietaire_maj_idx", plan)
