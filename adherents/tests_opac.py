"""Accès lecteurs, gestion par les agents et personnalisation."""
from datetime import timedelta

from django.contrib.auth.hashers import check_password
from django.core import mail
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from catalogue.models import Site

from .models import AccesOpac, Adherent
from .tests import _client


@override_settings(OPAC_URL_PUBLIQUE="https://reseau.example.test")
class OpacTest(TestCase):
    def setUp(self):
        self.site = Site.objects.create(legacy_idlocation=19, libelle="Site test")
        self.lecteur = Adherent.objects.create(
            legacy_empr_id=100, identifiant_opac="lecteur-test", nom="Enfant",
            mail="lecteur@example.test", site=self.site, ancien_numero="000999",
            mailing_animations=False, portage_domicile=True,
        )
        self.agent = _client(
            (
                "adherents_lecteurs",
                "adherents_modification",
                "adherents_opac",
                "catalogue_notices",
            )
        )
        self.fiche = reverse("adherents:detail", args=[100])
        self.modification = reverse("adherents:modifier", args=[100])
        self.gestion = reverse("adherents:gerer_opac", args=[100])
        self.activation = reverse("adherents:activation")
        self.mdp = {"nouveau": "Fictif-test-347!", "confirmation": "Fictif-test-347!"}

    def test_sites_et_couleurs(self):
        url = reverse("adherents:index") + f"?site={self.site.pk}"
        self.assertContains(self.agent.get(reverse("adherents:mediatheques")), url)
        self.assertContains(self.agent.get(self.fiche), url)
        self.assertNotContains(self.agent.get(url), "lecteur-test")
        self.assertContains(self.agent.get(self.fiche), "lecteur-test")
        self.assertFalse(self.agent.get(url).context["navigation"]["orange"])
        self.assertTrue(self.agent.get("/catalogue/").context["navigation"]["orange"])
        reponse = self.agent.post(reverse("accounts:couleurs"), {"palette": "inverse", "next": url})
        self.assertEqual(reponse.url, url)
        self.assertTrue(self.agent.get(url).context["navigation"]["orange"])
        self.assertFalse(self.agent.get("/catalogue/").context["navigation"]["orange"])

    def test_droits_cumules(self):
        combinaisons = (
            ("adherents_lecteurs",),
            ("adherents_modification",),
            ("adherents_opac",),
            ("adherents_lecteurs", "adherents_opac"),
            ("adherents_lecteurs", "adherents_modification"),
            ("adherents_modification", "adherents_opac"),
        )
        for droits in combinaisons:
            with self.subTest(droits=droits):
                agent = _client(
                    droits, username="droits-" + "-".join(droits)
                )
                self.assertEqual(
                    agent.post(self.gestion, {"action": "envoyer"}).status_code,
                    403,
                )
        self.assertFalse(AccesOpac.objects.exists())
        self.assertEqual(self.agent.get(self.gestion).status_code, 405)

    def test_formulaires_opac_uniquement_dans_la_modification(self):
        reponse = self.agent.get(self.fiche)
        self.assertNotContains(reponse, "Définir le mot de passe manuellement")
        self.assertNotContains(reponse, "Envoyer un code temporaire par e-mail")
        self.assertNotContains(reponse, 'name="nouveau"')
        reponse = self.agent.get(self.modification)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Définir le mot de passe manuellement")
        self.assertContains(reponse, "Envoyer un code temporaire par e-mail")
        self.assertContains(reponse, 'name="nouveau"')

    def test_code_usage_unique(self):
        self.agent.post(self.gestion, {"action": "envoyer"})
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertEqual(message.to, [self.lecteur.mail])
        self.assertIn("https://reseau.example.test" + self.activation, message.body)
        code = message.body.split(" : ")[1].splitlines()[0]
        acces = AccesOpac.objects.get()
        self.assertNotEqual(acces.empreinte, code)
        self.assertFalse(acces.mot_de_passe)
        lecteur = Client()
        donnees = {"code": code, **self.mdp}
        self.assertEqual(lecteur.post(self.activation, donnees).status_code, 302)
        acces.refresh_from_db()
        self.assertTrue(check_password(self.mdp["nouveau"], acces.mot_de_passe))
        self.assertIsNone(acces.empreinte)
        self.assertContains(lecteur.post(self.activation, donnees), "invalide ou expiré")

    def test_expiration_et_saisie_manuelle(self):
        self.agent.post(self.gestion, {"action": "envoyer"})
        code = mail.outbox[0].body.split(" : ")[1].splitlines()[0]
        AccesOpac.objects.update(expiration=timezone.now() - timedelta(seconds=1))
        self.assertContains(Client().post(self.activation, {"code": code, **self.mdp}), "expiré")
        self.agent.post(self.gestion, {"action": "modifier", **self.mdp})
        acces = AccesOpac.objects.get()
        self.assertIsNone(acces.empreinte)
        self.assertTrue(check_password(self.mdp["nouveau"], acces.mot_de_passe))

    def test_adresse_absente_et_mot_de_passe_trop_court(self):
        Adherent.objects.update(mail="")
        self.agent.post(self.gestion, {"action": "envoyer"})
        self.assertFalse(mail.outbox)
        reponse = self.agent.post(
            self.gestion,
            {"action": "modifier", "nouveau": "abc", "confirmation": "abc"},
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Définir le mot de passe manuellement")
        self.assertFalse(AccesOpac.objects.exists())
