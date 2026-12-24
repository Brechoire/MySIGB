"""Tests du lot 4 : reprise PMB, attente, attribution et provenance."""
import io
import json
import tempfile
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import Client, TestCase
from django.urls import reverse

from acces.utilitaires_tests import donner_acces
from accounts.models import Compte
from catalogue.models import Exemplaire, Notice
from paniers.import_pmb import (
    index_proprietaires,
    normaliser_nom,
    proposer_comptes_autorises,
    suggerer_proprietaire,
    texte_affichable,
    valider_attente_pmb,
)
from paniers.models import (
    MotifProprietairePMB,
    Panier,
    PanierPMBEnAttente,
    PartagePanier,
    ProvenancePanier,
    RolePanier,
    SourcePanierPMB,
)

DUMP = """-- Dump fictif paniers PMB
CREATE TABLE `caddie` (
  `idcaddie` int(8) unsigned NOT NULL AUTO_INCREMENT,
  `name` varchar(255) DEFAULT NULL,
  `type` varchar(20) NOT NULL DEFAULT 'NOTI',
  `comment` varchar(255) DEFAULT NULL,
  `autorisations` mediumtext DEFAULT NULL,
  `autorisations_all` int(1) NOT NULL DEFAULT 0,
  `creation_user_name` varchar(255) NOT NULL DEFAULT '',
  PRIMARY KEY (`idcaddie`)
) ENGINE=MyISAM;
INSERT INTO `caddie` VALUES
(101,'<font color="red">Inventaire A</font>','EXPL','Commentaire prive','1 2 7 12 99',0,'Agent Un'),
(102,'Panier inactif','EXPL','','2',0,'Agent Inactif'),
(103,'Panier incomplet','EXPL','','1',0,'Inconnu'),
(104,'Notice ignoree','NOTI','','1',0,'Agent Un'),
(105,'Bulletin ignore','BULL','','1',0,'Agent Un'),
(106,'Panier ambigu','EXPL','','7',0,'Jean Dupont'),
(107,'Panier vide','EXPL','','',0,''),
(108,'Panier partage','EXPL','','1 7',0,'Agent Deux');
CREATE TABLE `caddie_content` (
  `caddie_id` int(8) unsigned NOT NULL DEFAULT 0,
  `object_id` int(10) unsigned NOT NULL DEFAULT 0,
  `flag` varchar(10) DEFAULT NULL,
  PRIMARY KEY (`caddie_id`,`object_id`)
) ENGINE=MyISAM;
INSERT INTO `caddie_content` VALUES
(101,5001,'1'),
(101,5002,NULL),
(101,5003,'0'),
(102,5001,NULL),
(103,9999,NULL),
(104,7001,NULL),
(105,8001,NULL),
(106,5002,'0'),
(108,5003,'1');
"""


def _dump(contenu: str = DUMP) -> Path:
    dossier = Path(tempfile.mkdtemp())
    chemin = dossier / "paniers_fictifs.sql"
    chemin.write_text(contenu, encoding="utf-8")
    return chemin


def _compte(
    username,
    *,
    first_name="",
    last_name="",
    legacy_userid=None,
    actif=True,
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
    compte.first_name = first_name
    compte.last_name = last_name
    compte.legacy_userid = legacy_userid
    compte.is_active = actif
    compte.save()
    if acces and not superuser:
        donner_acces(compte, *acces)
    return compte


class BaseLot4Test(TestCase):
    def setUp(self):
        self.notice = Notice.objects.create(
            legacy_notice_id=1, titre="Notice de test"
        )
        for legacy in (5001, 5002, 5003):
            Exemplaire.objects.create(
                legacy_expl_id=legacy,
                code_barres=f"CB{legacy}",
                notice=self.notice,
            )
        self.agent1 = _compte(
            "agent1",
            first_name="Agent",
            last_name="Un",
            legacy_userid=1,
        )
        self.agent2 = _compte(
            "agent2",
            first_name="Agent",
            last_name="Deux",
            legacy_userid=2,
        )
        self.agent7 = _compte(
            "agent7",
            first_name="Agent",
            last_name="Sept",
            legacy_userid=7,
        )
        self.inactif = _compte(
            "inactif",
            first_name="Agent",
            last_name="Inactif",
            legacy_userid=12,
            actif=False,
        )
        self.jdupont1 = _compte(
            "jdupont1",
            first_name="Jean",
            last_name="Dupont",
            legacy_userid=20,
        )
        self.jdupont2 = _compte(
            "jdupont2",
            first_name="Jean",
            last_name="Dupont",
            legacy_userid=21,
        )
        self.root = _compte("root", superuser=True)

    def _commande(self, *options, dump=None):
        sortie = io.StringIO()
        call_command(
            "import_pmb_paniers",
            f"--source={dump or _dump()}",
            *options,
            stdout=sortie,
        )
        return sortie.getvalue()


class ReprisePMBCommandeTest(BaseLot4Test):
    def test_simulation_par_defaut_sans_ecriture_ni_donnee_personnelle(self):
        sortie = self._commande()
        self.assertEqual(PanierPMBEnAttente.objects.count(), 0)
        self.assertEqual(ProvenancePanier.objects.count(), 0)
        self.assertEqual(Panier.objects.count(), 0)
        for attendu in (
            "caddie: lus=8 EXPL=6 NOTI=1 BULL=1 autres=0 limite_ignores=0",
            "lignes EXPL: uniques=7 pointees=2 non_pointees=5 brutees=7 "
            "doublons=0 invalides=0 references_manquantes=1",
            "proprietaires: proposes=2 vides=1 ambigus=1 inactifs=1 "
            "introuvables=1 autorisations_proposees=7 "
            "autorisations_inconnues=1 autorisations_inactives=1",
            "paniers: a_creer=6 crees=0 mis_a_jour=0 en_attente=0 "
            "deja_importes=0 rejets=0 mode=dry-run : aucune ecriture",
        ):
            with self.subTest(attendu=attendu):
                self.assertIn(attendu, sortie)
        for interdit in ("Agent Un", "Agent Deux", "Jean Dupont", "Commentaire prive", "Inventaire A"):
            with self.subTest(interdit=interdit):
                self.assertNotIn(interdit, sortie)

    def test_apply_cree_les_attentes_expl_sans_les_autres_types(self):
        sortie = self._commande("--apply")
        self.assertIn("mode=apply", sortie)
        self.assertEqual(PanierPMBEnAttente.objects.count(), 6)
        self.assertEqual(ProvenancePanier.objects.count(), 0)
        self.assertEqual(Panier.objects.count(), 0)
        self.assertFalse(
            PanierPMBEnAttente.objects.filter(legacy_id__in=(104, 105)).exists()
        )

        attente = PanierPMBEnAttente.objects.get(legacy_id=101)
        self.assertEqual(attente.source, SourcePanierPMB.CADDIE)
        self.assertEqual(attente.type_pmb, "EXPL")
        self.assertEqual(attente.nom, "Inventaire A")
        self.assertEqual(attente.commentaire, "Commentaire prive")
        self.assertEqual(attente.nb_lignes, 3)
        self.assertEqual(attente.nb_pointes, 1)
        self.assertEqual(attente.nb_non_pointes, 2)
        self.assertTrue(attente.complet)
        self.assertEqual(attente.motif_proprietaire, MotifProprietairePMB.PROPOSE)
        self.assertEqual(attente.proprietaire_propose, self.agent1)
        self.assertEqual(
            attente.comptes_proposes,
            [self.agent2.pk, self.agent7.pk],
        )
        self.assertEqual(
            attente.lignes,
            [
                {"legacy_expl_id": 5001, "pointe": True},
                {"legacy_expl_id": 5002, "pointe": False},
                {"legacy_expl_id": 5003, "pointe": False},
            ],
        )

        inactif = PanierPMBEnAttente.objects.get(legacy_id=102)
        self.assertIsNone(inactif.proprietaire_propose)
        self.assertEqual(inactif.motif_proprietaire, MotifProprietairePMB.INACTIF)
        self.assertEqual(inactif.comptes_proposes, [self.agent2.pk])

        incomplet = PanierPMBEnAttente.objects.get(legacy_id=103)
        self.assertFalse(incomplet.complet)
        self.assertEqual(incomplet.references_manquantes, 1)
        self.assertEqual(
            incomplet.motif_proprietaire, MotifProprietairePMB.INTROUVABLE
        )
        self.assertEqual(incomplet.comptes_proposes, [self.agent1.pk])

        ambigu = PanierPMBEnAttente.objects.get(legacy_id=106)
        self.assertIsNone(ambigu.proprietaire_propose)
        self.assertEqual(ambigu.motif_proprietaire, MotifProprietairePMB.AMBIGU)
        self.assertEqual(ambigu.comptes_proposes, [self.agent7.pk])

        vide = PanierPMBEnAttente.objects.get(legacy_id=107)
        self.assertEqual(vide.motif_proprietaire, MotifProprietairePMB.VIDE)
        self.assertEqual(vide.nb_lignes, 0)
        self.assertTrue(vide.complet)

        partage = PanierPMBEnAttente.objects.get(legacy_id=108)
        self.assertEqual(partage.proprietaire_propose, self.agent2)
        self.assertEqual(
            partage.comptes_proposes,
            [self.agent1.pk, self.agent7.pk],
        )
        self.assertEqual(partage.nb_pointes, 1)

        sortie2 = self._commande("--apply")
        self.assertIn("mis_a_jour=6", sortie2)
        self.assertEqual(PanierPMBEnAttente.objects.count(), 6)

    def test_limite_et_journal_de_rejets_sans_valeur(self):
        sortie = self._commande("--apply", "--limite=2")
        self.assertIn("limite_ignores=4", sortie)
        self.assertEqual(
            list(
                PanierPMBEnAttente.objects.order_by("legacy_id").values_list(
                    "legacy_id", flat=True
                )
            ),
            [101, 102],
        )
        dump = _dump(
            "INSERT INTO `caddie` VALUES "
            "(9,'ValeurSecret','EXPL','CommentaireSecret','1',0,'AgentSecret');"
        )
        rejets = Path(tempfile.mkdtemp()) / "rejets.json"
        sortie = self._commande("--rejets", str(rejets), dump=dump)
        self.assertIn("rejets=1", sortie)
        self.assertNotIn("ValeurSecret", sortie)
        self.assertNotIn("CommentaireSecret", sortie)
        contenu = rejets.read_text(encoding="utf-8")
        self.assertNotIn("ValeurSecret", contenu)
        self.assertNotIn("CommentaireSecret", contenu)
        self.assertEqual(
            json.loads(contenu)[0]["motif"], "CREATE TABLE absent"
        )

    def test_validation_puis_reimport_protege_les_changements_locaux(self):
        self._commande("--apply")
        attente = PanierPMBEnAttente.objects.get(legacy_id=101)
        panier = valider_attente_pmb(
            attente,
            self.agent1,
            {self.agent2.pk: RolePanier.CONTRIBUTEUR.value},
        )
        self.assertFalse(
            PanierPMBEnAttente.objects.filter(pk=attente.pk).exists()
        )
        self.assertEqual(panier.proprietaire, self.agent1)
        self.assertEqual(panier.type, "exemplaires")
        self.assertEqual(panier.lignes_exemplaires.count(), 3)
        self.assertEqual(
            panier.lignes_exemplaires.filter(pointe=True).count(), 1
        )
        self.assertTrue(
            PartagePanier.objects.filter(
                panier=panier,
                compte=self.agent2,
                role=RolePanier.CONTRIBUTEUR,
            ).exists()
        )
        provenance = ProvenancePanier.objects.get(
            source=SourcePanierPMB.CADDIE, legacy_id=101
        )
        self.assertEqual(provenance.panier, panier)

        panier.nom = "Renomme localement"
        panier.save(update_fields=["nom"])
        ligne = panier.lignes_exemplaires.get(exemplaire__legacy_expl_id=5002)
        ligne.pointe = True
        ligne.pointe_par = self.agent1
        ligne.save()

        sortie = self._commande("--apply")
        self.assertIn("deja_importes=1", sortie)
        self.assertEqual(
            Panier.objects.filter(proprietaire=self.agent1).count(), 1
        )
        panier.refresh_from_db()
        self.assertEqual(panier.nom, "Renomme localement")
        self.assertTrue(
            panier.lignes_exemplaires.get(
                exemplaire__legacy_expl_id=5002
            ).pointe
        )
        self.assertEqual(PanierPMBEnAttente.objects.count(), 5)

        panier.delete()
        sortie = self._commande("--apply")
        self.assertIn("deja_importes=1", sortie)
        self.assertFalse(
            Panier.objects.filter(proprietaire=self.agent1).exists()
        )
        provenance.refresh_from_db()
        self.assertIsNone(provenance.panier)
        self.assertEqual(PanierPMBEnAttente.objects.count(), 5)

    def test_reprise_apres_reference_manquante_corrigee(self):
        self._commande("--apply")
        attente = PanierPMBEnAttente.objects.get(legacy_id=103)
        self.assertFalse(attente.complet)
        with self.assertRaises(ValidationError):
            valider_attente_pmb(attente, self.agent1, {})
        self.assertTrue(
            PanierPMBEnAttente.objects.filter(pk=attente.pk).exists()
        )
        self.assertEqual(ProvenancePanier.objects.count(), 0)

        Exemplaire.objects.create(
            legacy_expl_id=9999,
            code_barres="CB9999",
            notice=self.notice,
        )
        self._commande("--apply")
        attente.refresh_from_db()
        self.assertTrue(attente.complet)
        self.assertEqual(attente.references_manquantes, 0)
        panier = valider_attente_pmb(attente, self.agent1, {})
        self.assertEqual(panier.lignes_exemplaires.count(), 1)
        self.assertEqual(
            ProvenancePanier.objects.filter(legacy_id=103).count(), 1
        )


class ServicesLot4Test(BaseLot4Test):
    def test_normalisation_et_suggestions_de_proprietaire(self):
        self.assertEqual(normaliser_nom("  Réseau Médi@’pass  "), "reseau medi@'pass")
        self.assertEqual(texte_affichable("<b>A &amp; B</b>"), "A & B")
        index, par_id = index_proprietaires(
            Compte.objects.filter(is_superuser=False)
        )
        proprietaire, motif = suggerer_proprietaire("Agent Un", index, par_id)
        self.assertEqual(proprietaire, self.agent1)
        self.assertEqual(motif, MotifProprietairePMB.PROPOSE)
        self.assertEqual(
            suggerer_proprietaire("Agent Inactif", index, par_id),
            (None, MotifProprietairePMB.INACTIF),
        )
        self.assertEqual(
            suggerer_proprietaire("Jean Dupont", index, par_id),
            (None, MotifProprietairePMB.AMBIGU),
        )
        self.assertEqual(
            suggerer_proprietaire("", index, par_id),
            (None, MotifProprietairePMB.VIDE),
        )
        self.assertEqual(
            suggerer_proprietaire("Personne", index, par_id),
            (None, MotifProprietairePMB.INTROUVABLE),
        )

    def test_resolution_des_comptes_autorises(self):
        comptes_par_legacy = {
            compte.legacy_userid: compte
            for compte in Compte.objects.filter(is_superuser=False)
        }
        proposes, inconnus, inactifs = proposer_comptes_autorises(
            "1 2 12 99",
            comptes_par_legacy,
            exclure_id=self.agent1.pk,
        )
        self.assertEqual(proposes, [self.agent2.pk])
        self.assertEqual(inconnus, 1)
        self.assertEqual(inactifs, 1)

        proposes, _, _ = proposer_comptes_autorises(
            "",
            comptes_par_legacy,
            autorisations_all=True,
            tous_comptes_actifs=list(
                Compte.objects.filter(is_active=True, is_superuser=False)
            ),
        )
        self.assertIn(self.agent1.pk, proposes)
        self.assertNotIn(self.inactif.pk, proposes)

    def test_validation_refuse_incomplet_invalide_ou_deja_importe(self):
        self._commande("--apply")
        attente = PanierPMBEnAttente.objects.get(legacy_id=101)
        with self.assertRaises(ValidationError):
            valider_attente_pmb(attente, self.inactif, {})
        with self.assertRaises(ValidationError):
            valider_attente_pmb(attente, self.root, {})
        with self.assertRaises(ValidationError):
            valider_attente_pmb(
                attente,
                self.agent1,
                {self.agent2.pk: "role_invalide"},
            )
        self.assertEqual(Panier.objects.count(), 0)
        self.assertTrue(
            PanierPMBEnAttente.objects.filter(pk=attente.pk).exists()
        )

        ProvenancePanier.objects.create(
            source=SourcePanierPMB.CADDIE, legacy_id=101
        )
        with self.assertRaises(ValidationError):
            valider_attente_pmb(attente, self.agent1, {})
        self.assertEqual(Panier.objects.count(), 0)
        self.assertTrue(
            PanierPMBEnAttente.objects.filter(pk=attente.pk).exists()
        )

    def test_contraintes_et_suppression_de_la_provenance(self):
        PanierPMBEnAttente.objects.create(
            source=SourcePanierPMB.CADDIE,
            legacy_id=1,
            nom="Attente",
            nb_lignes=3,
            nb_pointes=1,
        )
        with self.assertRaises(IntegrityError), transaction.atomic():
            PanierPMBEnAttente.objects.create(
                source=SourcePanierPMB.CADDIE,
                legacy_id=1,
                nom="Doublon",
            )
        panier = Panier.objects.create(
            proprietaire=self.agent1, nom="Panier"
        )
        provenance = ProvenancePanier.objects.create(
            source=SourcePanierPMB.CADDIE,
            legacy_id=77,
            panier=panier,
        )
        with self.assertRaises(IntegrityError), transaction.atomic():
            ProvenancePanier.objects.create(
                source=SourcePanierPMB.CADDIE,
                legacy_id=77,
            )
        panier.delete()
        provenance.refresh_from_db()
        self.assertIsNone(provenance.panier)
        self.assertEqual(
            PanierPMBEnAttente.objects.get(legacy_id=1).nb_non_pointes, 2
        )


class AdministrationPaniersPMBTest(BaseLot4Test):
    def setUp(self):
        super().setUp()
        self._commande("--apply")
        self.client_root = Client()
        self.client_root.force_login(self.root)

    def _url_liste(self):
        return reverse("paniers_admin:en_attente")

    def _url_valider(self, attente):
        return reverse("paniers_admin:valider", args=[attente.pk])

    def test_acces_reserve_aux_superusers_actifs(self):
        url = self._url_liste()
        anonyme = Client().get(url)
        self.assertRedirects(
            anonyme,
            f"/comptes/connexion/?next={url}",
            fetch_redirect_response=False,
        )
        staff = _compte("staff", acces=("paniers_consultation",))
        staff.is_staff = True
        staff.save(update_fields=["is_staff"])
        client_staff = Client()
        client_staff.force_login(staff)
        self.assertEqual(client_staff.get(url).status_code, 403)
        self.assertEqual(
            client_staff.get(self._url_valider(PanierPMBEnAttente.objects.first())).status_code,
            403,
        )

    def test_liste_des_attentes_et_lien_depuis_administration(self):
        reponse = self.client_root.get(self._url_liste())
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Paniers PMB en attente")
        self.assertContains(reponse, "Inventaire A")
        self.assertContains(reponse, "Panier incomplet")
        self.assertContains(reponse, "Incomplet")
        self.assertContains(reponse, "Propriétaire proposé")
        self.assertContains(reponse, "Agent Un")
        self.assertContains(reponse, "Propriétaire à choisir")
        self.assertContains(
            reponse,
            reverse("paniers_admin:valider", args=[PanierPMBEnAttente.objects.get(legacy_id=101).pk]),
        )
        self.assertEqual(reponse.context["nb_attentes"], 6)
        accueil = self.client_root.get("/administration/")
        self.assertContains(accueil, "Paniers PMB en attente")
        self.assertContains(accueil, self._url_liste())
        navigation = reponse.context["navigation"]
        self.assertEqual(navigation["module_actif"], "administration")
        lien = next(
            lien
            for groupe in navigation["sidebar_groupes"]
            for lien in groupe["liens"]
            if lien["url"] == self._url_liste()
        )
        self.assertTrue(lien["actif"])

    def test_validation_corrige_proprietaire_et_partages(self):
        attente = PanierPMBEnAttente.objects.get(legacy_id=101)
        page = self.client_root.get(self._url_valider(attente))
        self.assertEqual(page.status_code, 200)
        self.assertEqual(page.context["form"].fields["proprietaire"].initial, self.agent1.pk)
        self.assertIn(f"role_{self.agent2.pk}", page.context["form"].fields)
        self.assertEqual(
            page.context["form"].fields[f"role_{self.agent2.pk}"].initial,
            RolePanier.CONTRIBUTEUR.value,
        )
        self.assertContains(page, f'name="role_{self.agent2.pk}"')

        reponse = self.client_root.post(
            self._url_valider(attente),
            {
                "proprietaire": self.agent2.pk,
                f"role_{self.agent2.pk}": RolePanier.LECTEUR.value,
                f"role_{self.agent7.pk}": RolePanier.GESTIONNAIRE.value,
            },
            follow=True,
        )
        self.assertRedirects(reponse, self._url_liste())
        self.assertContains(reponse, "a été validé")
        self.assertFalse(PanierPMBEnAttente.objects.filter(pk=attente.pk).exists())
        panier = Panier.objects.get(nom="Inventaire A")
        self.assertEqual(panier.proprietaire, self.agent2)
        self.assertEqual(panier.lignes_exemplaires.count(), 3)
        self.assertTrue(
            panier.lignes_exemplaires.filter(pointe=True).exists()
        )
        self.assertFalse(
            PartagePanier.objects.filter(panier=panier, compte=self.agent2).exists()
        )
        self.assertTrue(
            PartagePanier.objects.filter(
                panier=panier,
                compte=self.agent7,
                role=RolePanier.GESTIONNAIRE,
            ).exists()
        )
        self.assertTrue(
            ProvenancePanier.objects.filter(
                source=SourcePanierPMB.CADDIE,
                legacy_id=101,
                panier=panier,
            ).exists()
        )

    def test_validation_refuse_proprietaire_inactif_ou_incomplet(self):
        attente = PanierPMBEnAttente.objects.get(legacy_id=101)
        reponse = self.client_root.post(
            self._url_valider(attente),
            {"proprietaire": self.inactif.pk},
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertTrue(reponse.context["form"].errors["proprietaire"])
        self.assertEqual(Panier.objects.count(), 0)
        self.assertTrue(PanierPMBEnAttente.objects.filter(pk=attente.pk).exists())

        incomplete = PanierPMBEnAttente.objects.get(legacy_id=103)
        page = self.client_root.get(self._url_valider(incomplete))
        self.assertContains(page, "Panier incomplet")
        self.assertNotContains(page, "Valider et attribuer le panier")
        reponse = self.client_root.post(
            self._url_valider(incomplete),
            {"proprietaire": self.agent1.pk},
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "ne peut pas être validé")
        self.assertEqual(Panier.objects.count(), 0)
        self.assertTrue(
            PanierPMBEnAttente.objects.filter(pk=incomplete.pk).exists()
        )

    def test_validation_refuse_provenance_deja_existante(self):
        attente = PanierPMBEnAttente.objects.get(legacy_id=108)
        ProvenancePanier.objects.create(
            source=SourcePanierPMB.CADDIE, legacy_id=108
        )
        reponse = self.client_root.post(
            self._url_valider(attente),
            {"proprietaire": self.agent1.pk},
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertTrue(reponse.context["form"].non_field_errors())
        self.assertEqual(Panier.objects.count(), 0)
        self.assertTrue(PanierPMBEnAttente.objects.filter(pk=attente.pk).exists())

    def test_liste_vide(self):
        PanierPMBEnAttente.objects.all().delete()
        reponse = self.client_root.get(self._url_liste())
        self.assertContains(reponse, "Aucun panier PMB en attente")
        self.assertEqual(reponse.context["nb_attentes"], 0)
