"""Tests de la modification locale des notices et de leur couverture."""
import tempfile
from datetime import date
from io import BytesIO
from pathlib import Path

from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase
from django.urls import reverse
from PIL import Image

from acces.utilitaires_tests import donner_acces
from accounts.models import Compte
from catalogue.couvertures import convertir_couverture_webp
from catalogue.forms import CHAMPS_MODIFIABLES_NOTICE
from catalogue.models import Notice
from catalogue.services import rechercher_notices


def _client(acces=("catalogue_notices", "catalogue_modification"), username="agent-notice"):
    compte = Compte.objects.create_user(username=username)
    compte.force_password_change = False
    compte.save()
    if acces:
        donner_acces(compte, *acces)
    client = Client()
    client.force_login(compte)
    return client


def _image_bytes(format_image="PNG", taille=(80, 120)):
    image = Image.new("RGB", taille, (40, 110, 180))
    tampon = BytesIO()
    image.save(tampon, format=format_image)
    return tampon.getvalue()


class ModificationNoticeTest(TestCase):
    def setUp(self):
        self.notice = Notice.objects.create(
            legacy_notice_id=127481,
            titre="La Forteresse du Chaudron Noir",
            code="978-2-37989-058-1",
            annee="2021",
            typdoc="a",
            resume="Un résumé existant.",
            date_parution=date(2021, 5, 1),
        )
        self.url = reverse("catalogue:notice_modifier", args=[127481])

    def _donnees(self, **extra):
        donnees = {}
        for nom in CHAMPS_MODIFIABLES_NOTICE:
            champ = Notice._meta.get_field(nom)
            valeur = getattr(self.notice, champ.attname)
            if valeur is None:
                valeur = ""
            elif hasattr(valeur, "pk"):
                valeur = str(valeur.pk)
            elif isinstance(valeur, date):
                valeur = valeur.isoformat()
            donnees[nom] = str(valeur)
        donnees.update(extra)
        return donnees

    def test_anonyme_redirige_vers_connexion(self):
        reponse = Client().get(self.url)
        self.assertEqual(reponse.status_code, 302)
        self.assertIn("/comptes/connexion/", reponse["Location"])

    def test_sans_droit_modification_acces_refuse_et_bouton_absent(self):
        client = _client(acces=("catalogue_notices",), username="lecteur-notice")
        reponse = client.get(self.url)
        self.assertEqual(reponse.status_code, 403)
        reponse = client.get("/catalogue/127481/")
        self.assertEqual(reponse.status_code, 200)
        self.assertNotContains(reponse, "Modifier la notice")
        self.assertNotContains(reponse, "/catalogue/127481/modifier/")

    def test_sans_droit_consultation_modification_refusee(self):
        client = _client(
            acces=("catalogue_modification",), username="modif-sans-notice"
        )
        self.assertEqual(client.get(self.url).status_code, 403)

    def test_bouton_modifier_et_page_préremplie(self):
        client = _client()
        reponse = client.get("/catalogue/127481/")
        self.assertContains(reponse, "Modifier la notice")
        self.assertContains(
            reponse, 'href="/catalogue/127481/modifier/?next=/catalogue/"'
        )

        reponse = client.get(self.url)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, 'enctype="multipart/form-data"')
        self.assertContains(reponse, "data-apercu-couverture")
        self.assertContains(reponse, "apercu-couverture.js")
        self.assertContains(reponse, "La Forteresse du Chaudron Noir")
        self.assertContains(reponse, "978-2-37989-058-1")
        self.assertContains(reponse, "Un résumé existant.")
        self.assertContains(reponse, 'value="2021-05-01"')
        for nom in (*CHAMPS_MODIFIABLES_NOTICE, "couverture_fichier", "supprimer_couverture"):
            with self.subTest(champ=nom):
                self.assertContains(reponse, f'name="{nom}"')

    def test_enregistrement_des_champs_et_index_fts(self):
        client = _client()
        reponse = client.post(
            self.url + "?next=/catalogue/?q=Forteresse",
            self._donnees(
                titre="Titre modifié manuellement",
                code="978-2-00000-000-0",
                resume="Nouveau résumé.",
            ),
            follow=True,
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "La notice a été mise à jour.")
        self.assertContains(reponse, "Titre modifié manuellement")
        self.assertContains(reponse, "Retour au catalogue")

        self.notice.refresh_from_db()
        self.assertEqual(self.notice.titre, "Titre modifié manuellement")
        self.assertEqual(self.notice.code, "978-2-00000-000-0")
        self.assertEqual(self.notice.resume, "Nouveau résumé.")
        self.assertTrue(self.notice.modifie_manuellement)
        self.assertIsNotNone(self.notice.modifie_le)
        self.assertIn(
            self.notice.pk,
            rechercher_notices("modifié")[0].values_list("pk", flat=True),
        )

    def test_sans_modification_message_info_et_notice_non_protegee(self):
        client = _client(username="agent-sans-changement")
        reponse = client.post(self.url, self._donnees(), follow=True)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Aucune modification à enregistrer.")
        self.notice.refresh_from_db()
        self.assertFalse(self.notice.modifie_manuellement)
        self.assertIsNone(self.notice.modifie_le)

    def test_date_invalide_renvoie_erreur_sans_enregistrer(self):
        client = _client(username="agent-date-invalide")
        reponse = client.post(
            self.url, self._donnees(date_parution="2026-99-99")
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Certaines informations sont invalides.")
        self.assertContains(reponse, "date_parution")
        self.notice.refresh_from_db()
        self.assertEqual(self.notice.titre, "La Forteresse du Chaudron Noir")

    def test_url_de_couverture_invalide_refusee(self):
        client = _client(username="agent-url-invalide")
        reponse = client.post(
            self.url, self._donnees(couverture_url="ftp://exemple.test/image.jpg")
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "http:// ou https://")
        self.notice.refresh_from_db()
        self.assertEqual(self.notice.couverture_url, "")

    def test_couverture_url_remplace_le_fichier_local(self):
        with tempfile.TemporaryDirectory() as media_root, self.settings(
            MEDIA_ROOT=media_root
        ):
            self.notice.couverture.save(
                "ancienne.png", ContentFile(_image_bytes()), save=True
            )
            ancien = self.notice.couverture.name
            client = _client(username="agent-couverture-url")
            with self.captureOnCommitCallbacks(execute=True):
                reponse = client.post(
                    self.url,
                    self._donnees(
                        couverture_url="https://exemple.test/nouvelle.webp"
                    ),
                )
            self.assertEqual(reponse.status_code, 302)
            self.notice.refresh_from_db()
            self.assertFalse(self.notice.couverture)
            self.assertEqual(
                self.notice.couverture_url,
                "https://exemple.test/nouvelle.webp",
            )
            self.assertFalse((Path(media_root) / ancien).exists())

    def test_fichier_envoye_converti_en_webp_et_remplace_url(self):
        with tempfile.TemporaryDirectory() as media_root, self.settings(
            MEDIA_ROOT=media_root
        ):
            self.notice.couverture_url = "https://exemple.test/ancienne.jpg"
            self.notice.save(update_fields=["couverture_url"])
            client = _client(username="agent-couverture-fichier")
            fichier = SimpleUploadedFile(
                "couverture.png",
                _image_bytes("PNG", (900, 1500)),
                content_type="image/png",
            )
            with self.captureOnCommitCallbacks(execute=True):
                reponse = client.post(
                    self.url,
                    self._donnees(
                        couverture_url="",
                        couverture_fichier=fichier,
                    ),
                )
            self.assertEqual(reponse.status_code, 302)
            self.notice.refresh_from_db()
            self.assertEqual(self.notice.couverture_url, "")
            self.assertTrue(
                self.notice.couverture.name.startswith("catalogue/couvertures/")
            )
            self.assertTrue(self.notice.couverture.name.endswith(".webp"))
            chemin = Path(media_root) / self.notice.couverture.name
            self.assertTrue(chemin.is_file())
            with Image.open(chemin) as image:
                self.assertEqual(image.format, "WEBP")
                self.assertLessEqual(max(image.size), 1200)
            self.assertTrue(self.notice.modifie_manuellement)

    def test_fichier_invalide_refuse(self):
        client = _client(username="agent-fichier-invalide")
        fichier = SimpleUploadedFile("notes.txt", b"pas une image")
        reponse = client.post(
            self.url,
            self._donnees(couverture_url="", couverture_fichier=fichier),
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "image valide")
        self.notice.refresh_from_db()
        self.assertFalse(self.notice.couverture)

    def test_supprimer_couverture_efface_fichier_et_url(self):
        with tempfile.TemporaryDirectory() as media_root, self.settings(
            MEDIA_ROOT=media_root
        ):
            self.notice.couverture.save(
                "ancienne.png", ContentFile(_image_bytes()), save=True
            )
            ancien = self.notice.couverture.name
            self.notice.couverture_url = "https://exemple.test/ancienne.jpg"
            self.notice.save(update_fields=["couverture_url"])
            client = _client(username="agent-supprimer-couverture")
            with self.captureOnCommitCallbacks(execute=True):
                reponse = client.post(
                    self.url,
                    self._donnees(
                        couverture_url="https://exemple.test/ancienne.jpg",
                        supprimer_couverture="on",
                    ),
                )
            self.assertEqual(reponse.status_code, 302)
            self.notice.refresh_from_db()
            self.assertFalse(self.notice.couverture)
            self.assertEqual(self.notice.couverture_url, "")
            self.assertFalse((Path(media_root) / ancien).exists())

    def test_fichier_et_suppression_simultanes_refuses(self):
        with tempfile.TemporaryDirectory() as media_root, self.settings(
            MEDIA_ROOT=media_root
        ):
            client = _client(username="agent-conflit-couverture")
            reponse = client.post(
                self.url,
                self._donnees(
                    couverture_url="",
                    couverture_fichier=SimpleUploadedFile(
                        "c.png", _image_bytes(), content_type="image/png"
                    ),
                    supprimer_couverture="on",
                ),
            )
            self.assertEqual(reponse.status_code, 200)
            self.assertContains(reponse, "Impossible de supprimer")
            self.notice.refresh_from_db()
            self.assertFalse(self.notice.couverture)

    def test_conversion_webp_optimisation_retaille_et_poids(self):
        image = Image.new("RGB", (1800, 2400), (20, 80, 140))
        tampon = BytesIO()
        image.save(tampon, format="PNG")
        source = SimpleUploadedFile("grande.png", tampon.getvalue())
        nom, contenu = convertir_couverture_webp(source, 999)
        self.assertTrue(nom.endswith(".webp"))
        self.assertTrue(nom.startswith("catalogue/couvertures/999-"))
        donnees = contenu.read()
        self.assertLessEqual(len(donnees), 300 * 1024)
        with Image.open(BytesIO(donnees)) as convertie:
            self.assertEqual(convertie.format, "WEBP")
            self.assertLessEqual(max(convertie.size), 1200)

    def test_sans_js_la_page_reste_utilisable(self):
        client = _client(username="agent-sans-js")
        reponse = client.get(self.url)
        self.assertContains(reponse, "Enregistrer les modifications")
        self.assertContains(reponse, "data-apercu-image")
        self.assertContains(reponse, "Pas de couverture")

    def test_retour_refuse_une_url_externe(self):
        client = _client(username="agent-retour")
        reponse = client.post(
            self.url + "?next=https://evil.example/",
            self._donnees(titre="Titre retour"),
            follow=False,
        )
        self.assertEqual(reponse.status_code, 302)
        self.assertEqual(reponse["Location"], "/catalogue/127481/?next=%2Fcatalogue%2F")
