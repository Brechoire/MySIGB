"""Tests des périodiques : modèles, services, vues, droits et navigation."""
from datetime import date, timedelta
from urllib.parse import urlparse

from django.contrib import admin as django_admin
from django.core.exceptions import ValidationError
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from acces import registre
from acces.utilitaires_tests import donner_acces
from accounts.models import Compte
from adherents.models import Adherent
from catalogue.models import Bulletin, Exemplaire, Notice, Site

from .admin import (
    AbonnementAdmin,
    DestinataireCirculationInline,
    ExemplaireCirculationAdmin,
    ListeCirculationAdmin,
)
from .models import (
    Abonnement,
    DestinataireCirculation,
    EtapeCirculation,
    ExemplaireCirculation,
    ListeCirculation,
)
from .services import grouper_documents, lire_filtres, site_impose_pour

URL = reverse("periodiques:circulation")


def _client(acces=("periodiques_circulation",), username="agent-periodiques", **extra):
    compte = Compte.objects.create_user(username=username, **extra)
    compte.force_password_change = False
    compte.save()
    if acces:
        donner_acces(compte, *acces)
    client = Client()
    client.force_login(compte)
    return client


class DonneesPeriodiquesMixin:
    def creer_donnees(self):
        self.aujourdhui = timezone.localdate()
        self.site_anor = Site.objects.create(
            legacy_idlocation=13, libelle="LE 36 - ANOR"
        )
        self.site_fourmies = Site.objects.create(
            legacy_idlocation=5, libelle="Médiathèque de Fourmies"
        )
        self.notice_sv = Notice.objects.create(
            legacy_notice_id=101, titre="Science et Vie", niveau_biblio="s"
        )
        self.notice_lm = Notice.objects.create(
            legacy_notice_id=102, titre="Le Monde", niveau_biblio="s"
        )
        self.notice_roman = Notice.objects.create(
            legacy_notice_id=103, titre="Un roman"
        )
        self.dupont = Adherent.objects.create(
            legacy_empr_id=10, code_barres="AD10", nom="Dupont", prenom="Marie"
        )
        self.martin = Adherent.objects.create(
            legacy_empr_id=11, code_barres="AD11", nom="Martin", prenom="Paul"
        )
        self.bertrand = Adherent.objects.create(
            legacy_empr_id=12, code_barres="AD12", nom="Bertrand", prenom="Léa"
        )
        self.abo_anor = Abonnement.objects.create(
            legacy_abt_id=1,
            nom="Science et Vie — Anor",
            periodique=self.notice_sv,
            site=self.site_anor,
        )
        self.abo_fourmies = Abonnement.objects.create(
            legacy_abt_id=2,
            nom="Le Monde — Fourmies",
            periodique=self.notice_lm,
            site=self.site_fourmies,
        )
        self.abo_inactif = Abonnement.objects.create(
            legacy_abt_id=3,
            nom="Abonnement inactif",
            periodique=self.notice_lm,
            site=self.site_anor,
            actif=False,
        )
        self.liste_anor = ListeCirculation.objects.create(
            legacy_serialcirc_id=10,
            abonnement=self.abo_anor,
            type_circulation=ListeCirculation.TypeCirculation.ROTATIVE,
            duree_consultation=7,
        )
        self.dest_dupont = DestinataireCirculation.objects.create(
            legacy_serialcirc_diff_id=100,
            liste=self.liste_anor,
            adherent=self.dupont,
            ordre=0,
        )
        self.dest_martin = DestinataireCirculation.objects.create(
            legacy_serialcirc_diff_id=101,
            liste=self.liste_anor,
            adherent=self.martin,
            ordre=1,
            duree_consultation=3,
        )
        self.liste_fourmies = ListeCirculation.objects.create(
            legacy_serialcirc_id=11,
            abonnement=self.abo_fourmies,
            type_circulation=ListeCirculation.TypeCirculation.ETOILE,
            duree_consultation=5,
        )
        self.dest_bertrand = DestinataireCirculation.objects.create(
            legacy_serialcirc_diff_id=102,
            liste=self.liste_fourmies,
            adherent=self.bertrand,
            ordre=0,
        )
        self.liste_sans_retour = ListeCirculation.objects.create(
            legacy_serialcirc_id=12,
            abonnement=self.abo_anor,
            type_circulation=ListeCirculation.TypeCirculation.ROTATIVE,
            sans_retour=True,
            duree_consultation=4,
        )
        self.dest_sr = DestinataireCirculation.objects.create(
            legacy_serialcirc_diff_id=103,
            liste=self.liste_sans_retour,
            adherent=self.dupont,
            ordre=0,
        )
        self.bulletin_sv_1 = Bulletin.objects.create(
            legacy_bulletin_id=201,
            notice=self.notice_sv,
            numero="42",
            mention_date="avril 2026",
            date=date(2026, 4, 1),
        )
        self.bulletin_sv_2 = Bulletin.objects.create(
            legacy_bulletin_id=202,
            notice=self.notice_sv,
            numero="41",
            date=date(2026, 3, 1),
        )
        self.bulletin_sv_sr = Bulletin.objects.create(
            legacy_bulletin_id=203,
            notice=self.notice_sv,
            numero="40",
            date=date(2026, 2, 1),
            mention_date="février 2026",
        )
        self.bulletin_lm = Bulletin.objects.create(
            legacy_bulletin_id=204,
            notice=self.notice_lm,
            numero="120",
            date=date(2026, 4, 15),
            mention_date="15 avril 2026",
        )
        self.ex_anor_1 = Exemplaire.objects.create(
            legacy_expl_id=301,
            code_barres="CB-ANOR-1",
            bulletin=self.bulletin_sv_1,
            site=self.site_anor,
        )
        self.ex_anor_2 = Exemplaire.objects.create(
            legacy_expl_id=302,
            code_barres="CB-ANOR-2",
            bulletin=self.bulletin_sv_2,
            site=self.site_anor,
        )
        self.ex_anor_sr = Exemplaire.objects.create(
            legacy_expl_id=303,
            code_barres="CB-ANOR-SR",
            bulletin=self.bulletin_sv_sr,
            site=self.site_anor,
        )
        self.ex_fourmies = Exemplaire.objects.create(
            legacy_expl_id=304,
            code_barres="CB-FOURMIES",
            bulletin=self.bulletin_lm,
            site=self.site_fourmies,
        )
        self.doc_anor_1 = ExemplaireCirculation.objects.create(
            legacy_serialcirc_expl_id=400,
            exemplaire=self.ex_anor_1,
            liste=self.liste_anor,
        )
        self.doc_anor_2 = ExemplaireCirculation.objects.create(
            legacy_serialcirc_expl_id=401,
            exemplaire=self.ex_anor_2,
            liste=self.liste_anor,
            etat=ExemplaireCirculation.Etat.EN_CIRCULATION,
            date_debut=self.aujourdhui - timedelta(days=10),
        )
        self.etape_anor_1 = EtapeCirculation.objects.create(
            legacy_serialcirc_circ_id=500,
            exemplaire_circulation=self.doc_anor_2,
            destinataire=self.dest_dupont,
            ordre=0,
            date_prevue=self.aujourdhui - timedelta(days=2),
        )
        self.etape_anor_2 = EtapeCirculation.objects.create(
            legacy_serialcirc_circ_id=501,
            exemplaire_circulation=self.doc_anor_2,
            destinataire=self.dest_martin,
            ordre=1,
            date_prevue=self.aujourdhui + timedelta(days=1),
        )
        self.doc_sans_retour = ExemplaireCirculation.objects.create(
            legacy_serialcirc_expl_id=402,
            exemplaire=self.ex_anor_sr,
            liste=self.liste_sans_retour,
        )
        self.doc_fourmies = ExemplaireCirculation.objects.create(
            legacy_serialcirc_expl_id=403,
            exemplaire=self.ex_fourmies,
            liste=self.liste_fourmies,
        )
        self.client_superuser = _client(
            acces=(), username="root-periodiques", is_superuser=True
        )
        self.compte_superuser = Compte.objects.get(username="root-periodiques")
        self.client_autorise = _client(username="agent-periodiques")
        self.compte_anor = Compte.objects.create_user(
            username="anor", password="test", site=self.site_anor
        )
        self.compte_anor.force_password_change = False
        self.compte_anor.save()
        donner_acces(self.compte_anor, "periodiques_circulation")
        self.client_anor = Client()
        self.client_anor.force_login(self.compte_anor)


class ModelesPeriodiquesTest(TestCase):
    def setUp(self):
        self.site = Site.objects.create(legacy_idlocation=13, libelle="Anor")
        self.notice = Notice.objects.create(legacy_notice_id=1, titre="Revue")
        self.autre_notice = Notice.objects.create(legacy_notice_id=2, titre="Autre")
        self.adherent = Adherent.objects.create(
            legacy_empr_id=1, nom="Dupont", prenom="Jean"
        )
        self.abo = Abonnement.objects.create(
            nom="Abo", periodique=self.notice, site=self.site
        )
        self.liste = ListeCirculation.objects.create(
            abonnement=self.abo, duree_consultation=5
        )
        self.bulletin = Bulletin.objects.create(
            legacy_bulletin_id=1, notice=self.notice, numero="1"
        )
        self.exemplaire = Exemplaire.objects.create(
            legacy_expl_id=1, code_barres="CB1", bulletin=self.bulletin, site=self.site
        )

    def test_validation_abonnement_dates_inverses(self):
        abo = Abonnement(
            nom="Invalide",
            periodique=self.notice,
            site=self.site,
            date_debut=date(2026, 2, 1),
            date_fin=date(2026, 1, 1),
        )
        with self.assertRaises(ValidationError):
            abo.full_clean()

    def test_validation_exemplaire_circulation(self):
        ex_sans_bulletin = Exemplaire.objects.create(
            legacy_expl_id=2, code_barres="CB2", notice=self.notice, site=self.site
        )
        with self.assertRaises(ValidationError):
            ExemplaireCirculation(
                exemplaire=ex_sans_bulletin, liste=self.liste
            ).full_clean()
        bulletin_autre = Bulletin.objects.create(
            legacy_bulletin_id=2, notice=self.autre_notice
        )
        ex_autre = Exemplaire.objects.create(
            legacy_expl_id=3, code_barres="CB3", bulletin=bulletin_autre
        )
        with self.assertRaises(ValidationError):
            ExemplaireCirculation(exemplaire=ex_autre, liste=self.liste).full_clean()
        doc = ExemplaireCirculation(exemplaire=self.exemplaire, liste=self.liste)
        doc.full_clean()

    def test_classement_retard_et_destinataires(self):
        doc = ExemplaireCirculation.objects.create(
            exemplaire=self.exemplaire,
            liste=self.liste,
            etat=ExemplaireCirculation.Etat.EN_CIRCULATION,
        )
        dest = DestinataireCirculation.objects.create(
            liste=self.liste, adherent=self.adherent, ordre=0
        )
        etape = EtapeCirculation.objects.create(
            exemplaire_circulation=doc,
            destinataire=dest,
            ordre=0,
            date_prevue=timezone.localdate() - timedelta(days=2),
        )
        self.assertEqual(doc.classement, "en_circulation")
        self.assertEqual(doc.classement_libelle, "En cours de circulation")
        self.assertTrue(doc.est_en_retard)
        self.assertEqual(doc.jours_retard, 2)
        self.assertEqual(doc.etape_courante, etape)
        self.assertEqual(doc.etape_courante_id, etape.pk)
        self.assertEqual(doc.destinataires_affiches, [self.adherent])
        self.assertEqual(etape.duree_effective, 5)
        etape.date_pointage = timezone.localdate()
        etape.save()
        doc.refresh_from_db()
        self.assertFalse(doc.est_en_retard)
        self.assertEqual(doc.jours_retard, 0)

    def test_liste_sans_retour_et_duree_destinataire(self):
        liste = ListeCirculation.objects.create(
            abonnement=self.abo, sans_retour=True, duree_consultation=5
        )
        dest = DestinataireCirculation.objects.create(
            liste=liste, adherent=self.adherent, ordre=0, duree_consultation=2
        )
        doc = ExemplaireCirculation.objects.create(
            exemplaire=self.exemplaire,
            liste=liste,
            etat=ExemplaireCirculation.Etat.A_FAIRE_CIRCULER,
        )
        etape = EtapeCirculation.objects.create(
            exemplaire_circulation=doc, destinataire=dest, ordre=0
        )
        self.assertEqual(doc.classement, "sans_retour")
        self.assertFalse(doc.est_en_retard)
        self.assertEqual(etape.duree_effective, 2)
        self.assertEqual(doc.destinataires_affiches, [self.adherent])
        self.assertIn("sans retour", str(liste))

    def test_str_et_ordre_etapes(self):
        self.assertIn("Abo", str(self.abo))
        self.assertIn("Dupont", str(self.adherent))
        doc = ExemplaireCirculation.objects.create(
            exemplaire=self.exemplaire, liste=self.liste
        )
        dest2 = DestinataireCirculation.objects.create(
            liste=self.liste, adherent=self.adherent, ordre=1
        )
        etape2 = EtapeCirculation.objects.create(
            exemplaire_circulation=doc, destinataire=dest2, ordre=1
        )
        etape1 = EtapeCirculation.objects.create(
            exemplaire_circulation=doc,
            destinataire=DestinataireCirculation.objects.create(
                liste=self.liste,
                adherent=Adherent.objects.create(
                    legacy_empr_id=2, nom="Martin", prenom="Paul"
                ),
                ordre=0,
            ),
            ordre=0,
        )
        self.assertEqual(list(doc.etapes.all()), [etape1, etape2])
        self.assertEqual(str(doc), f"CB1 ({self.liste})")
        self.assertIn("Étape", str(etape1))


class CirculationVuesTest(DonneesPeriodiquesMixin, TestCase):
    def setUp(self):
        self.creer_donnees()

    def test_site_impose_pour(self):
        self.assertIsNone(site_impose_pour(None))
        compte_sans_site = Compte.objects.create_user(username="sans-site")
        self.assertIsNone(site_impose_pour(compte_sans_site))
        self.assertEqual(site_impose_pour(self.compte_anor), self.site_anor.pk)
        self.assertIsNone(site_impose_pour(self.compte_superuser))

    def test_liste_groupee_et_colonnes(self):
        reponse = self.client_superuser.get(URL)
        self.assertEqual(reponse.status_code, 200)
        self.assertTemplateUsed(reponse, "periodiques/circulation.html")
        sections = reponse.context["sections"]
        self.assertEqual(
            [section["cle"] for section in sections],
            ["a_faire_circuler", "en_circulation", "sans_retour"],
        )
        self.assertEqual(
            [section["libelle"] for section in sections],
            ["À faire circuler", "En cours de circulation", "Sans retour"],
        )
        self.assertContains(reponse, "CB-ANOR-2")
        self.assertContains(reponse, "CB-ANOR-1")
        self.assertContains(reponse, "CB-ANOR-SR")
        self.assertContains(reponse, "CB-FOURMIES")
        self.assertContains(reponse, "Science et Vie")
        self.assertContains(reponse, "avril 2026")
        self.assertContains(reponse, "42")
        self.assertContains(reponse, "Dupont Marie")
        self.assertContains(reponse, "En retard de 2 jours")
        self.assertContains(reponse, 'name="selection"', count=4)
        self.assertContains(reponse, "Imprimer les listes des bulletins cochés")
        self.assertContains(reponse, "Retourner les bulletins sélectionnés")
        self.assertContains(reponse, "Supprimer les sans retour sélectionnés")
        # Le superuser voit toutes les pages, donc le lien vers la notice.
        self.assertContains(reponse, reverse("catalogue:notice_detail", args=[101]))
        self.assertContains(reponse, 'aria-label="Scanner un code-barres de document"')

    def test_lien_notice_selon_droit_catalogue(self):
        reponse = self.client_autorise.get(URL)
        self.assertNotContains(
            reponse, reverse("catalogue:notice_detail", args=[101])
        )
        client = _client(
            acces=("periodiques_circulation", "catalogue_notices"),
            username="agent-catalogue",
        )
        reponse = client.get(URL)
        self.assertContains(reponse, reverse("catalogue:notice_detail", args=[101]))

    def test_filtres_options_et_validation(self):
        reponse = self.client_superuser.get(
            URL,
            {
                "site": self.site_fourmies.pk,
                "abonnements": [self.abo_fourmies.pk],
                "periodiques": [self.notice_lm.pk],
            },
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(
            [doc.exemplaire.code_barres for doc in reponse.context["page"]],
            ["CB-FOURMIES"],
        )
        self.assertContains(
            reponse, f'<input type="hidden" name="site" value="{self.site_fourmies.pk}">'
        )
        self.assertContains(
            reponse,
            f'<input type="hidden" name="abonnements" value="{self.abo_fourmies.pk}">',
        )
        self.assertContains(
            reponse,
            f'<input type="hidden" name="periodiques" value="{self.notice_lm.pk}">',
        )
        self.assertEqual(
            [a.pk for a in reponse.context["filtres"].abonnements_options],
            [self.abo_fourmies.pk, self.abo_anor.pk],
        )
        self.assertNotIn(
            self.abo_inactif.pk,
            [a.pk for a in reponse.context["filtres"].abonnements_options],
        )
        self.assertEqual(
            [n.pk for n in reponse.context["filtres"].periodiques_options],
            [self.notice_lm.pk, self.notice_sv.pk],
        )
        # Valeurs inconnues ignorées.
        reponse = self.client_superuser.get(
            URL,
            {"site": "9999", "abonnements": ["x", "9999"], "periodiques": ["y"]},
        )
        self.assertEqual(reponse.context["page"].paginator.count, 4)
        self.assertIsNone(reponse.context["filtres"].site)
        self.assertEqual(reponse.context["filtres"].abonnements, ())
        self.assertEqual(reponse.context["filtres"].periodiques, ())
        # Filtre abonnement seul.
        reponse = self.client_superuser.get(
            URL, {"abonnements": [self.abo_anor.pk]}
        )
        self.assertEqual(reponse.context["page"].paginator.count, 3)
        # Filtre période seul.
        reponse = self.client_superuser.get(
            URL, {"periodiques": [self.notice_lm.pk]}
        )
        self.assertEqual(
            [doc.exemplaire.code_barres for doc in reponse.context["page"]],
            ["CB-FOURMIES"],
        )
        # Inactif non filtrable.
        reponse = self.client_superuser.get(
            URL, {"abonnements": [self.abo_inactif.pk]}
        )
        self.assertEqual(reponse.context["page"].paginator.count, 4)

    def test_localisation_superuser_et_compte_sans_site(self):
        reponse = self.client_superuser.get(URL)
        self.assertEqual(
            [site.pk for site in reponse.context["filtres"].sites],
            [self.site_anor.pk, self.site_fourmies.pk],
        )
        self.assertContains(reponse, 'name="site"')
        self.assertContains(reponse, "Toutes les localisations")
        client_sans_site = _client(username="agent-sans-site")
        reponse = client_sans_site.get(URL)
        self.assertContains(reponse, 'name="site"')
        self.assertEqual(reponse.context["page"].paginator.count, 4)

    def test_localisation_imposee_compte_mediateque(self):
        reponse = self.client_anor.get(URL)
        self.assertEqual(reponse.status_code, 200)
        self.assertNotContains(reponse, 'name="site"')
        self.assertContains(reponse, "Localisation du compte")
        self.assertContains(reponse, "LE 36 - ANOR")
        self.assertEqual(
            [doc.exemplaire.code_barres for doc in reponse.context["page"]],
            ["CB-ANOR-1", "CB-ANOR-2", "CB-ANOR-SR"],
        )
        self.assertNotContains(reponse, "CB-FOURMIES")
        # Paramètre site forgé ignoré.
        reponse = self.client_anor.get(URL, {"site": self.site_fourmies.pk})
        self.assertEqual(reponse.context["page"].paginator.count, 3)
        self.assertNotContains(reponse, "CB-FOURMIES")
        # Options limitées au site imposé.
        self.assertEqual(
            [a.pk for a in reponse.context["filtres"].abonnements_options],
            [self.abo_anor.pk],
        )
        self.assertEqual(
            [n.pk for n in reponse.context["filtres"].periodiques_options],
            [self.notice_sv.pk],
        )
        # Scan hors localisation refusé.
        reponse = self.client_anor.get(URL, {"cb": "CB-FOURMIES"})
        self.assertContains(reponse, "Ce document n&#x27;est pas en circulation.")
        self.assertNotContains(reponse, "Document scanné")
        # Action sur un document hors localisation refusée.
        reponse = self.client_anor.post(
            URL, {"action": "imprimer", "selection": [self.doc_fourmies.pk]}
        )
        self.assertEqual(reponse.status_code, 302)
        self.assertRedirects(reponse, URL, fetch_redirect_response=False)
        self.doc_fourmies.refresh_from_db()
        self.assertEqual(
            self.doc_fourmies.etat, ExemplaireCirculation.Etat.A_FAIRE_CIRCULER
        )
        self.assertFalse(self.doc_fourmies.etapes.exists())

    def test_scan_trouve_introuvable_et_filtres_ignores(self):
        reponse = self.client_superuser.get(URL, {"cb": "CB-ANOR-2"})
        self.assertContains(reponse, "Document scanné")
        self.assertContains(reponse, "CB-ANOR-2")
        self.assertContains(reponse, "En retard de 2 jours")
        self.assertContains(reponse, "Imprimer la liste de circulation")
        self.assertContains(reponse, "Retourner ce bulletin")
        self.assertContains(
            reponse, f'name="selection" value="{self.doc_anor_2.pk}"'
        )
        # Le scan ignore les filtres abonnement/périodique.
        reponse = self.client_superuser.get(
            URL,
            {"cb": "CB-ANOR-1", "periodiques": [self.notice_lm.pk]},
        )
        self.assertContains(reponse, "Document scanné")
        self.assertContains(reponse, "CB-ANOR-1")
        reponse = self.client_superuser.get(URL, {"cb": "INCONNU"})
        self.assertContains(reponse, "Ce document n&#x27;est pas en circulation.")
        self.assertNotContains(reponse, "Document scanné")
        # Code-barres vide : aucun message d'erreur.
        reponse = self.client_superuser.get(URL, {"cb": "   "})
        self.assertNotContains(reponse, "Ce document n&#x27;est pas en circulation.")
        # Exemplaire hors circulation (non périodique).
        ex_roman = Exemplaire.objects.create(
            legacy_expl_id=399, code_barres="CB-ROMAN", notice=self.notice_roman,
            site=self.site_anor,
        )
        reponse = self.client_superuser.get(URL, {"cb": ex_roman.code_barres})
        self.assertContains(reponse, "Ce document n&#x27;est pas en circulation.")

    def test_scan_sans_retour_propose_suppression(self):
        reponse = self.client_autorise.get(URL, {"cb": "CB-ANOR-SR"})
        self.assertContains(reponse, "Document scanné")
        self.assertContains(reponse, "Supprimer ce sans retour")
        self.assertNotContains(reponse, "Retourner ce bulletin")

    def test_action_imprimer_demarre_et_fiche(self):
        reponse = self.client_superuser.post(
            URL, {"action": "imprimer", "selection": [self.doc_anor_1.pk]}
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertTemplateUsed(reponse, "periodiques/impression.html")
        self.assertContains(reponse, "Liste de circulation — Science et Vie")
        self.assertContains(reponse, "Dupont Marie")
        self.assertContains(reponse, "Martin Paul")
        self.assertContains(reponse, "CB-ANOR-1")
        self.assertContains(reponse, "Science et Vie — Anor")
        self.assertContains(reponse, "Retour à la circulation")
        self.doc_anor_1.refresh_from_db()
        self.assertEqual(
            self.doc_anor_1.etat, ExemplaireCirculation.Etat.EN_CIRCULATION
        )
        self.assertEqual(self.doc_anor_1.date_debut, self.aujourdhui)
        etapes = list(self.doc_anor_1.etapes.all())
        self.assertEqual([e.ordre for e in etapes], [0, 1])
        self.assertEqual(
            [e.date_prevue for e in etapes],
            [self.aujourdhui + timedelta(days=7), self.aujourdhui + timedelta(days=10)],
        )
        self.assertEqual([e.duree_effective for e in etapes], [7, 3])
        # Réimpression : pas de duplication ni de changement de dates.
        reponse2 = self.client_superuser.post(
            URL, {"action": "imprimer", "selection": [self.doc_anor_1.pk]}
        )
        self.assertEqual(reponse2.status_code, 200)
        self.doc_anor_1.refresh_from_db()
        self.assertEqual(self.doc_anor_1.etapes.count(), 2)
        self.assertEqual(self.doc_anor_1.date_debut, self.aujourdhui)

    def test_impression_multiple(self):
        reponse = self.client_superuser.post(
            URL,
            {
                "action": "imprimer",
                "selection": [self.doc_anor_2.pk, self.doc_fourmies.pk],
            },
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Liste de circulation — Science et Vie", count=1)
        self.assertContains(reponse, "Liste de circulation — Le Monde", count=1)
        self.assertContains(reponse, "CB-FOURMIES")
        self.assertEqual(len(reponse.context["documents"]), 2)

    def test_impression_sans_destinataire_refusee_sans_mutation(self):
        liste_vide = ListeCirculation.objects.create(
            legacy_serialcirc_id=13, abonnement=self.abo_anor
        )
        bulletin = Bulletin.objects.create(
            legacy_bulletin_id=205, notice=self.notice_sv, numero="39"
        )
        ex = Exemplaire.objects.create(
            legacy_expl_id=305, code_barres="CB-VIDE", bulletin=bulletin,
            site=self.site_anor,
        )
        doc_vide = ExemplaireCirculation.objects.create(
            exemplaire=ex, liste=liste_vide
        )
        reponse = self.client_superuser.post(
            URL,
            {
                "action": "imprimer",
                "selection": [self.doc_anor_1.pk, doc_vide.pk],
            },
        )
        self.assertRedirects(reponse, URL, fetch_redirect_response=False)
        self.doc_anor_1.refresh_from_db()
        doc_vide.refresh_from_db()
        self.assertEqual(
            self.doc_anor_1.etat, ExemplaireCirculation.Etat.A_FAIRE_CIRCULER
        )
        self.assertEqual(doc_vide.etat, ExemplaireCirculation.Etat.A_FAIRE_CIRCULER)
        self.assertFalse(self.doc_anor_1.etapes.exists())
        self.assertFalse(doc_vide.etapes.exists())

    def test_action_retourner_avance_puis_cloture(self):
        reponse = self.client_superuser.post(
            URL, {"action": "retourner", "selection": [self.doc_anor_2.pk]}
        )
        self.assertRedirects(reponse, URL, fetch_redirect_response=False)
        self.etape_anor_1.refresh_from_db()
        self.etape_anor_2.refresh_from_db()
        self.assertEqual(self.etape_anor_1.date_pointage, self.aujourdhui)
        self.assertIsNone(self.etape_anor_2.date_pointage)
        self.assertTrue(
            ExemplaireCirculation.objects.filter(pk=self.doc_anor_2.pk).exists()
        )
        messages = [str(m) for m in reponse.wsgi_request._messages]
        self.assertIn("1 bulletin retourné.", messages)
        # Dernier retour : la circulation est clôturée et le suivi supprimé.
        reponse = self.client_superuser.post(
            URL, {"action": "retourner", "selection": [self.doc_anor_2.pk]}
        )
        self.assertRedirects(reponse, URL, fetch_redirect_response=False)
        self.assertFalse(
            ExemplaireCirculation.objects.filter(pk=self.doc_anor_2.pk).exists()
        )
        self.assertFalse(EtapeCirculation.objects.filter(pk=self.etape_anor_1.pk).exists())
        messages = [str(m) for m in reponse.wsgi_request._messages]
        self.assertTrue(
            any(
                "1 bulletin retourné" in m and "1 circulation clôturée" in m
                for m in messages
            )
        )

    def test_action_retourner_refuse_selection_non_eligible(self):
        reponse = self.client_superuser.post(
            URL,
            {
                "action": "retourner",
                "selection": [self.doc_anor_2.pk, self.doc_anor_1.pk],
            },
        )
        self.assertRedirects(reponse, URL, fetch_redirect_response=False)
        self.etape_anor_1.refresh_from_db()
        self.assertIsNone(self.etape_anor_1.date_pointage)
        messages = [str(m) for m in reponse.wsgi_request._messages]
        self.assertTrue(any("en cours de circulation" in m for m in messages))
        # Sélection vide / action inconnue / identifiant invalide.
        for data in (
            {"action": "retourner"},
            {"action": "supprimer"},
            {"action": "imprimer"},
            {"action": "inconnue", "selection": [self.doc_anor_2.pk]},
            {"action": "retourner", "selection": ["abc"]},
            {"action": "retourner", "selection": ["-1"]},
        ):
            reponse = self.client_superuser.post(URL, data)
            self.assertRedirects(reponse, URL, fetch_redirect_response=False)

    def test_action_supprimer_sans_retour_uniquement(self):
        reponse = self.client_superuser.post(
            URL, {"action": "supprimer", "selection": [self.doc_anor_1.pk]}
        )
        self.assertRedirects(reponse, URL, fetch_redirect_response=False)
        self.assertTrue(
            ExemplaireCirculation.objects.filter(pk=self.doc_anor_1.pk).exists()
        )
        reponse = self.client_superuser.post(
            URL, {"action": "supprimer", "selection": [self.doc_sans_retour.pk]}
        )
        self.assertRedirects(reponse, URL, fetch_redirect_response=False)
        self.assertFalse(
            ExemplaireCirculation.objects.filter(pk=self.doc_sans_retour.pk).exists()
        )
        messages = [str(m) for m in reponse.wsgi_request._messages]
        self.assertIn("1 bulletin sans retour supprimé.", messages)

    def test_impression_sans_retour_ne_supprime_et_ne_retourne(self):
        reponse = self.client_superuser.post(
            URL, {"action": "imprimer", "selection": [self.doc_sans_retour.pk]}
        )
        self.assertEqual(reponse.status_code, 200)
        self.doc_sans_retour.refresh_from_db()
        self.assertEqual(
            self.doc_sans_retour.etat, ExemplaireCirculation.Etat.EN_CIRCULATION
        )
        self.assertEqual(self.doc_sans_retour.date_debut, self.aujourdhui)
        self.assertTrue(self.doc_sans_retour.etapes.exists())
        reponse = self.client_superuser.post(
            URL, {"action": "retourner", "selection": [self.doc_sans_retour.pk]}
        )
        self.assertRedirects(reponse, URL, fetch_redirect_response=False)
        self.assertTrue(
            ExemplaireCirculation.objects.filter(pk=self.doc_sans_retour.pk).exists()
        )

    def test_pagination(self):
        from unittest.mock import patch

        with patch("periodiques.views.PAR_PAGE", 2):
            reponse = self.client_superuser.get(URL)
            self.assertEqual(len(reponse.context["page"]), 2)
            self.assertEqual(reponse.context["page"].paginator.num_pages, 2)
            self.assertContains(reponse, "page=2")
            reponse2 = self.client_superuser.get(URL, {"page": 2})
            self.assertEqual(len(reponse2.context["page"]), 2)

    def test_droits_et_navigation(self):
        anonyme = Client()
        reponse = anonyme.get(URL)
        self.assertEqual(reponse.status_code, 302)
        self.assertIn("/comptes/connexion/", reponse.url)
        client_sans_droit = _client(acces=(), username="sans-droit")
        self.assertEqual(client_sans_droit.get(URL).status_code, 403)
        self.assertEqual(self.client_autorise.get(URL).status_code, 200)
        self.assertIsNotNone(registre.page_pour_vue("periodiques:circulation"))
        navigation = self.client_autorise.get(URL).context["navigation"]
        self.assertEqual(navigation["module_actif"], "circulation")
        groupes = {groupe["titre"]: groupe for groupe in navigation["sidebar_groupes"]}
        self.assertIn("Périodiques", groupes)
        lien = groupes["Périodiques"]["liens"][0]
        self.assertEqual(lien["label"], "Circulation des périodiques")
        self.assertEqual(lien["url"], URL)
        self.assertTrue(lien["actif"])
        # Le groupe disparaît sans le droit.
        navigation_sans_droit = client_sans_droit.get("/").context["navigation"]
        self.assertNotIn(
            "Périodiques",
            [groupe["titre"] for groupe in navigation_sans_droit["sidebar_groupes"]]
            + [groupe["titre"] for groupe in navigation_sans_droit["sidebar_groupes_a_venir"]],
        )

    def test_csrf_et_get_only(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.compte_anor)
        reponse = client.post(
            URL, {"action": "supprimer", "selection": [self.doc_sans_retour.pk]}
        )
        self.assertEqual(reponse.status_code, 403)
        self.assertTrue(
            ExemplaireCirculation.objects.filter(pk=self.doc_sans_retour.pk).exists()
        )
        client.get(URL)
        jeton = client.cookies["csrftoken"].value
        reponse = client.post(
            URL,
            {"action": "supprimer", "selection": [self.doc_sans_retour.pk]},
            HTTP_X_CSRFTOKEN=jeton,
        )
        self.assertEqual(reponse.status_code, 302)
        self.assertFalse(
            ExemplaireCirculation.objects.filter(pk=self.doc_sans_retour.pk).exists()
        )

    def test_accessibilite_structure_tableau_et_formulaires(self):
        reponse = self.client_superuser.get(URL)
        html = reponse.content.decode()
        self.assertIn("<caption", html)
        self.assertIn('scope="col"', html)
        self.assertIn('role="region"', html)
        self.assertIn('tabindex="0"', html)
        self.assertIn('aria-describedby="cb-aide"', html)
        self.assertIn('aria-describedby="abonnements-aide"', html)
        self.assertIn('aria-describedby="periodiques-aide"', html)
        self.assertIn("Sélectionner Science et Vie", html)
        self.assertIn('class="sr-only"', html)

    def test_etat_vide_et_reinitialisation(self):
        ExemplaireCirculation.objects.all().delete()
        reponse = self.client_superuser.get(URL)
        self.assertContains(reponse, "Aucun document en circulation")
        self.assertContains(reponse, "Les exemplaires de bulletins inscrits")
        self.assertNotContains(reponse, "Imprimer les listes des bulletins cochés")
        # Avec un filtre actif mais aucun résultat.
        reponse = self.client_superuser.get(URL, {"site": self.site_anor.pk})
        self.assertContains(reponse, "Aucun document ne correspond à ces critères")
        self.assertContains(reponse, "Réinitialiser les filtres")

    def test_admin_periodiques(self):
        for modele in (
            Abonnement,
            ListeCirculation,
            ExemplaireCirculation,
        ):
            self.assertIn(modele, django_admin.site._registry)
        self.assertIsInstance(django_admin.site._registry[Abonnement], AbonnementAdmin)
        self.assertIsInstance(
            django_admin.site._registry[ListeCirculation], ListeCirculationAdmin
        )
        self.assertIn(
            DestinataireCirculationInline,
            django_admin.site._registry[ListeCirculation].inlines,
        )
        self.assertIsInstance(
            django_admin.site._registry[ExemplaireCirculation],
            ExemplaireCirculationAdmin,
        )
        admin = django_admin.site._registry[Abonnement]
        requete = type("Requete", (), {"user": self.compte_superuser})()
        self.assertTrue(admin.has_add_permission(requete))

    def test_services_lire_filtres_et_groupement(self):
        from django.http import QueryDict

        from .services import filtrer_documents

        requete = type("Requete", (), {"user": self.compte_anor})()
        requete.GET = QueryDict(
            f"site={self.site_fourmies.pk}&abonnements={self.abo_anor.pk}&abonnements=bad"
        )
        filtres = lire_filtres(requete)
        self.assertEqual(filtres.site, self.site_anor.pk)
        self.assertEqual(filtres.abonnements, (self.abo_anor.pk,))
        self.assertEqual(filtres.nb_filtres_actifs(), 1)
        documents = list(filtrer_documents(filtres))
        sections = grouper_documents(documents)
        self.assertEqual(sections[0]["cle"], "a_faire_circuler")
        self.assertEqual(urlparse(URL).path, "/periodiques/circulation/")
