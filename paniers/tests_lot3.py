"""Tests du lot 3 : scan, pointage, inventaire, sélection et déplacement."""
from django.core.exceptions import ValidationError
from django.db import connection
from django.test import Client, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from acces.utilitaires_tests import donner_acces
from accounts.models import Compte
from catalogue.models import Exemplaire, Notice, Site
from paniers.models import LigneExemplaire, Panier, RolePanier
from paniers.services import (
    ajouter_par_scan,
    deplacer_lignes,
    depointer_ligne,
    lignes_panier,
    paniers_contenant_exemplaire,
    pointer_ligne,
    pointer_lignes,
    pointer_non_pointes,
    pointer_par_scan,
    reinitialiser_pointages,
    retirer_lignes,
    vider_panier,
)

ACCES_PANIERS = ("paniers_consultation",)
ACCES_COMPLET = ("paniers_consultation", "catalogue_exemplaires", "catalogue_notices")


def _compte(username="agent", *, acces=ACCES_PANIERS, superuser=False, site=None):
    if superuser:
        compte = Compte.objects.create_superuser(
            username=username, password="Secret123!"
        )
    else:
        compte = Compte.objects.create_user(
            username=username, password="Secret123!"
        )
    compte.force_password_change = False
    compte.site = site
    compte.save()
    if acces and not superuser:
        donner_acces(compte, *acces)
    return compte


def _client_pour(compte):
    client = Client()
    client.force_login(compte)
    return client


class BaseLot3Test(TestCase):
    def setUp(self):
        self.site = Site.objects.create(legacy_idlocation=1, libelle="Anor")
        self.notice = Notice.objects.create(
            legacy_notice_id=1, titre="Le roman secret"
        )
        self.exemplaire = Exemplaire.objects.create(
            legacy_expl_id=1,
            code_barres="000001",
            notice=self.notice,
            cote="ROM-A",
            site=self.site,
        )
        self.agent = _compte("agent", acces=ACCES_COMPLET, site=self.site)
        self.autre = _compte("autre", acces=ACCES_COMPLET, site=self.site)
        self.client = _client_pour(self.agent)
        self.panier = Panier.objects.create(
            proprietaire=self.agent, nom="Inventaire jeunesse"
        )
        self.dest_autre = _compte("destinataire", acces=ACCES_COMPLET)

    def _ligne(self, exemplaire=None, panier=None, ajoute_par=None):
        return LigneExemplaire.objects.create(
            panier=panier or self.panier,
            exemplaire=exemplaire or self.exemplaire,
            ajoute_par=ajoute_par or self.agent,
        )

    def _exemplaires(self, nombre, *, debut=2, prefixe="000", panier=None):
        lignes = []
        for index in range(debut, debut + nombre):
            exemplaire = Exemplaire.objects.create(
                legacy_expl_id=1000 + index,
                code_barres=f"{prefixe}{index:03d}",
                notice=self.notice,
                cote=f"COTE-{index:03d}",
                site=self.site,
            )
            lignes.append(
                self._ligne(exemplaire=exemplaire, panier=panier)
            )
        return lignes

    def _partager(self, panier, role, compte=None, groupe=None):
        from paniers.services import ajouter_partage

        return ajouter_partage(panier, role, compte=compte, groupe=groupe)


class ServicesInventaireTest(BaseLot3Test):
    def test_pointer_et_depointer_une_ligne_sont_idempotents(self):
        ligne = self._ligne()
        self.assertTrue(pointer_ligne(ligne, self.agent))
        ligne.refresh_from_db()
        self.assertTrue(ligne.pointe)
        self.assertEqual(ligne.pointe_par, self.agent)
        self.assertIsNotNone(ligne.pointe_le)
        premier_pointe_le = ligne.pointe_le

        self.assertFalse(pointer_ligne(ligne, self.autre))
        ligne.refresh_from_db()
        self.assertEqual(ligne.pointe_par, self.agent)
        self.assertEqual(ligne.pointe_le, premier_pointe_le)

        self.assertTrue(depointer_ligne(ligne))
        ligne.refresh_from_db()
        self.assertFalse(ligne.pointe)
        self.assertIsNone(ligne.pointe_par)
        self.assertIsNone(ligne.pointe_le)
        self.assertFalse(depointer_ligne(ligne))

    def test_pointer_lignes_non_pointes_et_reinitialiser(self):
        lignes = self._exemplaires(4)
        ids = [ligne.pk for ligne in lignes]
        self.assertEqual(pointer_lignes(self.panier, ids[:2], self.agent), 2)
        self.assertEqual(
            set(
                LigneExemplaire.objects.filter(
                    panier=self.panier, pointe=True
                ).values_list("pk", flat=True)
            ),
            set(ids[:2]),
        )
        self.assertEqual(pointer_non_pointes(self.panier, self.agent), 2)
        self.assertEqual(
            LigneExemplaire.objects.filter(
                panier=self.panier, pointe=True
            ).count(),
            4,
        )
        self.assertEqual(reinitialiser_pointages(self.panier), 4)
        self.assertEqual(
            LigneExemplaire.objects.filter(
                panier=self.panier, pointe=True
            ).count(),
            0,
        )
        self.assertEqual(reinitialiser_pointages(self.panier), 0)

    def test_retirer_lignes_et_vider_panier(self):
        lignes = self._exemplaires(3)
        ids = [ligne.pk for ligne in lignes]
        self.assertEqual(retirer_lignes(self.panier, ids[:1]), 1)
        self.assertEqual(
            LigneExemplaire.objects.filter(panier=self.panier).count(), 2
        )
        self.assertEqual(vider_panier(self.panier), 2)
        self.assertEqual(
            LigneExemplaire.objects.filter(panier=self.panier).count(), 0
        )
        self.assertTrue(Panier.objects.filter(pk=self.panier.pk).exists())

    def test_filtres_recherche_et_etat_des_lignes(self):
        self.exemplaire.cote = "JEUNESSE-01"
        self.exemplaire.save(update_fields=["cote"])
        ligne_a = self._ligne()
        autre_notice = Notice.objects.create(
            legacy_notice_id=2, titre="Histoire ancienne"
        )
        exemplaire_b = Exemplaire.objects.create(
            legacy_expl_id=2,
            code_barres="000777",
            notice=autre_notice,
            cote="HIST-01",
            site=self.site,
        )
        ligne_b = self._ligne(exemplaire=exemplaire_b)
        pointer_ligne(ligne_a, self.agent)

        self.assertEqual(
            list(lignes_panier(self.panier, recherche="777").values_list("pk", flat=True)),
            [ligne_b.pk],
        )
        self.assertEqual(
            list(lignes_panier(self.panier, recherche="JEUNESSE").values_list("pk", flat=True)),
            [ligne_a.pk],
        )
        self.assertEqual(
            list(lignes_panier(self.panier, recherche="Histoire").values_list("pk", flat=True)),
            [ligne_b.pk],
        )
        self.assertEqual(
            list(lignes_panier(self.panier, etat="pointes").values_list("pk", flat=True)),
            [ligne_a.pk],
        )
        self.assertEqual(
            list(lignes_panier(self.panier, etat="non_pointes").values_list("pk", flat=True)),
            [ligne_b.pk],
        )
        self.assertEqual(
            lignes_panier(self.panier, etat="tous").count(), 2
        )

    def test_scan_pointer_100_exemplaires_75_pointes_25_restants(self):
        # L'exemplaire de base 000001 + 99 autres = 100 exemplaires attendus.
        self._exemplaires(99, debut=2)
        self._ligne()
        codes = ["000001"] + [f"000{index:03d}" for index in range(2, 101)]
        self.assertEqual(len(codes), 100)
        self.assertEqual(
            LigneExemplaire.objects.filter(panier=self.panier).count(), 100
        )
        for code in codes[:75]:
            statut, ligne = pointer_par_scan(self.panier, code, self.agent)
            self.assertEqual(statut, "pointe", code)
            self.assertIsNotNone(ligne)
        self.assertEqual(
            LigneExemplaire.objects.filter(
                panier=self.panier, pointe=True
            ).count(),
            75,
        )
        self.assertEqual(
            LigneExemplaire.objects.filter(
                panier=self.panier, pointe=False
            ).count(),
            25,
        )
        statut, _ = pointer_par_scan(self.panier, codes[0], self.agent)
        self.assertEqual(statut, "deja_pointe")
        for code in ("000001", "1", "", "INCONNU"):
            statut, _ = pointer_par_scan(self.panier, code, self.agent)
            self.assertIn(statut, ("deja_pointe", "introuvable"))
        self.assertEqual(
            LigneExemplaire.objects.filter(
                panier=self.panier, pointe=True
            ).count(),
            75,
        )
        # Sans zéro initial, aucun rapprochement.
        self.assertEqual(
            pointer_par_scan(self.panier, "2", self.agent)[0], "introuvable"
        )

    def test_scan_ambigu_et_ajout_par_scan(self):
        # Un code inconnu n'ajoute rien.
        self.assertEqual(
            ajouter_par_scan(self.panier, "INCONNU", self.agent)[0],
            "introuvable",
        )
        self.assertEqual(
            LigneExemplaire.objects.filter(panier=self.panier).count(), 0
        )

        statut, ligne = ajouter_par_scan(self.panier, "000001", self.agent)
        self.assertEqual(statut, "ajoute")
        self.assertFalse(ligne.pointe)
        self.assertEqual(
            ajouter_par_scan(self.panier, "000001", self.agent)[0],
            "deja_present",
        )
        self.assertEqual(
            LigneExemplaire.objects.filter(panier=self.panier).count(), 1
        )
        self.assertEqual(
            pointer_par_scan(self.panier, "000001", self.agent)[0], "pointe"
        )
        self.assertEqual(
            pointer_par_scan(self.panier, "000001", self.agent)[0],
            "deja_pointe",
        )

    def test_deplacer_lignes_conserve_le_pointage_et_signale_les_conflits(self):
        destination = Panier.objects.create(
            proprietaire=self.agent, nom="Destination"
        )
        lignes = self._exemplaires(3)
        self._ligne(exemplaire=lignes[2].exemplaire, panier=destination)
        pointer_ligne(lignes[0], self.agent)
        ids = [ligne.pk for ligne in lignes]
        deplaces, conflits = deplacer_lignes(
            self.panier, destination, ids
        )
        self.assertEqual((deplaces, conflits), (2, 1))
        self.assertFalse(
            LigneExemplaire.objects.filter(pk__in=[ids[0], ids[1]], panier=self.panier).exists()
        )
        self.assertTrue(
            LigneExemplaire.objects.filter(pk=ids[0], panier=destination, pointe=True).exists()
        )
        self.assertTrue(
            LigneExemplaire.objects.filter(pk=ids[2], panier=self.panier).exists()
        )
        self.assertEqual(
            LigneExemplaire.objects.filter(panier=destination).count(), 3
        )
        with self.assertRaises(ValidationError):
            deplacer_lignes(self.panier, self.panier, [ids[2]])
        panier_notices = Panier(
            proprietaire=self.agent, nom="Incompatible", type="notices"
        )
        with self.assertRaises(ValidationError):
            deplacer_lignes(self.panier, panier_notices, [ids[2]])

    def test_paniers_contenant_exemplaire_respecte_le_role(self):
        self._ligne()
        contributeur = _compte("contributeur")
        lecteur = _compte("lecteur")
        panier_lecteur = Panier.objects.create(
            proprietaire=self.autre, nom="Lecture seule"
        )
        self._ligne(panier=panier_lecteur)
        self._partager(self.panier, RolePanier.CONTRIBUTEUR, compte=contributeur)
        self._partager(panier_lecteur, RolePanier.LECTEUR, compte=contributeur)
        self._partager(panier_lecteur, RolePanier.LECTEUR, compte=lecteur)
        self.assertEqual(
            list(
                paniers_contenant_exemplaire(
                    contributeur, self.exemplaire
                ).values_list("pk", flat=True)
            ),
            [self.panier.pk],
        )
        self.assertFalse(
            paniers_contenant_exemplaire(
                lecteur, self.exemplaire
            ).exists()
        )
        self.assertEqual(
            set(
                paniers_contenant_exemplaire(
                    self.agent, self.exemplaire
                ).values_list("pk", flat=True)
            ),
            {self.panier.pk},
        )


class VuesInventaireTest(BaseLot3Test):
    def _detail_url(self, panier=None):
        return reverse("paniers:detail", args=[(panier or self.panier).pk])

    def _next_detail(self):
        return self._detail_url()

    def test_detail_affiche_scan_et_actions_selon_role(self):
        self._ligne()
        reponse = self.client.get(self._detail_url())
        self.assertEqual(reponse.status_code, 200)
        for attendu in (
            "Inventaire et scan",
            f'action="{reverse("paniers:pointer_scan", args=[self.panier.pk])}"',
            f'action="{reverse("paniers:ajouter_scan", args=[self.panier.pk])}"',
            'for="id_pointer_code_barres"',
            'for="id_ajouter_code_barres"',
            "Pointer par scan",
            "Ajouter par scan",
            'autocomplete="off"',
            "<caption",
            'scope="col"',
            'form="selection-form"',
            "Mémoriser la sélection",
            "Pointer tous les non-pointés",
            "Réinitialiser les pointages",
            "Vider le panier",
        ):
            with self.subTest(attendu=attendu):
                self.assertContains(reponse, attendu)
        self.assertNotContains(reponse, "autofocus")

        focus = self.client.get(self._detail_url(), {"scan": "1"})
        self.assertContains(focus, "autofocus")

        lecteur = _compte("lecteur")
        self._partager(self.panier, RolePanier.LECTEUR, compte=lecteur)
        reponse_lecteur = _client_pour(lecteur).get(self._detail_url())
        self.assertEqual(reponse_lecteur.status_code, 200)
        self.assertNotContains(reponse_lecteur, "Inventaire et scan")
        self.assertNotContains(
            reponse_lecteur,
            reverse("paniers:pointer_scan", args=[self.panier.pk]),
        )
        self.assertNotContains(reponse_lecteur, "form=\"selection-form\"")

    def test_scan_pointer_et_ajouter_distincts_en_vue(self):
        url_pointer = reverse("paniers:pointer_scan", args=[self.panier.pk])
        url_ajouter = reverse("paniers:ajouter_scan", args=[self.panier.pk])

        # Pointer n'ajoute pas un exemplaire absent du panier.
        self.assertEqual(
            self.client.post(url_pointer, {"code_barres": "000001"}).status_code,
            302,
        )
        self.assertEqual(
            LigneExemplaire.objects.filter(panier=self.panier).count(), 0
        )

        reponse = self.client.post(
            url_ajouter, {"code_barres": "000001"}, follow=True
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "ajouté au panier")
        ligne = LigneExemplaire.objects.get(panier=self.panier)
        self.assertFalse(ligne.pointe)

        reponse = self.client.post(
            url_pointer, {"code_barres": "000001"}, follow=True
        )
        self.assertContains(reponse, "pointé")
        ligne.refresh_from_db()
        self.assertTrue(ligne.pointe)
        self.assertEqual(ligne.pointe_par, self.agent)

        reponse = self.client.post(
            url_pointer, {"code_barres": "000001"}, follow=True
        )
        self.assertContains(reponse, "déjà pointé")
        reponse = self.client.post(
            url_pointer, {"code_barres": "999999"}, follow=True
        )
        self.assertContains(reponse, "Aucun exemplaire du panier")
        self.assertEqual(
            LigneExemplaire.objects.filter(panier=self.panier).count(), 1
        )

    def test_scan_code_vide_role_insuffisant_et_csrf(self):
        url_pointer = reverse("paniers:pointer_scan", args=[self.panier.pk])
        url_ajouter = reverse("paniers:ajouter_scan", args=[self.panier.pk])
        reponse = self.client.post(url_pointer, {"code_barres": "   "}, follow=True)
        self.assertContains(reponse, "Saisissez un code-barres")

        lecteur = _compte("lecteur")
        self._partager(self.panier, RolePanier.LECTEUR, compte=lecteur)
        client = _client_pour(lecteur)
        self.assertEqual(
            client.post(url_pointer, {"code_barres": "000001"}).status_code, 403
        )
        self.assertEqual(
            client.post(url_ajouter, {"code_barres": "000001"}).status_code, 403
        )
        temoin = _compte("temoin")
        self.assertEqual(
            _client_pour(temoin)
            .post(url_pointer, {"code_barres": "000001"})
            .status_code,
            404,
        )

        csrf = Client(enforce_csrf_checks=True)
        csrf.force_login(self.agent)
        self.assertEqual(
            csrf.post(url_pointer, {"code_barres": "000001"}).status_code, 403
        )
        self.assertEqual(csrf.get(url_pointer).status_code, 405)

    def test_pointer_depointer_une_ligne_et_pointer_non_pointes(self):
        lignes = self._exemplaires(3, debut=2)
        self._ligne()
        url_pointer = reverse("paniers:pointer_lignes", args=[self.panier.pk])
        url_depointer = reverse(
            "paniers:depointer_lignes", args=[self.panier.pk]
        )
        ligne = lignes[0]
        reponse = self.client.post(
            url_pointer,
            {"ligne_id": ligne.pk, "next": self._detail_url()},
        )
        self.assertRedirects(reponse, self._detail_url())
        ligne.refresh_from_db()
        self.assertTrue(ligne.pointe)
        self.assertEqual(ligne.pointe_par, self.agent)

        reponse = self.client.post(
            url_depointer, {"ligne_id": ligne.pk}
        )
        self.assertRedirects(reponse, self._detail_url())
        ligne.refresh_from_db()
        self.assertFalse(ligne.pointe)

        reponse = self.client.post(
            reverse("paniers:pointer_non_pointes", args=[self.panier.pk]),
            {"next": self._detail_url()},
        )
        self.assertRedirects(reponse, self._detail_url())
        self.assertEqual(
            LigneExemplaire.objects.filter(
                panier=self.panier, pointe=True
            ).count(),
            4,
        )

        contributeur = _compte("contributeur")
        self._partager(
            self.panier, RolePanier.CONTRIBUTEUR, compte=contributeur
        )
        client_contributeur = _client_pour(contributeur)
        ligne_supplementaire = self._exemplaires(1, debut=10)[0]
        reponse = client_contributeur.post(
            url_pointer, {"ligne_id": ligne_supplementaire.pk}
        )
        self.assertEqual(reponse.status_code, 302)
        ligne_supplementaire.refresh_from_db()
        self.assertTrue(ligne_supplementaire.pointe)
        lecteur = _compte("lecteur")
        self._partager(self.panier, RolePanier.LECTEUR, compte=lecteur)
        self.assertEqual(
            _client_pour(lecteur)
            .post(url_pointer, {"ligne_id": lignes[1].pk})
            .status_code,
            403,
        )

    def test_reinitialiser_et_vider_reserves_au_gestionnaire(self):
        lignes = self._exemplaires(2)
        pointer_ligne(lignes[0], self.agent)
        gestionnaire = _compte("gestionnaire")
        self._partager(
            self.panier, RolePanier.GESTIONNAIRE, compte=gestionnaire
        )
        client_gestionnaire = _client_pour(gestionnaire)
        url_reset = reverse(
            "paniers:reinitialiser_pointages", args=[self.panier.pk]
        )
        url_vider = reverse("paniers:vider", args=[self.panier.pk])

        reponse = client_gestionnaire.post(url_reset)
        self.assertRedirects(reponse, self._detail_url())
        self.assertEqual(
            LigneExemplaire.objects.filter(
                panier=self.panier, pointe=True
            ).count(),
            0,
        )
        self.assertEqual(
            LigneExemplaire.objects.filter(panier=self.panier).count(), 2
        )

        contributeur = _compte("contributeur")
        self._partager(
            self.panier, RolePanier.CONTRIBUTEUR, compte=contributeur
        )
        client_contributeur = _client_pour(contributeur)
        self.assertEqual(
            client_contributeur.post(url_reset).status_code, 403
        )
        self.assertEqual(
            client_contributeur.post(url_vider).status_code, 403
        )

        reponse = client_gestionnaire.post(url_vider)
        self.assertRedirects(reponse, self._detail_url())
        self.assertEqual(
            LigneExemplaire.objects.filter(panier=self.panier).count(), 0
        )
        self.assertTrue(Panier.objects.filter(pk=self.panier.pk).exists())
        self.assertEqual(client_gestionnaire.get(url_vider).status_code, 405)

    def test_selection_multi_pages_et_actions(self):
        self._exemplaires(25, debut=2)
        self._ligne()
        # 26 lignes : page 1 = 20 lignes, page 2 = 6.
        url_detail = self._detail_url()
        reponse = self.client.get(url_detail)
        self.assertEqual(reponse.status_code, 200)
        page_1 = list(reponse.context["page"].object_list)
        page_1_ids = [ligne.pk for ligne in page_1]
        self.assertEqual(len(page_1), 20)

        url_selection = reverse(
            "paniers:selection_enregistrer", args=[self.panier.pk]
        )
        url_effacer = reverse(
            "paniers:selection_effacer", args=[self.panier.pk]
        )
        reponse = self.client.post(
            url_selection,
            {
                "page_ids": ",".join(str(i) for i in page_1_ids),
                "lignes": [str(page_1_ids[0]), str(page_1_ids[1])],
                "next": url_detail,
            },
        )
        self.assertRedirects(reponse, url_detail)
        self.assertEqual(
            self.client.session.get(f"panier_selection_{self.panier.pk}"),
            sorted([page_1[0].pk, page_1[1].pk]),
        )

        page_2 = self.client.get(url_detail, {"page": 2})
        self.assertEqual(len(page_2.context["page"].object_list), 6)
        ids_page_2 = [ligne.pk for ligne in page_2.context["page"].object_list]
        reponse = self.client.post(
            url_selection,
            {
                "page_ids": ",".join(str(i) for i in ids_page_2),
                "lignes": [str(ids_page_2[0])],
                "next": f"{url_detail}?page=2",
            },
        )
        self.assertRedirects(reponse, f"{url_detail}?page=2")
        selection = self.client.session.get(
            f"panier_selection_{self.panier.pk}"
        )
        self.assertEqual(
            set(selection),
            {page_1[0].pk, page_1[1].pk, ids_page_2[0]},
        )

        # Mémoriser la page 2 ne retire pas les lignes de la page 1.
        page_1_encore = self.client.get(url_detail)
        self.assertContains(page_1_encore, f'value="{page_1[0].pk}"')
        self.assertContains(page_1_encore, "3 ligne(s) sélectionnée(s)")

        url_pointer = reverse("paniers:pointer_lignes", args=[self.panier.pk])
        reponse = self.client.post(url_pointer, {"next": url_detail})
        self.assertRedirects(reponse, url_detail)
        self.assertEqual(
            LigneExemplaire.objects.filter(
                panier=self.panier, pointe=True
            ).count(),
            3,
        )

        reponse = self.client.post(url_effacer, {"next": url_detail})
        self.assertRedirects(reponse, url_detail)
        self.assertIsNone(
            self.client.session.get(f"panier_selection_{self.panier.pk}")
        )

        # Retirer une sélection multi-pages ne touche que les lignes choisies.
        self.client.post(
            url_selection,
            {
                "page_ids": ",".join(str(i) for i in page_1_ids),
                "lignes": [str(page_1[0].pk)],
                "next": url_detail,
            },
        )
        self.client.post(
            url_selection,
            {
                "page_ids": ",".join(str(i) for i in ids_page_2),
                "lignes": [str(ids_page_2[0])],
                "next": url_detail,
            },
        )
        url_retirer = reverse(
            "paniers:retirer_lignes", args=[self.panier.pk]
        )
        reponse = self.client.post(url_retirer, {"next": url_detail})
        self.assertRedirects(reponse, url_detail)
        self.assertEqual(
            LigneExemplaire.objects.filter(panier=self.panier).count(), 24
        )
        self.assertFalse(
            LigneExemplaire.objects.filter(
                pk__in=[page_1[0].pk, ids_page_2[0]]
            ).exists()
        )

    def test_selection_vide_et_droits(self):
        self._ligne()
        url_selection = reverse(
            "paniers:selection_enregistrer", args=[self.panier.pk]
        )
        lecteur = _compte("lecteur")
        self._partager(self.panier, RolePanier.LECTEUR, compte=lecteur)
        self.assertEqual(
            _client_pour(lecteur)
            .post(url_selection, {"lignes": []})
            .status_code,
            403,
        )
        url_pointer = reverse("paniers:pointer_lignes", args=[self.panier.pk])
        reponse = self.client.post(url_pointer, follow=True)
        self.assertContains(reponse, "Aucune ligne sélectionnée")
        self.assertEqual(
            LigneExemplaire.objects.filter(
                panier=self.panier, pointe=True
            ).count(),
            0,
        )

    def test_deplacer_selection_et_controle_des_deux_paniers(self):
        destination = Panier.objects.create(
            proprietaire=self.agent, nom="Destination"
        )
        lignes = self._exemplaires(2)
        self.client.post(
            reverse("paniers:selection_enregistrer", args=[self.panier.pk]),
            {
                "page_ids": ",".join(str(ligne.pk) for ligne in lignes),
                "lignes": [str(ligne.pk) for ligne in lignes],
                "next": self._detail_url(),
            },
        )
        url_deplacer = reverse(
            "paniers:deplacer_lignes", args=[self.panier.pk]
        )
        reponse = self.client.post(
            url_deplacer,
            {"destination": destination.pk, "next": self._detail_url()},
        )
        self.assertRedirects(reponse, self._detail_url())
        self.assertEqual(
            LigneExemplaire.objects.filter(panier=destination).count(), 2
        )
        self.assertEqual(
            LigneExemplaire.objects.filter(panier=self.panier).count(), 0
        )

        # Un Gestionnaire du panier source ne peut déplacer que vers un panier
        # où il a au moins le rôle Contributeur.
        source = Panier.objects.create(
            proprietaire=self.autre, nom="Source partagée"
        )
        lignes_source = self._exemplaires(2, panier=source, debut=10)
        dest_lecteur = Panier.objects.create(
            proprietaire=self.autre, nom="Destinataire lecture"
        )
        dest_contributeur = Panier.objects.create(
            proprietaire=self.autre, nom="Destinataire contribution"
        )
        self._partager(
            source, RolePanier.GESTIONNAIRE, compte=self.agent
        )
        self._partager(
            dest_lecteur, RolePanier.LECTEUR, compte=self.agent
        )
        self._partager(
            dest_contributeur, RolePanier.CONTRIBUTEUR, compte=self.agent
        )
        self.client.post(
            reverse("paniers:selection_enregistrer", args=[source.pk]),
            {
                "page_ids": ",".join(str(ligne.pk) for ligne in lignes_source),
                "lignes": [str(ligne.pk) for ligne in lignes_source],
                "next": reverse("paniers:detail", args=[source.pk]),
            },
        )
        url_deplacer_source = reverse(
            "paniers:deplacer_lignes", args=[source.pk]
        )
        self.assertEqual(
            self.client.post(
                url_deplacer_source,
                {
                    "destination": dest_lecteur.pk,
                    "next": reverse("paniers:detail", args=[source.pk]),
                },
            ).status_code,
            302,
        )
        self.assertEqual(
            LigneExemplaire.objects.filter(panier=source).count(), 2
        )
        reponse = self.client.post(
            url_deplacer_source,
            {
                "destination": dest_contributeur.pk,
                "next": reverse("paniers:detail", args=[source.pk]),
            },
        )
        self.assertRedirects(
            reponse, reverse("paniers:detail", args=[source.pk])
        )
        self.assertEqual(
            LigneExemplaire.objects.filter(panier=dest_contributeur).count(), 2
        )

        # Un Contributeur du panier source ne peut pas déplacer.
        source2 = Panier.objects.create(
            proprietaire=self.autre, nom="Source contribution"
        )
        self._exemplaires(1, panier=source2, debut=20)
        self._partager(
            source2, RolePanier.CONTRIBUTEUR, compte=self.agent
        )
        self.assertEqual(
            self.client.post(
                reverse("paniers:deplacer_lignes", args=[source2.pk]),
                {
                    "destination": destination.pk,
                    "next": reverse("paniers:detail", args=[source2.pk]),
                },
            ).status_code,
            403,
        )

    def test_recherche_filtres_et_pagination_du_detail(self):
        self._ligne()
        autre_notice = Notice.objects.create(
            legacy_notice_id=2, titre="Autre ouvrage"
        )
        exemplaire = Exemplaire.objects.create(
            legacy_expl_id=100,
            code_barres="000888",
            notice=autre_notice,
            cote="HIST-02",
            site=self.site,
        )
        ligne = self._ligne(exemplaire=exemplaire)
        pointer_ligne(ligne, self.agent)

        reponse = self.client.get(
            self._detail_url(),
            {"q": "888", "etat": "pointes"},
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(
            [ligne.pk for ligne in reponse.context["page"].object_list],
            [ligne.pk],
        )
        self.assertEqual(reponse.context["nb_lignes"], 2)
        self.assertEqual(reponse.context["nb_pointes"], 1)
        self.assertEqual(reponse.context["nb_non_pointes"], 1)
        self.assertContains(reponse, 'value="888"')

        vide = self.client.get(
            self._detail_url(), {"q": "introuvable"}
        )
        self.assertEqual(
            len(vide.context["page"].object_list), 0
        )
        self.assertContains(vide, "Aucun exemplaire ne correspond à ces critères")
        self.assertNotContains(vide, "Ce panier est vide")

    def test_lien_pointer_et_ecran_pointer_depuis_le_catalogue(self):
        self._ligne()
        catalogue = self.client.get(reverse("catalogue:exemplaires"))
        self.assertContains(catalogue, "Ajouter au panier")
        self.assertContains(catalogue, "Pointer au panier")
        self.assertContains(
            catalogue,
            f'{reverse("paniers:pointer_exemplaire")}?exemplaire={self.exemplaire.pk}',
        )
        fiche = self.client.get(
            reverse("catalogue:notice_detail", args=[self.notice.legacy_notice_id])
        )
        self.assertContains(fiche, "Pointer au panier")

        sans_panier = _compte("sans-panier", acces=("catalogue_exemplaires",))
        reponse = _client_pour(sans_panier).get(reverse("catalogue:exemplaires"))
        self.assertNotContains(reponse, "Pointer au panier")

        url = reverse("paniers:pointer_exemplaire")
        page = self.client.get(url, {"exemplaire": self.exemplaire.pk})
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, self.panier.nom)
        self.assertContains(page, "Pointer au panier")

        panier_lecture = Panier.objects.create(
            proprietaire=self.autre, nom="Panier lecture"
        )
        self._ligne(panier=panier_lecture)
        self._partager(
            panier_lecture, RolePanier.LECTEUR, compte=self.agent
        )
        page = self.client.get(url, {"exemplaire": self.exemplaire.pk})
        self.assertNotContains(page, "Panier lecture")

        reponse = self.client.post(
            url,
            {"exemplaire": self.exemplaire.pk, "panier": self.panier.pk},
            follow=True,
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "pointé")
        ligne = LigneExemplaire.objects.get(
            panier=self.panier, exemplaire=self.exemplaire
        )
        self.assertTrue(ligne.pointe)
        self.assertEqual(
            LigneExemplaire.objects.filter(
                panier=self.panier, exemplaire=self.exemplaire
            ).count(),
            1,
        )

    def test_pointer_exemplaire_sans_panier_et_identifiant_invalide(self):
        url = reverse("paniers:pointer_exemplaire")
        page = self.client.get(url, {"exemplaire": self.exemplaire.pk})
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "Aucun panier")
        for valeur in ("abc", "0", "-1", "999999"):
            self.assertEqual(
                self.client.get(url, {"exemplaire": valeur}).status_code, 404
            )

    def test_actions_post_uniquement_et_csrf(self):
        lignes = self._exemplaires(2)
        urls_post = (
            reverse("paniers:pointer_scan", args=[self.panier.pk]),
            reverse("paniers:ajouter_scan", args=[self.panier.pk]),
            reverse("paniers:pointer_lignes", args=[self.panier.pk]),
            reverse("paniers:depointer_lignes", args=[self.panier.pk]),
            reverse("paniers:retirer_lignes", args=[self.panier.pk]),
            reverse("paniers:deplacer_lignes", args=[self.panier.pk]),
            reverse("paniers:pointer_non_pointes", args=[self.panier.pk]),
            reverse("paniers:selection_enregistrer", args=[self.panier.pk]),
            reverse("paniers:selection_effacer", args=[self.panier.pk]),
            reverse("paniers:reinitialiser_pointages", args=[self.panier.pk]),
            reverse("paniers:vider", args=[self.panier.pk]),
        )
        for url in urls_post:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 405)

        csrf = Client(enforce_csrf_checks=True)
        csrf.force_login(self.agent)
        charge = {
            "code_barres": "000001",
            "ligne_id": lignes[0].pk,
            "page_ids": str(lignes[0].pk),
            "lignes": [str(lignes[0].pk)],
            "destination": self.panier.pk,
        }
        for url in urls_post:
            with self.subTest(csrf=url):
                self.assertEqual(csrf.post(url, charge).status_code, 403)
        self.assertEqual(
            csrf.post(
                reverse("paniers:pointer_exemplaire"),
                {"exemplaire": self.exemplaire.pk, "panier": self.panier.pk},
            ).status_code,
            403,
        )
        self.assertEqual(
            LigneExemplaire.objects.filter(panier=self.panier).count(), 2
        )
        self.assertEqual(
            LigneExemplaire.objects.filter(
                panier=self.panier, pointe=True
            ).count(),
            0,
        )

    def test_budget_requetes_detail_inchange_sans_selection(self):
        self._ligne()
        with CaptureQueriesContext(connection) as premieres:
            reponse = self.client.get(self._detail_url())
        self.assertEqual(reponse.status_code, 200)
        lignes = self._exemplaires(20, debut=2)
        with CaptureQueriesContext(connection) as secondes:
            reponse = self.client.get(self._detail_url())
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(len(premieres), len(secondes))
        self.assertLessEqual(len(premieres), 8)
        self.assertEqual(
            LigneExemplaire.objects.filter(panier=self.panier).count(), 21
        )
        self.assertTrue(lignes)
