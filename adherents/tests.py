"""Tests des adhérents : modèles, vues, droits, navigation et admin."""
from datetime import date, timedelta

from django.db import connection
from django.test import Client, TestCase
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from acces import registre
from acces.utilitaires_tests import donner_acces
from accounts.models import Compte
from catalogue.models import Exemplaire, Notice, Site
from prets.models import Pret, PretArchive

from .forms import ModifierAdherentForm
from .models import (
    Adherent,
    AdhesionGroupe,
    CategorieAdherent,
    CodeStatAdherent,
    GroupeAdherent,
    StatutAdherent,
)
from .services import rechercher_carte


def _client(acces=("adherents_lecteurs",), username="agent-adherents", **extra):
    compte = Compte.objects.create_user(username=username, **extra)
    compte.force_password_change = False
    compte.save()
    if acces:
        donner_acces(compte, *acces)
    client = Client()
    client.force_login(compte)
    return client


class AdherentsVuesTest(TestCase):
    def setUp(self):
        self.site_a = Site.objects.create(legacy_idlocation=1, libelle="Site A")
        self.site_b = Site.objects.create(legacy_idlocation=2, libelle="Site B")
        self.categorie_adulte = CategorieAdherent.objects.create(
            legacy_id_categ_empr=1, libelle="Adulte"
        )
        self.categorie_enfant = CategorieAdherent.objects.create(
            legacy_id_categ_empr=2, libelle="Enfant"
        )
        self.statut_actif = StatutAdherent.objects.create(
            legacy_idstatut=1, libelle="Actif", allow_loan=True
        )
        self.statut_interdit = StatutAdherent.objects.create(
            legacy_idstatut=2, libelle="Interdit", allow_loan=False
        )
        self.code_stat = CodeStatAdherent.objects.create(
            legacy_idcode=2, libelle="Commune"
        )
        self.groupe = GroupeAdherent.objects.create(
            legacy_id_groupe=3, libelle="Famille A"
        )
        self.marie = Adherent.objects.create(
            legacy_empr_id=10,
            code_barres="CB0001",
            nom="Dupont",
            prenom="Marie",
            adresse1="12 rue des Lilas",
            code_postal="59100",
            ville="Roubaix",
            mail="marie.dupont@example.test",
            tel1="0611223344",
            annee_naissance=1985,
            profession="Enseignante",
            categorie=self.categorie_adulte,
            statut=self.statut_actif,
            code_stat=self.code_stat,
            site=self.site_a,
            date_adhesion=date(2024, 1, 15),
            date_expiration=date(2026, 1, 15),
            total_prets=12,
            dernier_pret=date(2025, 6, 1),
        )
        AdhesionGroupe.objects.create(adherent=self.marie, groupe=self.groupe)
        self.paul = Adherent.objects.create(
            legacy_empr_id=11,
            code_barres="CB0002",
            nom="Martin",
            prenom="Paul",
            categorie=self.categorie_enfant,
            statut=self.statut_interdit,
            site=self.site_b,
            date_adhesion=date(2023, 9, 1),
        )
        self.alice = Adherent.objects.create(
            legacy_empr_id=12,
            code_barres="CB0003",
            nom="Bernard",
            prenom="Alice",
            categorie=self.categorie_adulte,
            statut=self.statut_actif,
            site=self.site_a,
            date_expiration=date(2027, 1, 1),
        )
        self.client_autorise = _client()

    def _empr_ids(self, reponse):
        return [adherent.legacy_empr_id for adherent in reponse.context["page"].object_list]

    def test_page_declaree_dans_le_registre(self):
        self.assertEqual(
            registre.page_pour_vue("adherents:index").cle, "adherents_lecteurs"
        )
        self.assertEqual(
            registre.page_pour_vue("adherents:detail").cle, "adherents_lecteurs"
        )
        self.assertEqual(
            registre.page_pour_vue("adherents:modifier").cle,
            "adherents_modification",
        )

    def test_anonyme_redirige_vers_la_connexion(self):
        for url in ("/adherents/", "/adherents/10/", "/adherents/10/modifier/"):
            with self.subTest(url=url):
                reponse = Client().get(url)
                self.assertEqual(reponse.status_code, 302)
                self.assertIn("/comptes/connexion/", reponse["Location"])

    def test_sans_permission_refuse(self):
        client = _client(acces=(), username="sans-droit")
        self.assertEqual(client.get("/adherents/").status_code, 403)
        self.assertEqual(client.get("/adherents/10/").status_code, 403)
        self.assertEqual(
            client.get("/adherents/10/modifier/").status_code, 403
        )

    def test_sans_critere_liste_masquee_et_sans_requete_adherents(self):
        with CaptureQueriesContext(connection) as requetes:
            reponse = self.client_autorise.get("/adherents/")
        self.assertEqual(reponse.status_code, 200)
        self.assertIsNone(reponse.context["page"])
        self.assertFalse(reponse.context["recherche_effectuee"])
        self.assertContains(reponse, "Commencez par une recherche")
        self.assertNotContains(reponse, "CB0001")
        self.assertNotContains(reponse, "Voir la fiche")
        self.assertNotContains(reponse, "Liste des adhérents")
        self.assertNotContains(reponse, "Filtrer et trier")
        sqls = " ".join(requete["sql"].lower() for requete in requetes.captured_queries)
        for table in (
            "adherents_adherent",
            "adherents_categorieadherent",
            "adherents_statutadherent",
        ):
            self.assertNotIn(f'from "{table}"', sqls)
        self.assertContains(reponse, "Localisation")
        self.assertContains(reponse, "Toutes les localisations")

    def test_localisation_par_defaut_superadmin_et_select(self):
        root = _client(
            acces=(),
            username="root-localisation",
            is_staff=True,
            is_superuser=True,
        )
        reponse = root.get("/adherents/")
        self.assertEqual(reponse.status_code, 200)
        self.assertIsNone(reponse.context["filtres"]["site"])
        self.assertIsNone(reponse.context["site_defaut"])
        self.assertIsNone(reponse.context["page"])
        self.assertContains(
            reponse, '<option value="" selected>Toutes les localisations</option>'
        )
        self.assertContains(reponse, "Site A")
        self.assertContains(reponse, "Site B")

    def test_localisation_par_defaut_compte_lie(self):
        client = _client(site=self.site_a, username="agent-site-a")
        reponse = client.get("/adherents/")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.context["filtres"]["site"], self.site_a.pk)
        self.assertEqual(reponse.context["site_defaut"], self.site_a)
        self.assertIsNone(reponse.context["page"])
        self.assertContains(
            reponse,
            f'<option value="{self.site_a.pk}" selected>Site A</option>',
        )
        self.assertContains(reponse, "Par défaut : Site A")

    def test_compte_lie_choisit_autre_localisation_ou_toutes(self):
        client = _client(site=self.site_a, username="agent-site-a-choix")
        self.assertEqual(
            self._empr_ids(client.get("/adherents/", {"q": "CB"})), [12, 10]
        )
        self.assertEqual(
            self._empr_ids(
                client.get(
                    "/adherents/", {"q": "CB", "site": self.site_b.pk}
                )
            ),
            [11],
        )
        self.assertEqual(
            self._empr_ids(
                client.get("/adherents/", {"q": "CB", "site": ""})
            ),
            [12, 10, 11],
        )
        reponse = client.get("/adherents/", {"site": self.site_b.pk})
        self.assertEqual(self._empr_ids(reponse), [11])
        self.assertTrue(reponse.context["recherche_effectuee"])

    def test_liste_sans_coordonnees_personnelles(self):
        reponse = self.client_autorise.get("/adherents/", {"q": "Dupont"})
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Dupont")
        self.assertContains(reponse, "CB0001")
        self.assertContains(reponse, "Adulte")
        self.assertContains(reponse, "Site A")
        self.assertContains(reponse, "15/01/2026")
        self.assertContains(reponse, "Prêts en cours")
        self.assertNotContains(reponse, "Voir la fiche")
        self.assertContains(reponse, 'href="/adherents/10/?next=', count=2)
        for donnee in (
            "marie.dupont@example.test",
            "0611223344",
            "12 rue des Lilas",
            "Roubaix",
            "Enseignante",
            "1985",
        ):
            self.assertNotContains(reponse, donnee)

    def test_liste_liens_directs_categories_et_prets(self):
        reponse = self.client_autorise.get("/adherents/", {"q": "CB"})
        self.assertNotContains(reponse, "Voir la fiche")
        self.assertNotContains(reponse, '<th scope="col">Fiche</th>')
        self.assertContains(reponse, '<th scope="col">Prêts en cours</th>')
        self.assertNotContains(reponse, "module de prêts à venir")
        self.assertContains(reponse, "prêts non consultables")
        self.assertNotContains(reponse, 'href="/prets/adherents/')
        self.assertContains(reponse, 'data-categorie="adulte"', count=2)
        self.assertContains(reponse, 'data-categorie="enfant"', count=1)
        self.assertContains(reponse, 'href="/adherents/10/?next=', count=2)
        self.assertContains(
            reponse, "— voir la fiche de Marie Dupont"
        )

    def _creer_prets(self):
        notice = Notice.objects.create(
            legacy_notice_id=901, titre="Le livre"
        )
        self.notice_prets = notice
        self.exemplaire_retard = Exemplaire.objects.create(
            legacy_expl_id=901,
            code_barres="E901",
            notice=notice,
            cote="A1",
        )
        self.exemplaire_futur = Exemplaire.objects.create(
            legacy_expl_id=902,
            code_barres="E902",
            notice=notice,
            cote="A2",
        )
        Pret.objects.create(
            legacy_idexpl=901,
            legacy_idempr=10,
            adherent=self.marie,
            exemplaire=self.exemplaire_retard,
            date_retour_prevue=timezone.localdate() - timedelta(days=2),
        )
        Pret.objects.create(
            legacy_idexpl=902,
            legacy_idempr=10,
            adherent=self.marie,
            exemplaire=self.exemplaire_futur,
            date_retour_prevue=timezone.localdate() + timedelta(days=5),
        )

    def test_liste_compteur_prets_avec_droit(self):
        self._creer_prets()
        client = _client(
            acces=("adherents_lecteurs", "prets_consultation"),
            username="agent-adherents-prets",
        )
        reponse = client.get("/adherents/", {"q": "Dupont"})
        self.assertEqual(self._empr_ids(reponse), [10])
        marie = reponse.context["page"].object_list[0]
        self.assertEqual(marie.nb_prets_en_cours, 2)
        self.assertEqual(marie.nb_retards, 1)
        self.assertContains(reponse, 'href="/prets/adherents/10/"')
        self.assertContains(reponse, "1 en retard")
        self.assertContains(reponse, "prêts en cours")
        self.assertNotContains(reponse, "prêts non consultables")

    def test_liste_sans_droit_prets_affiche_masque(self):
        self._creer_prets()
        reponse = self.client_autorise.get("/adherents/", {"q": "Dupont"})
        self.assertContains(reponse, "prêts non consultables")
        self.assertNotContains(reponse, 'href="/prets/adherents/10/"')

    def test_fiche_masque_les_prets_sans_droit_et_ne_les_interroge_pas(self):
        self._creer_prets()
        with CaptureQueriesContext(connection) as requetes:
            reponse = self.client_autorise.get("/adherents/10/")
        self.assertEqual(reponse.status_code, 200)
        self.assertNotContains(reponse, 'id="prets-titre"')
        self.assertNotContains(reponse, "/prets/adherents/10/")
        self.assertFalse(
            any("prets_pret" in requete["sql"].lower() for requete in requetes)
        )

    def test_fiche_affiche_encours_et_historique_avec_droit_prets(self):
        self._creer_prets()
        maintenant = timezone.now()
        for numero in range(1, 7):
            PretArchive.objects.create(
                legacy_arc_id=700 + numero,
                date_debut=maintenant - timedelta(days=30 - numero),
                date_fin=maintenant - timedelta(days=25 - numero),
                legacy_idempr=10,
                legacy_idexpl=901,
                legacy_idnotice=901,
                adherent=self.marie,
                notice=self.notice_prets,
            )
        client = _client(
            acces=("adherents_lecteurs", "prets_consultation"),
            username="agent-adherents-prets",
        )
        reponse = client.get("/adherents/10/")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.context["nb_prets_en_cours"], 2)
        self.assertEqual(reponse.context["nb_retards_en_cours"], 1)
        self.assertEqual(reponse.context["nb_historique"], 6)
        self.assertEqual(len(reponse.context["derniers_prets"]), 5)
        self.assertContains(reponse, 'id="prets-titre"')
        self.assertContains(reponse, "En retard de 2 jours")
        self.assertContains(reponse, "Le livre")
        self.assertContains(reponse, 'href="/prets/adherents/10/"')
        self.assertContains(reponse, 'href="/prets/adherents/10/historique/"')
        self.assertContains(reponse, "Voir tout l’historique")
        self.assertContains(reponse, "6 prêts archivés")
        self.assertContains(
            reponse, "Les cinq prêts archivés les plus récents."
        )

    def test_fiche_sans_legende_code_couleur_retards(self):
        self._creer_prets()
        client = _client(
            acces=("adherents_lecteurs", "prets_consultation"),
            username="agent-adherents-sans-legende",
        )
        reponse = client.get("/adherents/10/")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "En retard de 2 jours")
        self.assertContains(reponse, 'data-couleur="jaune"')
        self.assertNotContains(reponse, "Code couleur des retards")
        self.assertNotContains(reponse, "niveau 1")

    def test_fiche_historique_affiche_cote_localisation_et_duree(self):
        self._creer_prets()
        maintenant = timezone.now()
        exemplaire_archive = Exemplaire.objects.create(
            legacy_expl_id=903,
            code_barres="E903",
            notice=self.notice_prets,
            cote="ARCH-7",
            site=self.site_b,
        )
        PretArchive.objects.create(
            legacy_arc_id=801,
            date_debut=maintenant - timedelta(days=10),
            date_fin=maintenant - timedelta(days=3),
            legacy_idempr=10,
            legacy_idexpl=903,
            legacy_idnotice=901,
            adherent=self.marie,
            notice=self.notice_prets,
            exemplaire=exemplaire_archive,
            nb_prolongations=2,
        )
        client = _client(
            acces=("adherents_lecteurs", "prets_consultation"),
            username="agent-adherents-historique",
        )
        reponse = client.get("/adherents/10/")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "ARCH-7")
        self.assertContains(reponse, "Site B")
        self.assertContains(reponse, "E903")
        self.assertContains(reponse, "7 jours")
        self.assertContains(reponse, "2 prolongations")
        self.assertContains(reponse, "Cote et localisation de l’exemplaire emprunté")

    def test_couleurs_categories_collectivite_hebergement_et_autre(self):
        categories = (
            ("Collectivité", "collectivite"),
            ("Hébergement", "hebergement"),
            ("Autre catégorie", "autre"),
        )
        for index, (libelle, variante) in enumerate(categories):
            categorie = CategorieAdherent.objects.create(
                legacy_id_categ_empr=30 + index, libelle=libelle
            )
            Adherent.objects.create(
                legacy_empr_id=300 + index,
                nom="Zcategorie",
                prenom=variante,
                categorie=categorie,
                site=self.site_a,
            )
        reponse = self.client_autorise.get(
            "/adherents/", {"q": "Zcategorie"}
        )
        self.assertContains(reponse, 'data-categorie="collectivite"', count=1)
        self.assertContains(reponse, 'data-categorie="hebergement"', count=1)
        self.assertContains(reponse, 'data-categorie="autre"', count=1)

    def test_recherche_par_nom_prenom_ou_code_barres(self):
        cas = {
            "Dupont": [10],
            "Marie Dupont": [10],
            "CB0002": [11],
            "martin": [11],
            "Alice Bernard": [12],
        }
        for q, attendus in cas.items():
            with self.subTest(q=q):
                reponse = self.client_autorise.get("/adherents/", {"q": q})
                self.assertEqual(self._empr_ids(reponse), attendus)

    def test_recherche_sans_resultat(self):
        reponse = self.client_autorise.get("/adherents/", {"q": "Introuvable"})
        self.assertEqual(self._empr_ids(reponse), [])
        self.assertContains(reponse, "Aucun adhérent ne correspond à ces critères")

    def test_filtres(self):
        reponse = self.client_autorise.get(
            "/adherents/", {"categorie": self.categorie_enfant.pk}
        )
        self.assertEqual(self._empr_ids(reponse), [11])
        reponse = self.client_autorise.get(
            "/adherents/", {"site": self.site_a.pk}
        )
        self.assertEqual(self._empr_ids(reponse), [12, 10])
        reponse = self.client_autorise.get(
            "/adherents/", {"statut": self.statut_interdit.pk}
        )
        self.assertEqual(self._empr_ids(reponse), [11])
        reponse = self.client_autorise.get(
            "/adherents/",
            {"categorie": self.categorie_enfant.pk, "site": self.site_a.pk},
        )
        self.assertEqual(self._empr_ids(reponse), [])

    def test_filtre_invalide_ignore(self):
        reponse = self.client_autorise.get(
            "/adherents/",
            {
                "q": "CB",
                "categorie": "99999",
                "site": "x",
                "statut": "",
            },
        )
        self.assertEqual(self._empr_ids(reponse), [12, 10, 11])

    def test_budgets_sql_apres_rendu(self):
        client = _client(("adherents_lecteurs", "adherents_modification"), "budgets")
        self.site_a.libelle = ""
        self.site_a.save(update_fields=["libelle"])
        Adherent.objects.bulk_create([
            Adherent(
                legacy_empr_id=100 + i, nom="Dupont", site=self.site_a,
                categorie=self.categorie_adulte, statut=self.statut_actif,
            )
            for i in range(20)
        ])
        for url, budget in (
            ("/adherents/?q=Marie", 5),
            ("/adherents/?q=Dupont", 5),
            ("/adherents/suggestions/?q=Dupont", 1),
            ("/adherents/suggestions/?q=D&site=1&categorie=1&statut=1", 0),
            ("/adherents/suggestions/?q=Dupont&site=1&categorie=1&statut=1", 2),
            ("/adherents/10/", 2),
            ("/adherents/10/modifier/", 5),
        ):
            with self.subTest(url=url), CaptureQueriesContext(connection) as capture:
                reponse = client.get(url)
                self.assertEqual(reponse.status_code, 200)
                sql = [
                    r["sql"] for r in capture.captured_queries
                    if 'FROM "adherents_' in r["sql"] or 'FROM "catalogue_site"' in r["sql"]
                ]
                self.assertEqual(len(sql), budget)
                if "?q=" in url:
                    for champ in ("mail", "message", "date_naissance", "identifiant_opac"):
                        self.assertNotIn(f'"{champ}"', " ".join(sql))

    def test_carte_exacte_doublons_et_localisation(self):
        self.assertEqual(list(rechercher_carte("CB0001")), [self.marie])
        self.assertFalse(rechercher_carte("CB00").exists())
        Adherent.objects.filter(pk__in=[self.marie.pk, self.paul.pk]).update(code_barres="0001")
        self.assertCountEqual(rechercher_carte("0001"), [self.marie, self.paul])
        self.assertEqual(list(rechercher_carte("0001", site_id=self.site_a.pk)), [self.marie])
        with self.assertNumQueries(0):
            self.assertFalse(rechercher_carte(" ").exists())

    def test_tri(self):
        reponse = self.client_autorise.get("/adherents/", {"q": "CB"})
        self.assertEqual(self._empr_ids(reponse), [12, 10, 11])
        reponse = self.client_autorise.get(
            "/adherents/", {"q": "CB", "tri": "code"}
        )
        self.assertEqual(self._empr_ids(reponse), [10, 11, 12])
        reponse = self.client_autorise.get(
            "/adherents/", {"q": "CB", "tri": "expiration"}
        )
        self.assertEqual(self._empr_ids(reponse), [10, 12, 11])
        reponse = self.client_autorise.get(
            "/adherents/", {"q": "CB", "tri": "invalide"}
        )
        self.assertEqual(self._empr_ids(reponse), [12, 10, 11])

    def test_pagination(self):
        for index in range(22):
            Adherent.objects.create(
                legacy_empr_id=100 + index,
                code_barres=f"CBX{index:02d}",
                nom=f"Zz{index:02d}",
                prenom="Test",
            )
        reponse = self.client_autorise.get("/adherents/", {"q": "CB"})
        self.assertEqual(len(reponse.context["page"].object_list), 20)
        self.assertEqual(reponse.context["page"].paginator.count, 25)
        reponse = self.client_autorise.get(
            "/adherents/", {"q": "CB", "page": 2}
        )
        self.assertEqual(len(reponse.context["page"].object_list), 5)
        self.assertContains(reponse, 'aria-current="page"')

    def test_fiche_sans_formulaire_opac_et_lien_modifier(self):
        client_opac = _client(
            ("adherents_lecteurs", "adherents_opac"),
            username="agent-opac-fiche",
        )
        reponse = client_opac.get("/adherents/10/")
        self.assertEqual(reponse.status_code, 200)
        self.assertNotContains(reponse, "Définir le mot de passe manuellement")
        self.assertNotContains(reponse, "Envoyer un code temporaire par e-mail")
        self.assertNotContains(reponse, 'name="nouveau"')
        self.assertNotContains(reponse, "Modifier la fiche")

        client_modif = _client(
            ("adherents_lecteurs", "adherents_modification"),
            username="agent-modif-fiche",
        )
        reponse = client_modif.get("/adherents/10/")
        self.assertContains(reponse, "Modifier la fiche")
        self.assertContains(reponse, 'href="/adherents/10/modifier/?next=')

    def test_modification_droits(self):
        url = "/adherents/10/modifier/"
        for acces in (
            ("adherents_lecteurs",),
            ("adherents_modification",),
            ("adherents_opac",),
        ):
            with self.subTest(acces=acces):
                client = _client(
                    acces=acces, username="modif-" + "-".join(acces)
                )
                self.assertEqual(client.get(url).status_code, 403)
                self.assertEqual(client.post(url, {}).status_code, 403)
        client = _client(
            acces=("adherents_lecteurs", "adherents_modification"),
            username="modif-autorise",
        )
        self.assertEqual(client.get(url).status_code, 200)

    def test_formulaire_modification_champs_et_opac(self):
        self.marie.identifiant_opac = "mdupont"
        self.marie.save(update_fields=["identifiant_opac"])
        client = _client(
            (
                "adherents_lecteurs",
                "adherents_modification",
                "adherents_opac",
            ),
            username="agent-modif-form",
        )
        reponse = client.get("/adherents/10/modifier/")
        self.assertEqual(reponse.status_code, 200)
        for champ in (
            "nom",
            "prenom",
            "code_barres",
            "adresse1",
            "mail",
            "categorie",
            "site",
            "message",
        ):
            self.assertContains(reponse, f'name="{champ}"')
        self.assertContains(reponse, "Enregistrer les modifications")
        self.assertContains(reponse, "Définir le mot de passe manuellement")
        self.assertContains(reponse, "Envoyer un code temporaire par e-mail")

        client_sans_opac = _client(
            ("adherents_lecteurs", "adherents_modification"),
            username="agent-modif-sans-opac",
        )
        reponse = client_sans_opac.get("/adherents/10/modifier/")
        self.assertEqual(reponse.status_code, 200)
        self.assertNotContains(reponse, "Définir le mot de passe manuellement")
        self.assertNotContains(reponse, "Envoyer un code temporaire par e-mail")

    def _donnees_modification(self, **extra):
        donnees = {
            "nom": "Durand",
            "prenom": "Marie",
            "code_barres": "CB0099",
            "ancien_numero": "OLD10",
            "date_naissance": "1985-05-12",
            "lieu_naissance": "Roubaix",
            "departement_naissance": "Nord",
            "annee_naissance": "1985",
            "adresse1": "1 rue Neuve",
            "adresse2": "Appartement 2",
            "code_postal": "59100",
            "ville": "Roubaix",
            "pays": "France",
            "mail": "marie.durand@example.test",
            "tel1": "0600000000",
            "tel2": "",
            "profession": "Libraire",
            "categorie": self.categorie_adulte.pk,
            "statut": self.statut_actif.pk,
            "code_stat": self.code_stat.pk,
            "site": self.site_a.pk,
            "date_adhesion": "2024-02-01",
            "date_expiration": "2027-02-01",
            "date_fin_blocage": "",
            "langue": "fr",
            "sms_actif": "true",
            "mailing_animations": "false",
            "portage_domicile": "unknown",
            "message": "Nouveau message",
        }
        donnees.update(extra)
        return donnees

    def test_modification_enregistre_les_informations(self):
        client = _client(
            ("adherents_lecteurs", "adherents_modification"),
            username="agent-modif-save",
        )
        reponse = client.post(
            "/adherents/10/modifier/?next=/adherents/?q=Dupont",
            self._donnees_modification(
                nom="Durand", mail="marie.durand@example.test", sms_actif="true"
            ),
            follow=True,
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "La fiche de l’adhérent a été mise à jour.")
        self.assertContains(reponse, "Durand")
        self.marie.refresh_from_db()
        self.assertEqual(self.marie.nom, "Durand")
        self.assertEqual(self.marie.prenom, "Marie")
        self.assertEqual(self.marie.code_barres, "CB0099")
        self.assertEqual(self.marie.mail, "marie.durand@example.test")
        self.assertEqual(self.marie.adresse1, "1 rue Neuve")
        self.assertEqual(self.marie.ville, "Roubaix")
        self.assertEqual(self.marie.date_naissance, date(1985, 5, 12))
        self.assertEqual(self.marie.date_adhesion, date(2024, 2, 1))
        self.assertEqual(self.marie.date_expiration, date(2027, 2, 1))
        self.assertTrue(self.marie.sms_actif)
        self.assertFalse(self.marie.mailing_animations)
        self.assertIsNone(self.marie.portage_domicile)
        self.assertEqual(self.marie.message, "Nouveau message")
        self.assertEqual(self.marie.date_modification, timezone.localdate())

    def test_modification_partielle_et_sans_changement(self):
        initial = ModifierAdherentForm(self._donnees_modification(), instance=self.marie)
        self.assertTrue(initial.is_valid(), initial.errors)
        initial.save()
        ancienne_date = date(2020, 1, 1)
        Adherent.objects.filter(pk=self.marie.pk).update(date_modification=ancienne_date)
        self.marie.refresh_from_db()
        identique = ModifierAdherentForm(self._donnees_modification(), instance=self.marie)
        self.assertTrue(identique.is_valid(), identique.errors)
        with self.assertNumQueries(0):
            identique.save()
        self.assertEqual(self.marie.date_modification, ancienne_date)
        modif = ModifierAdherentForm(
            self._donnees_modification(tel1="0102030405"), instance=self.marie
        )
        self.assertTrue(modif.is_valid(), modif.errors)
        # Un autre agent intervient entre la lecture et l'écriture.
        Adherent.objects.filter(pk=self.marie.pk).update(message="Autre agent", total_prets=15)
        with self.assertNumQueries(1):
            modif.save()
        self.marie.refresh_from_db()
        self.assertEqual(self.marie.tel1, "0102030405")
        self.assertEqual(self.marie.total_prets, 15)
        self.assertEqual(self.marie.message, "Autre agent")
        self.assertEqual(self.marie.date_modification, timezone.localdate())

    def test_modification_invalide_affiche_les_erreurs(self):
        client = _client(
            ("adherents_lecteurs", "adherents_modification"),
            username="agent-modif-erreur",
        )
        reponse = client.post(
            "/adherents/10/modifier/",
            self._donnees_modification(date_naissance="invalide"),
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Certaines informations sont invalides")
        self.assertContains(reponse, 'href="#id_date_naissance"')
        self.marie.refresh_from_db()
        self.assertEqual(self.marie.nom, "Dupont")

    def test_modification_retour_next_externe_ignore(self):
        client = _client(
            ("adherents_lecteurs", "adherents_modification"),
            username="agent-modif-next",
        )
        reponse = client.post(
            "/adherents/10/modifier/",
            self._donnees_modification(next="https://exemple.invalid/piege"),
        )
        self.assertEqual(reponse.status_code, 302)
        self.assertNotIn("exemple.invalid", reponse["Location"])

    def test_message_unique_entre_identite_et_rubriques(self):
        self.marie.message = "Vérifier <carte>\nau retour"
        self.marie.save(update_fields=["message"])
        reponse = self.client_autorise.get("/adherents/10/")
        texte = "Vérifier &lt;carte&gt;\nau retour"
        self.assertContains(reponse, texte, count=1)
        html = reponse.content.decode()
        self.assertLess(html.index('id="adherent-titre"'), html.index(texte))
        for rubrique in ("adhesion-titre", "coordonnees-titre"):
            self.assertLess(html.index(texte), html.index(f'id="{rubrique}"'))

    def test_aucun_bandeau_si_message_vide(self):
        for message in ("", "  \n "):
            with self.subTest(message=message):
                self.marie.message = message
                self.marie.save(update_fields=["message"])
                reponse = self.client_autorise.get("/adherents/10/")
                self.assertNotContains(reponse, 'id="message-adherent-titre"')

    def test_fiche_affiche_coordonnees_et_adhesion(self):
        reponse = self.client_autorise.get("/adherents/10/")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Marie Dupont")
        self.assertContains(reponse, "marie.dupont@example.test")
        self.assertContains(reponse, "0611223344")
        self.assertContains(reponse, "12 rue des Lilas")
        self.assertContains(reponse, "59100 Roubaix")
        self.assertContains(reponse, "Famille A")
        self.assertContains(reponse, "Adulte")
        self.assertContains(reponse, "Actif")
        self.assertContains(reponse, "15/01/2024")
        self.assertContains(reponse, "15/01/2026")
        self.assertContains(reponse, "Données personnelles")
        self.assertEqual(reponse.context["retour_url"], "/adherents/")

    def test_fiche_retour_next_sur(self):
        reponse = self.client_autorise.get(
            "/adherents/10/", {"next": "/adherents/?q=Dupont&tri=nom"}
        )
        self.assertEqual(
            reponse.context["retour_url"], "/adherents/?q=Dupont&tri=nom"
        )
        reponse = self.client_autorise.get(
            "/adherents/10/", {"next": "https://exemple.invalid/piege"}
        )
        self.assertEqual(reponse.context["retour_url"], "/adherents/")

    def test_fiche_inconnue(self):
        self.assertEqual(self.client_autorise.get("/adherents/999/").status_code, 404)

    def test_navigation_et_acces_depuis_l_accueil(self):
        accueil = self.client_autorise.get("/")
        modules = accueil.context["navigation"]["modules"]
        self.assertEqual(
            [module["label"] for module in modules],
            ["Accueil", "Circulation"],
        )
        self.assertContains(accueil, "Consulter les adhérents")
        self.assertContains(accueil, 'href="/adherents/"')
        self.assertNotContains(accueil, "Votre compte n'a pas encore accès")

        reponse = self.client_autorise.get("/adherents/")
        navigation = reponse.context["navigation"]
        self.assertEqual(navigation["module_actif"], "circulation")
        groupe = navigation["sidebar_groupes"][0]
        self.assertEqual(groupe["titre"], "Prêt")
        self.assertTrue(groupe["liens"][0]["actif"])
        self.assertEqual(groupe["liens"][0]["label"], "Recherche emprunteur")

        reponse = self.client_autorise.get("/adherents/10/")
        navigation = reponse.context["navigation"]
        self.assertEqual(navigation["module_actif"], "circulation")
        self.assertTrue(navigation["sidebar_groupes"][0]["liens"][0]["actif"])

    def test_sans_droit_module_et_carte_masques(self):
        client = _client(acces=(), username="sans-droit-accueil")
        accueil = client.get("/")
        self.assertEqual(
            [module["label"] for module in accueil.context["navigation"]["modules"]],
            ["Accueil"],
        )
        self.assertNotContains(accueil, "Consulter les adhérents")
        self.assertNotContains(accueil, 'href="/adherents/"')

    def test_modele_str_et_repli(self):
        self.assertEqual(str(self.marie), "Marie Dupont")
        self.assertEqual(self.marie.nom_complet, "Marie Dupont")
        anonyme = Adherent.objects.create(
            legacy_empr_id=99, code_barres="CB9999"
        )
        self.assertEqual(str(anonyme), "CB9999")
        self.assertEqual(anonyme.nom_complet, "CB9999")

    def test_admin_en_lecture_seule(self):
        root = _client(
            acces=(),
            username="root-adherents",
            is_staff=True,
            is_superuser=True,
        )
        self.assertEqual(
            root.get("/admin/adherents/adherent/").status_code, 200
        )
        fiche = root.get(f"/admin/adherents/adherent/{self.marie.pk}/change/")
        self.assertEqual(fiche.status_code, 200)
        self.assertNotContains(fiche, 'name="_save"')
        self.assertEqual(
            root.get("/admin/adherents/adherent/add/").status_code, 403
        )
        self.assertEqual(
            root.get(
                f"/admin/adherents/adherent/{self.marie.pk}/delete/"
            ).status_code,
            403,
        )
