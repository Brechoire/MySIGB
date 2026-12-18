import os
import re
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings

from acces.utilitaires_tests import donner_acces
from changelog.services import (
    dernier_nom_plan,
    get_plan,
    list_plans,
    rendre_markdown,
    rendre_markdown_avec_sommaire,
)


def _client_connecte():
    """Client authentifié (la SIGB exige une connexion partout)."""
    compte = get_user_model().objects.create_user(username="lecteur")
    compte.force_password_change = False
    compte.save()
    donner_acces(compte, "suivi_travaux")
    client = Client()
    client.force_login(compte)
    return client


def _creer_plan(dossier: Path, nom: str, titre: str) -> Path:
    plan_dir = dossier / nom
    plan_dir.mkdir(parents=True)
    (plan_dir / "plan.md").write_text(f"# {titre}\n\n## Demande\n\nTest.\n", encoding="utf-8")
    return plan_dir


class ServiceListPlansTest(TestCase):
    def test_retourne_plans_tries(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            _creer_plan(base, "002-deuxieme", "Deuxième")
            _creer_plan(base, "001-premier", "Premier")
            plans = list_plans(base_dir=base)
            self.assertEqual([p["nom"] for p in plans], ["001-premier", "002-deuxieme"])
            self.assertEqual(plans[0]["numero"], "001")
            self.assertEqual(plans[0]["titre"], "Premier")

    def test_dossier_vide_retourne_liste_vide(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(list_plans(base_dir=Path(tmp)), [])


class ServiceDernierNomPlanTest(TestCase):
    def test_retourne_le_plan_le_plus_recent(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            _creer_plan(base / "workflow", "001-premier", "Premier")
            _creer_plan(base / "workflow", "002-deuxieme", "Deuxième")
            self.assertEqual(dernier_nom_plan(base_dir=base), "002-deuxieme")

    def test_ignore_fichiers_et_noms_invalides(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            dossier = base / "workflow"
            _creer_plan(dossier, "001-premier", "Premier")
            (dossier / "002-fichier").write_text("pas un dossier", encoding="utf-8")
            (dossier / "plan-invalide").mkdir()
            self.assertEqual(dernier_nom_plan(base_dir=base), "001-premier")

    def test_dossier_absent(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(dernier_nom_plan(base_dir=Path(tmp)))


class ServiceDernierNomPlanCacheTest(TestCase):
    def test_ne_relit_pas_un_dossier_inchange(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            _creer_plan(base / "workflow", "001-premier", "Premier")
            original = Path.iterdir
            appels = []

            def iterdir_compte(dossier):
                appels.append(dossier)
                return original(dossier)

            with patch.object(Path, "iterdir", iterdir_compte):
                self.assertEqual(dernier_nom_plan(base_dir=base), "001-premier")
                self.assertEqual(dernier_nom_plan(base_dir=base), "001-premier")

            self.assertEqual(len(appels), 1)

    def test_voit_un_nouveau_plan(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            _creer_plan(base / "workflow", "001-premier", "Premier")
            self.assertEqual(dernier_nom_plan(base_dir=base), "001-premier")
            _creer_plan(base / "workflow", "002-deuxieme", "Deuxième")
            # Certains systèmes de fichiers ont une résolution de mtime trop
            # grossière pour deux créations successives. On force une date
            # distincte pour tester réellement l'invalidation du cache.
            mtime = time.time_ns() + 1_000_000_000
            os.utime(base / "workflow", ns=(mtime, mtime))
            self.assertEqual(dernier_nom_plan(base_dir=base), "002-deuxieme")


class ServiceGetPlanTest(TestCase):
    def test_retrouve_par_numero_court(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            _creer_plan(base, "001-premier", "Premier")
            plan = get_plan("001", base_dir=base)
            self.assertIsNotNone(plan)
            self.assertEqual(plan["titre"], "Premier")

    def test_rejette_traversee_de_chemin(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            _creer_plan(base, "001-premier", "Premier")
            self.assertIsNone(get_plan("../secrets", base_dir=base))
            self.assertIsNone(get_plan("../../etc/passwd", base_dir=base))
            self.assertIsNone(get_plan("999-inexistant", base_dir=base))


class ChangelogVuesTest(TestCase):
    def test_index_repond_200_avec_liste(self):
        with tempfile.TemporaryDirectory() as tmp:
            with override_settings(BASE_DIR=Path(tmp)):
                _creer_plan(Path(tmp) / "workflow", "001-premier", "Premier suivi")
                reponse = _client_connecte().get("/suivi/")
            self.assertEqual(reponse.status_code, 200)
            self.assertContains(reponse, "Premier suivi")

    def test_detail_repond_200(self):
        with tempfile.TemporaryDirectory() as tmp:
            _creer_plan(Path(tmp) / "workflow", "001-premier", "Premier suivi")
            with override_settings(BASE_DIR=Path(tmp)):
                reponse = _client_connecte().get("/suivi/001-premier/")
            self.assertEqual(reponse.status_code, 200)
            self.assertContains(reponse, "Premier suivi")

    def test_detail_inexistant_repond_404(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "workflow").mkdir(parents=True, exist_ok=True)
            with override_settings(BASE_DIR=Path(tmp)):
                reponse = _client_connecte().get("/suivi/999-inexistant/")
            self.assertEqual(reponse.status_code, 404)


class ServiceRendreMarkdownTest(TestCase):
    def test_convertit_titre_et_section(self):
        html = rendre_markdown("# Bonjour\n\n## Demande\n\nTest.\n")
        self.assertIn('<h1 id="bonjour">Bonjour</h1>', html)
        self.assertIn('<h2 id="demande">Demande</h2>', html)

    def test_texte_vide_retourne_chaine_vide(self):
        self.assertEqual(rendre_markdown(""), "")

    def test_tableaux_markdown_ont_des_entetes_de_colonne(self):
        html = rendre_markdown("| A | B |\n|---|---|\n| 1 | 2 |\n")
        self.assertIn('<th scope="col">A</th>', html)
        self.assertIn('<th scope="col">B</th>', html)

    def test_titres_anglais_portent_leur_langue(self):
        html = rendre_markdown("## Goal\n\nTexte.\n")
        self.assertIn('<h2 id="goal" lang="en">Goal</h2>', html)

    def test_tableaux_markdown_sont_scrollables_au_clavier(self):
        html = rendre_markdown("| A | B |\n|---|---|\n| 1 | 2 |\n")
        self.assertIn('class="overflow-x-auto"', html)
        self.assertIn('tabindex="0"', html)

    def test_tableaux_markdown_ont_une_legende(self):
        html = rendre_markdown("| A | B |\n|---|---|\n| 1 | 2 |\n")
        self.assertIn("<caption>Tableau de données</caption>", html)


class ServiceRendreMarkdownSecuriteTest(TestCase):
    def test_neutralise_script_et_gestionnaires_evenements(self):
        html = rendre_markdown(
            '<script>alert(1)</script>\n\n'
            '<img src="x" onerror="alert(2)">\n\n'
            '<a href="https://example.org" onclick="evil()">lien</a>\n'
        )
        self.assertNotIn("<script", html)
        self.assertNotIn("onerror", html)
        self.assertNotIn("onclick", html)
        self.assertIn("lien", html)

    def test_conserve_tableaux_accessibles_coloration_et_langue(self):
        html = rendre_markdown(
            "# Architecture\n\n"
            "| A | B |\n|---|---|\n| 1 | 2 |\n\n"
            "```python\nprint(1)\n```\n"
        )
        self.assertIn('role="region"', html)
        self.assertIn('aria-label="Tableau : Architecture"', html)
        self.assertIn('tabindex="0"', html)
        self.assertIn('scope="col"', html)
        self.assertIn('class="language-python"', html)
        self.assertIn('lang="en"', html)

    def test_plans_versionnes_sans_html_actif(self):
        for plan in list_plans():
            with self.subTest(plan=plan["nom"]):
                detail = get_plan(plan["nom"])
                html = rendre_markdown(detail.get("contenu", ""))
                self.assertNotIn("<script", html.lower())
                self.assertNotIn(" onerror=", html.lower())
                self.assertNotIn(" onclick=", html.lower())


class ChangelogMarkdownVuesTest(TestCase):
    def test_detail_rend_markdown_interprete(self):
        with tempfile.TemporaryDirectory() as tmp:
            _creer_plan(Path(tmp) / "workflow", "001-premier", "Premier suivi")
            with override_settings(BASE_DIR=Path(tmp)):
                reponse = _client_connecte().get("/suivi/001-premier/")
            self.assertEqual(reponse.status_code, 200)
            self.assertContains(reponse, '<h2 id="demande">Demande</h2>', html=True)

    def test_pied_de_page_contient_lien_suivi(self):
        reponse = _client_connecte().get("/")
        self.assertEqual(reponse.status_code, 200)
        contenu = reponse.content.decode()
        self.assertIn("<footer", contenu)
        self.assertIn("/suivi/", contenu)


class ServiceCasesACocherTest(TestCase):
    def test_case_cochee_rendue_en_pastille(self):
        html = rendre_markdown("- [x] Dépendances installées.\n")
        self.assertNotIn("[x]", html)
        self.assertIn('class="tache tache-faite"', html)
        self.assertIn('<span aria-hidden="true" class="case"></span>', html)
        self.assertIn("Tâche effectuée", html)

    def test_case_non_cochee_rendue_en_pastille(self):
        html = rendre_markdown("- [ ] Prochaine étape.\n")
        self.assertNotIn("[ ]", html)
        self.assertIn('class="tache tache-a-faire"', html)
        self.assertIn("Tâche à faire", html)

    def test_puce_ordinaire_inchangee(self):
        html = rendre_markdown("- Simple puce.\n")
        self.assertNotIn("tache", html)
        self.assertIn("Simple puce", html)


class ServiceSommaireTest(TestCase):
    def test_sommaire_renvoie_entrees_ordonnees(self):
        html, sommaire = rendre_markdown_avec_sommaire(
            "# Titre\n\n## Demande\n\nTexte.\n\n## Objectif\n\nTexte.\n"
        )
        self.assertIn('<h2 id="demande">Demande</h2>', html)
        self.assertEqual(
            [(e["niveau"], e["ancre"]) for e in sommaire],
            [(1, "titre"), (2, "demande"), (2, "objectif")],
        )
        self.assertEqual(sommaire[1]["libelle"], "Demande")

    def test_texte_vide_renvoie_sommaire_vide(self):
        html, sommaire = rendre_markdown_avec_sommaire("")
        self.assertEqual(html, "")
        self.assertEqual(sommaire, [])


class ServiceSectionsPlansTest(TestCase):
    def test_sections_h2_regroupees_en_cartes_labellisees(self):
        html = rendre_markdown("## Demande\n\nTexte.\n\n## Objectif\n\nTexte.\n")
        self.assertIn(
            '<div aria-labelledby="demande" class="section-plan" role="region">', html
        )
        self.assertIn('aria-labelledby="objectif"', html)
        self.assertEqual(html.count("section-plan"), 2)

    def test_contenu_avant_premier_h2_reste_hors_carte(self):
        html = rendre_markdown("Intro.\n\n## Demande\n\nTexte.\n")
        self.assertTrue(html.index("Intro.") < html.index("section-plan"))


class ServiceNouvellesConstructionsSecuriteTest(TestCase):
    def test_neutralise_attaque_dans_todolist_et_titres(self):
        html = rendre_markdown(
            "## Titre <img src=x onerror=evil()>\n\n"
            "- [x] Fait <a href=https://example.org onclick=evil()>lien</a>\n"
        )
        self.assertNotIn("onerror", html)
        self.assertNotIn("onclick", html)
        self.assertNotIn("<input", html)
        self.assertNotIn("<section", html)
        self.assertIn("tache-faite", html)
        self.assertIn("section-plan", html)

    def test_plans_versionnes_gardent_cases_et_sommaire_sains(self):
        for plan in list_plans():
            with self.subTest(plan=plan["nom"]):
                detail = get_plan(plan["nom"])
                html, sommaire = rendre_markdown_avec_sommaire(detail.get("contenu", ""))
                self.assertNotIn("<script", html.lower())
                self.assertNotIn(" onerror=", html.lower())
                self.assertNotIn(" onclick=", html.lower())
                hors_code = re.sub(r"<pre.*?</pre>", "", html, flags=re.DOTALL)
                # Les mentions `- [x]` / `- [ ]` citées en code inline (ex. dans
                # la prose) ne sont pas des todolists : on les ignore aussi.
                hors_code = re.sub(r"<code.*?</code>", "", hors_code, flags=re.DOTALL)
                self.assertNotIn("[x]", hors_code)
                self.assertNotIn("[ ]", hors_code)
                for entree in sommaire:
                    self.assertRegex(entree["ancre"], r"^[a-z0-9_-]+$")


class ChangelogDetailSommaireVuesTest(TestCase):
    def test_detail_affiche_sommaire_et_cases(self):
        with tempfile.TemporaryDirectory() as tmp:
            _creer_plan(Path(tmp) / "workflow", "001-premier", "Premier suivi")
            with override_settings(BASE_DIR=Path(tmp)):
                reponse = _client_connecte().get("/suivi/001-premier/")
            self.assertEqual(reponse.status_code, 200)
            self.assertContains(reponse, "Sommaire du plan")
            self.assertContains(reponse, 'href="#demande"')
