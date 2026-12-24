"""Tests de la situation réelle des exemplaires (prêt en cours)."""
from datetime import timedelta

from django.db import connection
from django.test import Client, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from acces.utilitaires_tests import donner_acces
from accounts.models import Compte
from adherents.models import Adherent
from catalogue.models import Exemplaire, Notice, StatutExemplaire
from prets.models import ParametresRetards, Pret


def _client(*acces: str, username: str) -> Client:
    compte = Compte.objects.create_user(username=username)
    compte.force_password_change = False
    compte.save()
    if acces:
        donner_acces(compte, *acces)
    client = Client()
    client.force_login(compte)
    return client


class SituationExemplaireTest(TestCase):
    def setUp(self):
        self.aujourdhui = timezone.localdate()
        self.notice = Notice.objects.create(
            legacy_notice_id=127481,
            titre="La Forteresse du Chaudron Noir",
        )
        self.statut_empruntable = StatutExemplaire.objects.create(
            legacy_idstatut=1, libelle="Empruntable"
        )
        self.statut_perdu = StatutExemplaire.objects.create(
            legacy_idstatut=2, libelle="Perdu"
        )
        self.exemplaire = Exemplaire.objects.create(
            legacy_expl_id=133416,
            notice=self.notice,
            code_barres="5901206977",
            cote="R LEN",
            statut=self.statut_empruntable,
        )
        self.adherent = Adherent.objects.create(
            legacy_empr_id=6762,
            nom="Dupont",
            prenom="Marie",
            code_barres="CB-EMPRUNT-6762",
        )
        self.url_notice = reverse(
            "catalogue:notice_detail", args=[self.notice.legacy_notice_id]
        )
        self.url_exemplaires = reverse("catalogue:exemplaires")

    def _pret(self, exemplaire=None, *, echeance, avec_adherent=True):
        exemplaire = exemplaire or self.exemplaire
        return Pret.objects.create(
            legacy_idexpl=exemplaire.legacy_expl_id,
            legacy_idempr=6762,
            adherent=self.adherent if avec_adherent else None,
            exemplaire=exemplaire,
            date_pret=timezone.now() - timedelta(days=80),
            date_retour_prevue=echeance,
        )

    def _client_notice(
        self, *, avec_prets: bool, avec_adherents: bool = False
    ) -> Client:
        acces = ["catalogue_notices"]
        if avec_prets:
            acces.append("prets_consultation")
        if avec_adherents:
            acces.append("adherents_lecteurs")
        return _client(*acces, username="agent-notice-situation")

    def _client_exemplaires(
        self, *, avec_prets: bool, avec_adherents: bool = False
    ) -> Client:
        acces = ["catalogue_exemplaires"]
        if avec_prets:
            acces.append("prets_consultation")
        if avec_adherents:
            acces.append("adherents_lecteurs")
        return _client(*acces, username="agent-exemplaires-situation")

    def test_fiche_notice_emprunte_en_retard_avec_droit_prets(self):
        parametres = ParametresRetards.charger()
        parametres.couleur_niveau_3 = "violet"
        parametres.save()
        pret = self._pret(echeance=self.aujourdhui - timedelta(days=70))
        client = self._client_notice(avec_prets=True)

        reponse = client.get(self.url_notice)

        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Emprunté")
        self.assertContains(reponse, 'href="/prets/adherents/6762/"')
        self.assertContains(
            reponse,
            f'Retour prévu le {pret.date_retour_prevue:%d/%m/%Y}',
        )
        self.assertContains(reponse, "<span>En retard de 70 jours</span>", html=True)
        self.assertContains(reponse, 'data-couleur="violet"')
        self.assertNotContains(reponse, "<span>Empruntable</span>", html=True)
        self.assertTrue(reponse.context["peut_voir_prets"])
        self.assertFalse(reponse.context["peut_voir_fiche_adherent"])

    def test_fiche_notice_lien_direct_fiche_adherent_avec_les_deux_droits(self):
        self._pret(echeance=self.aujourdhui - timedelta(days=70))
        client = self._client_notice(avec_prets=True, avec_adherents=True)

        reponse = client.get(self.url_notice)

        self.assertEqual(reponse.status_code, 200)
        self.assertContains(
            reponse,
            'href="/adherents/6762/?next=/catalogue/127481/"',
        )
        self.assertContains(reponse, "Emprunté")
        self.assertContains(reponse, "voir la fiche de l’adhérent")
        self.assertTrue(reponse.context["peut_voir_fiche_adherent"])
        fiche = client.get("/adherents/6762/?next=/catalogue/127481/")
        self.assertEqual(fiche.status_code, 200)
        self.assertContains(fiche, "Retour à la notice")
        self.assertContains(fiche, 'href="/catalogue/127481/"')

    def test_fiche_notice_lien_absent_sans_adherent(self):
        self._pret(echeance=self.aujourdhui - timedelta(days=70), avec_adherent=False)
        client = self._client_notice(avec_prets=True, avec_adherents=True)

        reponse = client.get(self.url_notice)

        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "<span>Emprunté</span>", html=True)
        self.assertNotContains(reponse, "/adherents/6762/")
        self.assertNotContains(reponse, "/prets/adherents/6762/")

    def test_fiche_notice_emprunte_sans_droit_prets(self):
        pret = self._pret(echeance=self.aujourdhui - timedelta(days=70))
        client = self._client_notice(avec_prets=False)

        reponse = client.get(self.url_notice)

        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "<span>Emprunté</span>", html=True)
        self.assertNotContains(reponse, "/prets/adherents/6762/")
        self.assertNotContains(reponse, "/adherents/6762/")
        self.assertNotContains(reponse, "Retour prévu")
        self.assertNotContains(reponse, "En retard de")
        self.assertNotContains(reponse, f"{pret.date_retour_prevue:%d/%m/%Y}")
        self.assertNotContains(reponse, "<span>Empruntable</span>", html=True)
        self.assertFalse(reponse.context["peut_voir_prets"])
        self.assertFalse(reponse.context["peut_voir_fiche_adherent"])
        self.assertIsNone(reponse.context["parametres_retards"])

    def test_fiche_notice_emprunte_a_jour_avec_droit_prets(self):
        pret = self._pret(echeance=self.aujourdhui + timedelta(days=5))
        client = self._client_notice(avec_prets=True)

        reponse = client.get(self.url_notice)

        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Emprunté")
        self.assertContains(reponse, 'href="/prets/adherents/6762/"')
        self.assertContains(
            reponse,
            f'Retour prévu le {pret.date_retour_prevue:%d/%m/%Y}',
        )
        self.assertNotContains(reponse, "En retard de")
        self.assertNotContains(reponse, "<span>Empruntable</span>", html=True)

    def test_fiche_notice_emprunte_sans_echeance(self):
        self._pret(echeance=None)
        client = self._client_notice(avec_prets=True)

        reponse = client.get(self.url_notice)

        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Emprunté")
        self.assertContains(reponse, "Échéance inconnue")
        self.assertNotContains(reponse, "En retard de")

    def test_fiche_notice_sans_pret_garde_le_statut_pmb(self):
        Exemplaire.objects.create(
            legacy_expl_id=2,
            notice=self.notice,
            code_barres="EX2",
            statut=self.statut_perdu,
        )
        client = self._client_notice(avec_prets=True)

        reponse = client.get(self.url_notice)

        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "<span>Empruntable</span>", html=True)
        self.assertContains(reponse, "<span>Perdu</span>", html=True)
        self.assertContains(reponse, 'data-variante="succes"')
        self.assertNotContains(reponse, "<span>Emprunté</span>", html=True)

    def test_fiche_notice_emprunte_sans_statut_pmb_affiche_la_colonne(self):
        self.exemplaire.statut = None
        self.exemplaire.save(update_fields=["statut"])
        self._pret(echeance=self.aujourdhui - timedelta(days=10))
        client = self._client_notice(avec_prets=True)

        reponse = client.get(self.url_notice)

        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "<dt>Statut</dt>", html=True)
        self.assertContains(reponse, "Emprunté")

    def test_fiche_notice_n_affiche_aucune_donnee_emprunteur(self):
        self._pret(echeance=self.aujourdhui - timedelta(days=70))
        client = self._client_notice(avec_prets=True)

        reponse = client.get(self.url_notice)

        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Emprunté")
        self.assertContains(reponse, 'href="/prets/adherents/6762/"')
        self.assertNotContains(reponse, "Dupont")
        self.assertNotContains(reponse, "Marie")
        self.assertNotContains(reponse, "CB-EMPRUNT-6762")

    def test_fiche_notice_requetes_constantes_avec_plusieurs_exemplaires(self):
        client = self._client_notice(avec_prets=True, avec_adherents=True)
        ParametresRetards.charger()
        self._pret(echeance=self.aujourdhui - timedelta(days=70))
        client.get(self.url_notice)

        with CaptureQueriesContext(connection) as requetes_une:
            reponse = client.get(self.url_notice)
        self.assertEqual(reponse.status_code, 200)

        for index in range(5):
            exemplaire = Exemplaire.objects.create(
                legacy_expl_id=200 + index,
                notice=self.notice,
                code_barres=f"MULTI-{index}",
                statut=self.statut_empruntable,
            )
            self._pret(
                exemplaire,
                echeance=self.aujourdhui - timedelta(days=10 + index),
            )
        with CaptureQueriesContext(connection) as requetes_plusieurs:
            reponse = client.get(self.url_notice)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "En retard de 70 jours")
        self.assertEqual(len(requetes_une), len(requetes_plusieurs))

    def test_liste_exemplaires_emprunte_en_retard_avec_droit_prets(self):
        pret = self._pret(echeance=self.aujourdhui - timedelta(days=70))
        client = self._client_exemplaires(avec_prets=True)

        reponse = client.get(self.url_exemplaires)

        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Emprunté")
        self.assertContains(reponse, 'href="/prets/adherents/6762/"')
        self.assertContains(
            reponse,
            f'Retour prévu le {pret.date_retour_prevue:%d/%m/%Y}',
        )
        self.assertContains(reponse, "<span>En retard de 70 jours</span>", html=True)
        self.assertContains(reponse, 'data-couleur="rouge"')
        self.assertNotContains(reponse, "<span>Empruntable</span>", html=True)

    def test_liste_exemplaires_lien_direct_fiche_adherent(self):
        self._pret(echeance=self.aujourdhui - timedelta(days=70))
        client = self._client_exemplaires(avec_prets=True, avec_adherents=True)

        reponse = client.get(self.url_exemplaires)

        self.assertEqual(reponse.status_code, 200)
        self.assertContains(
            reponse,
            'href="/adherents/6762/?next=/catalogue/exemplaires/"',
        )
        self.assertContains(reponse, "voir la fiche de l’adhérent")

    def test_liste_exemplaires_emprunte_sans_droit_prets(self):
        self._pret(echeance=self.aujourdhui - timedelta(days=70))
        client = self._client_exemplaires(avec_prets=False)

        reponse = client.get(self.url_exemplaires)

        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "<span>Emprunté</span>", html=True)
        self.assertNotContains(reponse, "/prets/adherents/6762/")
        self.assertNotContains(reponse, "/adherents/6762/")
        self.assertNotContains(reponse, "Retour prévu")
        self.assertNotContains(reponse, "En retard de")
        self.assertNotContains(reponse, "<span>Empruntable</span>", html=True)

    def test_liste_exemplaires_sans_pret_garde_le_statut_pmb(self):
        client = self._client_exemplaires(avec_prets=True)

        reponse = client.get(self.url_exemplaires)

        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "<span>Empruntable</span>", html=True)
        self.assertNotContains(reponse, "<span>Emprunté</span>", html=True)

    def test_liste_exemplaires_requetes_constantes_avec_plusieurs_exemplaires(self):
        client = self._client_exemplaires(avec_prets=True, avec_adherents=True)
        ParametresRetards.charger()
        self._pret(echeance=self.aujourdhui - timedelta(days=70))
        client.get(self.url_exemplaires)

        with CaptureQueriesContext(connection) as requetes_une:
            reponse = client.get(self.url_exemplaires)
        self.assertEqual(reponse.status_code, 200)

        for index in range(5):
            exemplaire = Exemplaire.objects.create(
                legacy_expl_id=300 + index,
                notice=self.notice,
                code_barres=f"LISTE-{index}",
                statut=self.statut_empruntable,
            )
            self._pret(
                exemplaire,
                echeance=self.aujourdhui - timedelta(days=10 + index),
            )
        with CaptureQueriesContext(connection) as requetes_plusieurs:
            reponse = client.get(self.url_exemplaires)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "En retard de 70 jours")
        self.assertEqual(len(requetes_une), len(requetes_plusieurs))
