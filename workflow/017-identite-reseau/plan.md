# 017 — Identité du réseau personnalisable (app `identite`)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rendre l'identité du réseau (nom, accroche, description, logo) personnalisable par les superusers, sans modifier le backend commun.

**Architecture:** Nouvelle app `identite` avec un singleton `IdentiteReseau`, un context processor global, une page dédiée superuser et des exemptions média ciblées. Les gabarits lisent `identite` au lieu de « MySIGB ».

**Tech Stack:** Django 6.1, Python 3.12, Tailwind CSS 4 + Preline, Pillow, SQLite.

**Spec:** Sections « Demande » à « Conception » de ce document.

## Global Constraints

- Une installation = un réseau ; l'identité est globale, pas par médiathèque.
- Page et édition réservées aux superusers ; 403 pour le staff non-superuser.
- Logo : PNG/JPEG/WebP uniquement, 2 Mo maximum, pas de SVG.
- Seul `/media/identite/` est exempté des middlewares de connexion.
- Backend, droits métier et comportement des vues inchangés.
- UI en français, Tailwind v4/Preline, pas de CDN ni de style inline.
- Commandes avec `./env/bin/python` ; tests Django ; rebuild CSS après template.

## Review Focus

- Un visiteur anonyme ou un compte avec changement de mot de passe forcé ne
  doit pas être redirigé en chargeant le logo → tests Task 4.
- Un logo remplacé ou supprimé ne doit laisser ni fichier ni référence
  obsolète → tests Task 4.
- Accroche ou description vides ne doivent pas produire de blocs vides ou de
  texte « MySIGB » résiduel → tests Task 6.
- Le staff non-superuser ne doit ni voir le lien ni accéder à la page → tests
  Tasks 3 et 5.
- Un logo GIF/BMP/TIFF, invalide ou > 2 Mo doit être refusé → tests Task 4.

## Demande

Pouvoir personnaliser l'identité du projet pour chaque réseau de médiathèques :
nom, accroche, description et logo, modifiables depuis un espace réservé aux
superutilisateurs. Le backend reste identique pour tous les réseaux ; seule
l'identité affichée change.

## Objectif

- Une installation sert un réseau, qui gère plusieurs médiathèques (déjà
  modélisées par `catalogue.Site` et `Exemplaire`).
- L'identité est globale au réseau, pas par médiathèque.
- Page « Personnalisation » dans l'espace Administration, accessible aux
  superutilisateurs uniquement (403 pour le staff non-superuser).
- Le nom configuré remplace « MySIGB » partout : titre du navigateur, header,
  footer, accueil, titres de pages, page de connexion, admin Django.
- Logo uploadé depuis l'interface ; l'icône livre actuelle sert de repli.
- Aucun changement de comportement métier : mêmes vues, mêmes droits, même
  backend pour tous les réseaux.

## Conception

### Approches considérées

1. **Réglages en base + page dédiée superuser** — retenue. Modifiable sans
   redéploiement, logo uploadable, expérience proche de WordPress.
2. **Modèle uniquement dans l'admin Django** — rejetée : édition d'un
   singleton peu élégante, UX moins soignée, ne correspond pas à l'espace
   d'administration demandé.
3. **Fichier de configuration / variables d'environnement** — rejetée :
   redémarrage nécessaire, pas d'upload de logo, pas d'édition par un
   superuser depuis l'interface.

### Portée

- Nouvelle app Django `identite` (convention : une fonctionnalité = une app).
- Modèle singleton `IdentiteReseau`.
- Context processor global exposant `identite` aux gabarits.
- Page `/administration/personnalisation/` (nom d'URL
  `identite:personnalisation`).
- Entrée de navigation et carte sur `/administration/` visibles uniquement
  pour les superusers.
- Remplacement des valeurs en dur dans les gabarits existants.
- Upload du logo avec `ImageField`, `Pillow`, `MEDIA_ROOT` / `MEDIA_URL`.
- Tests dédiés et mise à jour de la documentation.

### Hors périmètre (pour cette demande)

- Identité par médiathèque : l'identité reste celle du réseau.
- Couleur d'accent, favicon, thème visuel : non demandés pour l'instant.
- Isolation multi-réseaux dans une même base : une installation = un réseau.
- Recadrage/redimensionnement automatique du logo.
- Service des médias en production (reverse proxy) : à documenter, le
  `runserver` les sert en développement.
- Remplacement de « MySIGB » dans les documents historiques `workflow/` et
  dans le README du projet (nom du logiciel, pas de l'identité du réseau).

### Modèle `IdentiteReseau`

Singleton (`pk=1`) créé à la demande par `IdentiteReseau.charger()`.

| Champ | Type | Défaut | Règles |
|---|---|---|---|
| `nom` | `CharField(max_length=120)` | `MySIGB` | requis, espaces seuls refusés |
| `accroche` | `CharField(max_length=160)` | `Gestion de bibliothèque` | facultatif |
| `description` | `TextField(max_length=600)` | phrase de présentation actuelle de l'accueil | facultatif |
| `logo` | `ImageField(upload_to="identite/")` | vide | PNG/JPEG/WebP, 2 Mo max |
| `modifie_le` | `DateTimeField(auto_now=True)` | — | affiché sur la page |

- `save()` force `pk=1` pour garantir l'unicité.
- `charger()` fait `get_or_create(pk=1)` ; pas de cache pour rester simple et
  toujours à jour (une requête par clé primaire par page).
- Le formulaire accepte aussi `supprimer_logo` pour retirer le logo courant ;
  l'ancien fichier est supprimé du stockage lors d'un remplacement ou d'un
  retrait.
- Pas d'enregistrement dans l'admin Django : la page dédiée est l'unique point
  d'édition, ce qui évite les doublons et les suppressions accidentelles.

### Décisions issues de la revue

- **Logo public** : le logo doit apparaître sur la page de connexion et la page
  de mot de passe forcé. Les deux middlewares (`ConnexionRequiseMiddleware`,
  `ForcePasswordChangeMiddleware`) exemptent uniquement le préfixe
  `/media/identite/`, pas tout `/media/`, pour ne pas exposer de futurs
  fichiers sensibles.
- **Champs facultatifs vides** : accroche, description et logo sont masqués
  proprement quand ils sont vides ; aucun texte de repli n'est réinjecté. Le
  nom reste obligatoire.
- **Superuser non-staff** : la page exige `is_superuser`. Le module
  Administration reste `staff_only` ; les superusers créés par
  `createsuperuser` sont staff par défaut. Un superuser non-staff peut accéder
  à la page par URL directe mais ne voit pas le module.
- **Singleton** : migration de données initiale + `get_or_create` de secours
  dans `charger()`, pour éviter une écriture à la première visite.
- **Suppression du logo** : champ explicite `supprimer_logo`, pas le widget
  `ClearableFileInput` ; l'ancien fichier est supprimé après succès
  (`transaction.on_commit`).
- **Validation du logo** : `clean_logo` vérifie la taille (2 Mo) et le format
  réel détecté par Pillow (PNG/JPEG/WebP), pas seulement l'extension.
- **Admin Django** : `templates/admin/base_site.html` étend `admin/base.html`
  (jamais lui-même) et reprend les blocs de Django 6.1, y compris
  `admin/color_theme_toggle.html`.
- **Navigation** : le module Administration doit lister `identite` dans `apps`
  et `identite:personnalisation` dans `views` ; `superuser_only` est géré dans
  `_resoudre_module` et `_resoudre_lien`.
- **Hauteur du header** : le logo est limité à 40 px de haut et le nom reste
  sur une ligne tronquée. Vérifier et ajuster `top-28`, `max-h-[calc(100vh-8rem)]`
  et les `scroll-mt-*` si la hauteur change.

### Page de personnalisation

- URL : `/administration/personnalisation/`, nom `identite:personnalisation`.
- Vue décorée par `login_required` puis contrôle `is_superuser` ; le staff
  non-superuser reçoit un 403, l'anonyme est redirigé vers la connexion.
- Formulaire `ModelForm` rendu manuellement (nom, accroche, description, logo,
  aperçu du logo courant, case de suppression).
- `enctype="multipart/form-data"`, CSRF, message de succès après redirection
  (PRG).
- En cas d'erreur, les valeurs saisies et les messages restent affichés.
- La page affiche aussi la date de dernière modification.

### Application dans les gabarits

- `base.html` : `<title>` par défaut = nom du réseau ; balise
  `<meta name="description">` alimentée par la description.
- Header : logo (si présent) ou icône livre, nom du réseau mis en avant
  (taille supérieure à l'actuelle), accroche en dessous. Nom long tronqué
  proprement, accroche masquée sur mobile.
- Footer : nom, description (si renseignée), copyright avec le nom.
- Accueil : « Bienvenue sur {{ nom }} » et description du réseau.
- Connexion : « Identifiez-vous pour accéder à {{ nom }} ».
- Tous les `{% block title %}` des apps (`home`, `accounts`, `catalogue`,
  `changelog`, `identite`) terminent par `— {{ identite.nom }}`.
- Admin Django : surcharge légère de `templates/admin/base_site.html` pour
  afficher le nom du réseau dans l'en-tête et le titre, sans toucher aux
  fonctionnalités.

### Navigation et droits

- `app/navigation.py` : ajout du support `superuser_only` (en plus de
  `staff_only`) et d'un lien « Personnalisation » dans le groupe Gestion du
  module Administration.
- `/administration/` : carte « Identité du réseau » visible seulement pour les
  superusers.
- Le contrôle serveur reste la référence : masquer un lien ne suffit pas.

### Médias et sécurité

- `Pillow` ajouté à `requirements.txt` et installé dans `env/`.
- `MEDIA_URL = "media/"`, `MEDIA_ROOT = BASE_DIR / "media"` ; `media/` est déjà
  ignoré par Git.
- En développement, `app/urls.py` sert les médias via
  `static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)`.
- `accounts/middleware.py` : ajouter `/media/identite/` aux exemptions de
  `ConnexionRequiseMiddleware` et de `ForcePasswordChangeMiddleware`, sinon le
  logo est redirigé sur les pages anonymes et le changement de mot de passe
  forcé.
- Formats limités à PNG/JPEG/WebP (pas de SVG, risque XSS), taille max 2 Mo.
  `ImageField` seul ne suffit pas : `clean_logo` contrôle la taille et le
  format réel via Pillow, et refuse GIF/BMP/TIFF.
- Upload et édition réservés aux superusers ; CSRF actif.
- Aucune donnée personnelle supplémentaire.

### Backend commun

- Aucune logique métier ni permission métier n'est conditionnée par
  l'identité.
- Le modèle ne contient que des champs d'affichage.
- Une seule ligne de réglages par installation ; pas de notion de réseau en
  base pour cette demande.

### Interface (esquisse)

Header :

```text
[Logo]  Réseau des médiathèques du Sud
        Gestion de bibliothèque
```

Page :

```text
Personnalisation
Identité affichée dans toute l'application.

Nom du réseau   [Réseau des médiathèques du Sud]
Accroche        [Gestion de bibliothèque]
Description     [.......................................]
Logo            [Choisir un fichier]   aperçu / supprimer
Dernière modification : 26/11/2026 à 14:32
[Enregistrer]
```

## Plan d'implémentation

### Task 1 : App `identite`, modèle singleton et identité par défaut

**Files:**
- Create: `identite/__init__.py`, `identite/apps.py`, `identite/models.py`, `identite/migrations/__init__.py`, `identite/tests.py`
- Modify: `app/settings.py` (`INSTALLED_APPS`), `requirements.txt`
- Generated: `identite/migrations/0001_initial.py`, `identite/migrations/0002_identite_par_defaut.py`

**Interfaces:**
- Produces: `IdentiteReseau` avec `nom: str`, `accroche: str`, `description: str`, `logo: ImageField`, `modifie_le: datetime` ; `IdentiteReseau.charger() -> IdentiteReseau`.

- [x] **Step 1: Installer Pillow et créer le squelette**

Ajouter `Pillow` à `requirements.txt` (épingler la version effectivement installée), puis :

```bash
./env/bin/pip install -r requirements.txt
```

Ajouter `'identite'` à `INSTALLED_APPS` et créer `identite/__init__.py`, `identite/apps.py` (`IdentiteConfig`), `identite/migrations/__init__.py`.

- [x] **Step 2: Écrire les tests du modèle**

Dans `identite/tests.py` :

```python
class IdentiteReseauModeleTest(TestCase):
    def test_charger_cree_les_valeurs_par_defaut(self):
        identite = IdentiteReseau.charger()
        self.assertEqual(identite.pk, 1)
        self.assertEqual(identite.nom, "MySIGB")
        self.assertEqual(identite.accroche, "Gestion de bibliothèque")
        self.assertIn("Système intégré", identite.description)
        self.assertFalse(identite.logo)

    def test_charger_est_idempotent(self):
        IdentiteReseau.charger()
        IdentiteReseau.charger()
        self.assertEqual(IdentiteReseau.objects.count(), 1)

    def test_save_force_la_cle_primaire_a_1(self):
        IdentiteReseau(pk=99, nom="Autre").save()
        self.assertEqual(IdentiteReseau.objects.count(), 1)
        self.assertEqual(IdentiteReseau.objects.get().pk, 1)

    def test_nom_vide_est_refuse(self):
        with self.assertRaises(ValidationError):
            IdentiteReseau(nom="   ").full_clean()

    def test_str_retourne_le_nom(self):
        self.assertEqual(str(IdentiteReseau(nom="Réseau")), "Réseau")
```

- [x] **Step 3: Lancer les tests (RED)**

Run: `./env/bin/python manage.py test identite -v 2`
Expected: FAIL — le modèle n'existe pas.

- [x] **Step 4: Implémenter le modèle**

Dans `identite/models.py` :

- `nom` : `CharField("nom du réseau", max_length=120, default="MySIGB")`
- `accroche` : `CharField("accroche", max_length=160, blank=True, default="Gestion de bibliothèque")`
- `description` : `TextField("description", max_length=600, blank=True, default="Système intégré de gestion de bibliothèque : catalogue, emprunts, adhérents et comptes agents réunis dans un même outil.")`
- `logo` : `ImageField("logo", upload_to="identite/", blank=True, max_length=255, help_text="PNG, JPEG ou WebP, 2 Mo maximum.")`
- `modifie_le` : `DateTimeField("modifié le", auto_now=True)`
- `clean()` : `self.nom = self.nom.strip()` puis `ValidationError({"nom": "Le nom du réseau est obligatoire."})` si vide.
- `save()` : forcer `self.pk = 1` avant `super().save(...)`.
- `charger()` : `return cls.objects.get_or_create(pk=1)[0]`.
- `__str__` : retourner `self.nom`.
- `Meta` : `verbose_name = "identité du réseau"`, `verbose_name_plural = "identité du réseau"`.

- [x] **Step 5: Générer les migrations et initialiser la ligne**

```bash
./env/bin/python manage.py makemigrations identite
```

Créer ensuite `0002_identite_par_defaut.py` avec `RunPython`, puis appliquer :

```python
def creer_identite(apps, schema_editor):
    IdentiteReseau = apps.get_model("identite", "IdentiteReseau")
    IdentiteReseau.objects.get_or_create(pk=1)
```

Reverse : `migrations.RunPython.noop`. Appliquer :

```bash
./env/bin/python manage.py migrate
```

- [x] **Step 6: Relancer les tests (GREEN)**

Run: `./env/bin/python manage.py test identite -v 2`
Expected: PASS.

- [x] **Step 7: Commit**

```bash
git add app/settings.py requirements.txt identite/
git commit -m "feat(identite): modèle singleton de l'identité du réseau"
```

### Task 2 : Context processor, médias et base dynamique

**Files:**
- Create: `identite/context_processors.py`
- Modify: `app/settings.py`, `templates/base.html`
- Test: `identite/tests.py`

**Interfaces:**
- Consumes: `IdentiteReseau.charger()` (Task 1).
- Produces: context processor `identite` exposant `identite` aux gabarits ; `MEDIA_URL`, `MEDIA_ROOT`.

- [x] **Step 1: Écrire les tests du contexte**

```python
class IdentiteContexteTest(TestCase):
    def test_context_processor_expose_l_identite(self):
        identite = IdentiteReseau.charger()
        identite.nom = "Réseau Test"
        identite.description = "Description test"
        identite.save()
        reponse = Client().get("/comptes/connexion/")
        self.assertEqual(reponse.context["identite"].nom, "Réseau Test")
        self.assertContains(reponse, 'name="description"')
        self.assertContains(reponse, "Description test")

    def test_premier_rendu_cree_l_identite(self):
        IdentiteReseau.objects.all().delete()
        Client().get("/comptes/connexion/")
        self.assertTrue(IdentiteReseau.objects.filter(pk=1).exists())
```

- [x] **Step 2: Lancer les tests (RED)**

Run: `./env/bin/python manage.py test identite -v 2`
Expected: FAIL — `identite` absent du contexte.

- [x] **Step 3: Implémenter**

- `identite/context_processors.py` :

```python
def identite(request):
    return {"identite": IdentiteReseau.charger()}
```

- `app/settings.py` : ajouter `'identite.context_processors.identite'` aux context processors ; `MEDIA_URL = "media/"`, `MEDIA_ROOT = BASE_DIR / "media"`.
- `templates/base.html` : titre par défaut `{{ identite.nom }}` ; ajouter dans `<head>` :

```html
{% if identite.description %}
<meta name="description" content="{{ identite.description }}">
{% endif %}
```

- [x] **Step 4: Relancer les tests (GREEN)**

Run: `./env/bin/python manage.py test identite -v 2`
Expected: PASS.

- [x] **Step 5: Commit**

```bash
git add app/settings.py templates/base.html identite/context_processors.py identite/tests.py
git commit -m "feat(identite): contexte global et médias"
```

### Task 3 : Page de personnalisation réservée aux superusers

**Files:**
- Create: `identite/forms.py`, `identite/views.py`, `identite/urls.py`, `identite/templates/identite/personnalisation.html`
- Modify: `app/urls.py`
- Test: `identite/tests.py`

**Interfaces:**
- Consumes: `IdentiteReseau.charger()`, contexte `identite`.
- Produces: `IdentiteReseauForm` (champs `nom`, `accroche`, `description`) ; vue `personnalisation(request)` ; URL `identite:personnalisation` = `/administration/personnalisation/`.

- [x] **Step 1: Écrire les tests d'accès et de formulaire**

```python
def _superuser(username="root"):
    compte = Compte.objects.create_user(username=username, password="Motdepasse123!")
    compte.is_staff = True
    compte.is_superuser = True
    compte.force_password_change = False
    compte.save()
    client = Client()
    client.force_login(compte)
    return client


class PersonnalisationAccesTest(TestCase):
    def test_superuser_accede_a_la_page(self):
        reponse = _superuser().get("/administration/personnalisation/")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Personnalisation")

    def test_staff_non_superuser_recoit_403(self):
        compte = Compte.objects.create_user(username="chef")
        compte.is_staff = True
        compte.force_password_change = False
        compte.save()
        client = Client()
        client.force_login(compte)
        self.assertEqual(client.get("/administration/personnalisation/").status_code, 403)

    def test_anonyme_redirige_vers_connexion(self):
        self.assertRedirects(
            Client().get("/administration/personnalisation/"),
            "/comptes/connexion/?next=/administration/personnalisation/",
        )

    def test_post_valide_met_a_jour_l_identite(self):
        reponse = _superuser().post("/administration/personnalisation/", {
            "nom": "Réseau Test",
            "accroche": "Accroche test",
            "description": "Description test",
        })
        self.assertRedirects(reponse, "/administration/personnalisation/")
        identite = IdentiteReseau.charger()
        self.assertEqual(identite.nom, "Réseau Test")
        self.assertEqual(identite.accroche, "Accroche test")

    def test_nom_vide_est_refuse(self):
        reponse = _superuser().post("/administration/personnalisation/", {"nom": "   "})
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(IdentiteReseau.charger().nom, "MySIGB")

    def test_nom_trop_long_est_refuse(self):
        reponse = _superuser().post("/administration/personnalisation/", {"nom": "x" * 121})
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "120")

    def test_derniere_modification_est_affichee(self):
        reponse = _superuser().get("/administration/personnalisation/")
        self.assertContains(reponse, "Dernière modification")
```

- [x] **Step 2: Lancer les tests (RED)**

Run: `./env/bin/python manage.py test identite -v 2`
Expected: FAIL — URL absente, 404.

- [x] **Step 3: Implémenter**

- `identite/forms.py` : `ModelForm` avec `fields = ("nom", "accroche", "description")` ; `clean_nom()` supprime les espaces et refuse le vide.
- `identite/views.py` :

```python
@login_required
def personnalisation(request):
    if not request.user.is_superuser:
        raise PermissionDenied
    identite = IdentiteReseau.charger()
    form = IdentiteReseauForm(request.POST or None, instance=identite)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Identité du réseau mise à jour.")
        return redirect("identite:personnalisation")
    return render(request, "identite/personnalisation.html", {"form": form, "identite": identite})
```

- `identite/urls.py` : `app_name = "identite"`, `path("personnalisation/", views.personnalisation, name="personnalisation")`.
- `app/urls.py` : `path("administration/", include("identite.urls"))` avant `path("", include("home.urls"))`.
- `identite/templates/identite/personnalisation.html` : étend `base.html`, affiche les champs manuellement, les erreurs, les `help_text`, la date `identite.modifie_le`, et un bouton Enregistrer. Ne pas oublier `{% csrf_token %}`.

- [x] **Step 4: Relancer les tests (GREEN)**

Run: `./env/bin/python manage.py test identite -v 2`
Expected: PASS.

- [x] **Step 5: Commit**

```bash
git add app/urls.py identite/
git commit -m "feat(identite): page de personnalisation superuser"
```

### Task 4 : Logo, validation, suppression et exemptions médias

**Files:**
- Modify: `identite/forms.py`, `identite/templates/identite/personnalisation.html`, `accounts/middleware.py`, `app/urls.py`, `identite/tests.py`, `accounts/tests_acces.py`

**Interfaces:**
- Consumes: `IdentiteReseauForm` (Task 3).
- Produces: champ `logo` + `supprimer_logo` ; `clean_logo()` ; remplacement/retrait avec nettoyage du fichier ; accès public à `/media/identite/`.

- [x] **Step 1: Écrire les tests du logo**

Helpers :

```python
def _image(format="PNG", size=(10, 10)):
    buffer = BytesIO()
    Image.new("RGB", size, "blue").save(buffer, format=format)
    return buffer.getvalue()

def _upload(nom="logo.png", contenu=None, content_type="image/png"):
    return SimpleUploadedFile(nom, contenu or _image(), content_type=content_type)

def _grande_image():
    image = Image.effect_noise((2000, 2000), 100).convert("RGB")
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()
```

Tests :

```python
@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class LogoTest(TestCase):
    def test_logo_png_accepte(self):
        client = _superuser()
        client.post("/administration/personnalisation/", {"nom": "Réseau", "logo": _upload()})
        identite = IdentiteReseau.charger()
        self.assertTrue(identite.logo.name.startswith("identite/"))
        self.assertTrue(identite.logo.storage.exists(identite.logo.name))

    def test_logo_gif_refuse(self):
        reponse = _superuser().post(
            "/administration/personnalisation/",
            {"nom": "Réseau", "logo": _upload("logo.gif", _image("GIF"), "image/gif")},
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "PNG, JPEG ou WebP")

    def test_logo_svg_refuse(self):
        reponse = _superuser().post(
            "/administration/personnalisation/",
            {"nom": "Réseau", "logo": SimpleUploadedFile("logo.svg", b"<svg/>", content_type="image/svg+xml")},
        )
        self.assertEqual(reponse.status_code, 200)

    def test_logo_trop_volumineux_refuse(self):
        contenu = _grande_image()
        self.assertGreater(len(contenu), 2 * 1024 * 1024)
        reponse = _superuser().post(
            "/administration/personnalisation/",
            {"nom": "Réseau", "logo": _upload(contenu=contenu)},
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "2 Mo")

    def test_remplacement_supprime_l_ancien_fichier(self):
        client = _superuser()
        client.post("/administration/personnalisation/", {"nom": "Réseau", "logo": _upload()})
        ancien = IdentiteReseau.charger().logo.name
        with self.captureOnCommitCallbacks(execute=True):
            client.post("/administration/personnalisation/", {"nom": "Réseau", "logo": _upload("nouveau.png")})
        self.assertFalse(IdentiteReseau.charger().logo.storage.exists(ancien))

    def test_supprimer_logo(self):
        client = _superuser()
        client.post("/administration/personnalisation/", {"nom": "Réseau", "logo": _upload()})
        ancien = IdentiteReseau.charger().logo.name
        with self.captureOnCommitCallbacks(execute=True):
            client.post("/administration/personnalisation/", {"nom": "Réseau", "supprimer_logo": "on"})
        identite = IdentiteReseau.charger()
        self.assertFalse(identite.logo)
        self.assertFalse(identite.logo.storage.exists(ancien))
```

Tests des middlewares dans `accounts/tests_acces.py` :

```python
class MediasIdentiteAccessiblesTest(TestCase):
    def test_logo_accessible_sans_connexion(self):
        middleware = ConnexionRequiseMiddleware(lambda request: HttpResponse("ok"))
        request = RequestFactory().get("/media/identite/logo.png")
        request.user = AnonymousUser()
        self.assertEqual(middleware(request).status_code, 200)

    def test_autre_media_reste_protege(self):
        middleware = ConnexionRequiseMiddleware(lambda request: HttpResponse("ok"))
        request = RequestFactory().get("/media/autre/fichier.pdf")
        request.user = AnonymousUser()
        self.assertEqual(middleware(request).status_code, 302)

    def test_logo_accessible_pendant_changement_mdp(self):
        middleware = ForcePasswordChangeMiddleware(lambda request: HttpResponse("ok"))
        request = RequestFactory().get("/media/identite/logo.png")
        request.user = Compte(username="agent", force_password_change=True)
        self.assertEqual(middleware(request).status_code, 200)
```

- [x] **Step 2: Lancer les tests (RED)**

Run: `./env/bin/python manage.py test identite accounts.tests_acces -v 2`
Expected: FAIL — champ logo absent, `/media/identite/` redirigé.

- [x] **Step 3: Implémenter**

- `identite/forms.py` :
  - ajouter `logo` aux `fields` et `supprimer_logo = forms.BooleanField(label="Supprimer le logo actuel", required=False)`.
  - `clean_logo()` : si `isinstance(logo, UploadedFile)`, refuser `logo.size > 2 * 1024 * 1024`, ouvrir avec Pillow, refuser un format hors `{"PNG", "JPEG", "WEBP"}`, remettre `logo.seek(0)`.
  - `save()` : mémoriser `ancien = self.instance.logo.name` ; `instance = super().save(commit=False)` ; si `supprimer_logo`, supprimer le fichier et vider `instance.logo` ; sauvegarder ; si `ancien` et `ancien != instance.logo.name`, `transaction.on_commit(lambda: default_storage.delete(ancien))`.
- `identite/templates/identite/personnalisation.html` : `enctype="multipart/form-data"`, aperçu du logo courant, champ fichier, case `supprimer_logo` seulement si un logo existe.
- `accounts/middleware.py` : ajouter `"/media/identite/"` à `EXEMPTIONS_PREFIXES` ; dans `ForcePasswordChangeMiddleware`, ne pas rediriger si `request.path.startswith("/media/identite/")`.
- `app/urls.py` : ajouter en fin de fichier :

```python
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
```

- [x] **Step 4: Relancer les tests (GREEN)**

Run: `./env/bin/python manage.py test identite accounts.tests_acces -v 2`
Expected: PASS.

- [x] **Step 5: Commit**

```bash
git add identite/ accounts/middleware.py app/urls.py accounts/tests_acces.py
git commit -m "feat(identite): upload et affichage du logo"
```

### Task 5 : Navigation et carte d'administration

**Files:**
- Modify: `app/navigation.py`, `home/templates/home/administration.html`
- Test: `home/tests_navigation.py`

**Interfaces:**
- Consumes: URL `identite:personnalisation` (Task 3).
- Produces: support `superuser_only` dans les modules et liens ; entrée « Personnalisation » dans la sidebar Administration ; carte sur `/administration/`.

- [x] **Step 1: Écrire les tests**

Modifier `_client` dans `home/tests_navigation.py` pour accepter `superuser=False` et positionner `is_staff = staff or superuser`, `is_superuser = superuser`.

```python
def test_superuser_voit_le_lien_personnalisation(self):
    reponse = _client(staff=True, username="root", superuser=True).get("/administration/")
    navigation = reponse.context["navigation"]
    labels = [
        lien["label"]
        for groupe in navigation["sidebar_groupes"]
        for lien in groupe["liens"]
    ]
    self.assertIn("Personnalisation", labels)
    self.assertEqual(navigation["module_actif"], "administration")

def test_staff_non_superuser_ne_voit_pas_personnalisation(self):
    reponse = _client(staff=True).get("/administration/")
    self.assertNotContains(reponse, "Personnalisation")

def test_carte_personnalisation_visible_superuser(self):
    reponse = _client(staff=True, username="root", superuser=True).get("/administration/")
    self.assertContains(reponse, 'href="/administration/personnalisation/"')

def test_carte_personnalisation_masquee_staff(self):
    reponse = _client(staff=True).get("/administration/")
    self.assertNotContains(reponse, 'href="/administration/personnalisation/"')
```

- [x] **Step 2: Lancer les tests (RED)**

Run: `./env/bin/python manage.py test home.tests_navigation -v 2`
Expected: FAIL — lien et carte absents.

- [x] **Step 3: Implémenter**

- `app/navigation.py` :
  - dans `_resoudre_module`, ajouter `if module.get("superuser_only") and not request.user.is_superuser: return None`.
  - dans `_resoudre_lien`, ajouter `if lien.get("superuser_only") and not request.user.is_superuser: return None`.
  - module Administration : `"views": ("home:administration", "identite:personnalisation")`, `"apps": ("admin", "identite")`.
  - dans le groupe « Gestion », après « Vue d'ensemble », ajouter :

```python
{
    "label": "Personnalisation",
    "url_name": "identite:personnalisation",
    "views": ("identite:personnalisation",),
    "superuser_only": True,
},
```

- `home/templates/home/administration.html` : ajouter une carte `{% if user.is_superuser %}` vers `{% url 'identite:personnalisation' %}`, avec le même style que les cartes existantes. Passer la grille à `sm:grid-cols-2 lg:grid-cols-3`.

- [x] **Step 4: Relancer les tests (GREEN)**

Run: `./env/bin/python manage.py test home.tests_navigation -v 2`
Expected: PASS.

- [x] **Step 5: Commit**

```bash
git add app/navigation.py home/templates/home/administration.html home/tests_navigation.py
git commit -m "feat(identite): navigation et carte superuser"
```

### Task 6 : Remplacer l'identité dans tous les gabarits

**Files:**
- Modify: `templates/base.html`, `templates/partials/header.html`, `templates/partials/footer.html`, `home/templates/home/index.html`, `home/templates/home/administration.html`, `accounts/templates/accounts/connexion.html`, `deconnexion.html`, `mot_de_passe.html`, `mot_de_passe_termine.html`, `detail.html`, `catalogue/templates/catalogue/index.html`, `exemplaires.html`, `notice_detail.html`, `changelog/templates/changelog/index.html`, `detail.html`
- Test: `identite/tests.py`

**Interfaces:**
- Consumes: `identite` (Task 2), logo (Task 4).
- Produces: plus aucune occurrence de « MySIGB » dans les gabarits utilisateur.

- [x] **Step 1: Écrire les tests de rendu**

```python
def _identite(nom="Réseau Test", accroche="Accroche test", description="Description test"):
    identite = IdentiteReseau.charger()
    identite.nom = nom
    identite.accroche = accroche
    identite.description = description
    identite.save()
    return identite


def _client(username="lecteur"):
    compte = Compte.objects.create_user(username=username)
    compte.force_password_change = False
    compte.save()
    client = Client()
    client.force_login(compte)
    return client


class IdentiteGabaritsTest(TestCase):
    def test_titres_et_textes_utilisent_l_identite(self):
        _identite()
        anonyme = Client()
        self.assertContains(anonyme.get("/comptes/connexion/"), "<title>Connexion — Réseau Test</title>", html=True)
        self.assertContains(anonyme.get("/comptes/connexion/"), "accéder à Réseau Test")
        client = _client()
        self.assertContains(client.get("/"), "<title>Accueil — Réseau Test</title>", html=True)
        self.assertContains(client.get("/"), "Bienvenue sur Réseau Test")
        self.assertContains(client.get("/catalogue/"), "<title>Catalogue - Réseau Test</title>", html=True)
        self.assertContains(client.get("/suivi/"), "<title>Suivi - Réseau Test</title>", html=True)
        staff = _superuser(username="chef")
        self.assertContains(staff.get("/administration/"), "<title>Administration — Réseau Test</title>", html=True)
        self.assertContains(staff.get("/comptes/lecteur/"), "<title>Fiche de lecteur — Réseau Test</title>", html=True)

    def test_header_et_footer_utilisent_l_identite(self):
        _identite()
        reponse = _client().get("/")
        for texte in ("Réseau Test", "Accroche test", "Description test"):
            self.assertContains(reponse, texte)
        self.assertNotContains(reponse, "MySIGB")

    def test_accroche_et_description_vides_sont_masquees(self):
        _identite(accroche="", description="")
        reponse = _client().get("/")
        self.assertEqual(reponse.status_code, 200)
        self.assertNotContains(reponse, "Gestion de bibliothèque")
        self.assertNotContains(reponse, "Système intégré")

    def test_logo_affiche_dans_le_header(self):
        identite = _identite()
        identite.logo.name = "identite/logo.png"
        identite.save()
        reponse = _client().get("/")
        self.assertContains(reponse, "/media/identite/logo.png")
        self.assertContains(reponse, "<img")
```

Pour les titres restants, vérifier aussi `Exemplaires - Catalogue - Réseau Test`, `Suivi - Réseau Test`, `Administration — Réseau Test` et `Fiche de lecteur — Réseau Test`.

- [x] **Step 2: Lancer les tests (RED)**

Run: `./env/bin/python manage.py test identite -v 2`
Expected: FAIL — « MySIGB » encore présent.

- [x] **Step 3: Modifier les gabarits**

- `base.html` : titre par défaut `{{ identite.nom }}` (déjà Task 2), conserver la meta description.
- `partials/header.html` : si `identite.logo`, afficher `<img src="{{ identite.logo.url }}" alt="" class="h-10 w-auto max-w-40 shrink-0 object-contain">`, sinon l'icône livre actuelle. Nommer le réseau en `text-lg font-semibold`, tronqué ; afficher l'accroche en `text-xs` si présente. Garder le lien vers `home:index`.
- `partials/footer.html` : nom, description si présente, copyright `© {% now "Y" %} {{ identite.nom }}`. Supprimer « MySIGB » et « Outil interne ».
- `home/templates/home/index.html` : titre `Accueil — {{ identite.nom }}`, h1 `Bienvenue sur {{ identite.nom }}`, paragraphe alimenté par `identite.description` (masqué si vide).
- `home/templates/home/administration.html` : titre `Administration — {{ identite.nom }}`.
- `accounts/templates/accounts/connexion.html` : titre `Connexion — {{ identite.nom }}`, texte `Identifiez-vous pour accéder à {{ identite.nom }}.`
- `accounts/templates/accounts/deconnexion.html`, `mot_de_passe.html`, `mot_de_passe_termine.html`, `detail.html` : titres avec `{{ identite.nom }}`.
- `catalogue/templates/catalogue/index.html`, `exemplaires.html`, `notice_detail.html` : titres avec `{{ identite.nom }}`.
- `changelog/templates/changelog/index.html`, `detail.html` : titres avec `{{ identite.nom }}`.
- `home/templates/home/administration.html` : conserver la carte superuser de Task 5.

- [x] **Step 4: Relancer les tests (GREEN)**

Run: `./env/bin/python manage.py test identite -v 2`
Expected: PASS. Puis `grep -R "MySIGB" templates accounts/templates catalogue/templates changelog/templates home/templates` : aucune occurrence.

- [x] **Step 5: Commit**

```bash
git add templates/ accounts/templates/ catalogue/templates/ changelog/templates/ home/templates/ identite/tests.py
git commit -m "feat(identite): identité dynamique dans tous les gabarits"
```

### Task 7 : Identité dans l'admin Django

**Files:**
- Create: `templates/admin/base_site.html`
- Test: `identite/tests.py`

**Interfaces:**
- Consumes: contexte `identite` (Task 2).
- Produces: en-tête et titre de l'admin Django avec le nom du réseau.

- [x] **Step 1: Écrire les tests**

```python
class AdminIdentiteTest(TestCase):
    def test_login_admin_affiche_le_nom_du_reseau(self):
        _identite()
        reponse = Client().get("/admin/login/")
        self.assertContains(reponse, "Réseau Test")
        self.assertNotContains(reponse, "Django administration")

    def test_admin_affiche_le_nom_du_reseau(self):
        _identite()
        reponse = _superuser().get("/admin/")
        self.assertContains(reponse, "Réseau Test")
```

- [x] **Step 2: Lancer les tests (RED)**

Run: `./env/bin/python manage.py test identite -v 2`
Expected: FAIL — l'admin affiche « Django administration ».

- [x] **Step 3: Implémenter**

Créer `templates/admin/base_site.html` :

```html
{% extends "admin/base.html" %}
{% load i18n %}

{% block title %}{% if subtitle %}{{ subtitle }} | {% endif %}{{ title }} | {{ identite.nom|default:"MySIGB" }}{% endblock %}

{% block branding %}
<div id="site-name"><a href="{% url 'admin:index' %}">{{ identite.nom|default:"MySIGB" }}</a></div>
{% if user.is_anonymous %}
  {% include "admin/color_theme_toggle.html" %}
{% endif %}
{% endblock %}

{% block nav-global %}{% endblock %}
```

Ne jamais faire `{% extends "admin/base_site.html" %}` dans ce fichier.

- [x] **Step 4: Relancer les tests (GREEN)**

Run: `./env/bin/python manage.py test identite -v 2`
Expected: PASS.

- [x] **Step 5: Commit**

```bash
git add templates/admin/base_site.html identite/tests.py
git commit -m "feat(identite): marque du réseau dans l'admin Django"
```

### Task 8 : Tailwind, style du champ fichier et responsive

**Files:**
- Modify: `assets/css/input.css`, `static/css/app.css`, éventuellement `templates/base.html`, `home/templates/home/index.html`, `changelog/templates/changelog/index.html`

- [x] **Step 1: Ajouter la source et le style du fichier**

Dans `assets/css/input.css`, ajouter `@source "../../identite/templates";` avec les autres sources, puis dans `@layer base` :

```css
input[type="file"] {
  @apply mt-1 block w-full text-sm text-gray-600 file:mr-4 file:rounded-lg file:border-0 file:bg-blue-50 file:px-4 file:py-2 file:text-sm file:font-semibold file:text-blue-700 hover:file:bg-blue-100;
}
```

- [x] **Step 2: Rebuilder le CSS**

Run: `npm run build:css`
Expected: `static/css/app.css` mis à jour, sans erreur.

- [x] **Step 3: Vérifier le rendu et les décalages**

Lancer `./env/bin/python manage.py runserver`, puis vérifier dans le navigateur :

- `/administration/personnalisation/` en superuser : formulaire, aperçu, case de suppression.
- `/comptes/connexion/` anonyme avec logo : logo visible, pas de redirection.
- `/comptes/mot-de-passe/` avec `force_password_change=True` et logo : logo visible.
- `/` : header avec logo/nom/accroche, footer, sidebar sticky, mobile 390 px.
- `/admin/login/` : nom du réseau.

Si le header dépasse 112 px, remplacer `top-28` par `top-32` dans `templates/base.html` et les `scroll-mt-28` par `scroll-mt-32` dans `home/index.html` et `changelog/index.html`.

- [x] **Step 4: Commit**

```bash
git add assets/css/input.css static/css/app.css templates/ home/templates/ changelog/templates/
git commit -m "style(identite): build Tailwind et responsive du header"
```

### Task 9 : Documentation et vérification finale

**Files:**
- Modify: `README.md`, `AGENTS.md`, `COMMANDES.md`, `workflow/017-identite-reseau/plan.md`

- [x] **Step 1: Mettre à jour la documentation**

- `README.md` : ajouter `identite/` à la structure, mentionner la page superuser et `media/`.
- `AGENTS.md` : ajouter l'app `identite`, la page `/administration/personnalisation/`, les tests `identite`, la notion de superuser et les médias.
- `COMMANDES.md` : ajouter `./env/bin/python manage.py test identite`, la section médias/Pillow et le dépannage « logo cassé » (fichier présent dans `media/identite/`, `MEDIA_ROOT` lisible, exemptions middlewares).
- `workflow/017-identite-reseau/plan.md` : cocher les tâches, remplir « Fait » et « Vérification ».

- [x] **Step 2: Vérifications finales**

```bash
./env/bin/python manage.py check
./env/bin/python manage.py test
./env/bin/python manage.py makemigrations --check --dry-run
npm run build:css
git diff --check
```

Expected: `check` 0 problème ; tous les tests PASS ; aucune migration manquante ; build CSS OK ; aucun problème de whitespace.

- [x] **Step 3: Commit final**

```bash
git add README.md AGENTS.md COMMANDES.md workflow/017-identite-reseau/plan.md
git commit -m "docs(identite): documenter la personnalisation du réseau"
```

## Fait

- App `identite` créée : modèle singleton `IdentiteReseau` (`nom`, `accroche`,
  `description`, `logo`, `modifie_le`), migration initiale et migration de
  seed (`pk=1`), `charger()` avec `get_or_create` de secours.
- Context processor global `identite` ; `MEDIA_URL` / `MEDIA_ROOT` ; meta
  description dans `base.html`.
- Page `/administration/personnalisation/` (`identite:personnalisation`) :
  `login_required`, 403 pour le staff non-superuser, formulaire texte et logo,
  messages de succès, date de dernière modification.
- Logo : `ImageField` + Pillow 13.0.0, validation PNG/JPEG/WebP et 2 Mo,
  aperçu, remplacement et suppression avec nettoyage de l'ancien fichier.
- Middlewares : `/media/identite/` exempté de la connexion obligatoire et du
  changement de mot de passe forcé ; le reste de `/media/` reste protégé.
- Navigation : support `superuser_only`, lien Personnalisation dans le module
  Administration, carte dédiée sur `/administration/`.
- Identité dynamique dans le titre, le header, le footer, l'accueil, la
  connexion, les fiches comptes, le catalogue, le suivi et l'admin Django.
  Plus aucune occurrence de « MySIGB » dans les gabarits utilisateur ; le
  fallback de l'admin Django est conservé.
- Header : logo ou icône livre de repli, nom en avant, accroche masquée si
  vide ; footer : description masquée si vide, copyright avec le nom.
- Tailwind : source `identite/templates`, style du champ fichier, CSS compilé
  `static/css/app.css` (72 Ko).
- Documentation : README, AGENTS.md, COMMANDES.md (tests, médias, Pillow,
  dépannage logo).
- Ajustement : le budget du test anti-N+1 du catalogue passe de 7 à 8 requêtes
  à cause du context processor d'identité (une requête PK par page).

## Vérification

- `./env/bin/python manage.py check` : 0 problème.
- `./env/bin/python manage.py test` : 125/125 OK.
- `./env/bin/python manage.py makemigrations --check --dry-run` : aucune
  modification détectée.
- `npm run build:css` : OK (Tailwind 4.3.5, `static/css/app.css` 72 Ko).
- `git diff --check` : aucun problème.
- Rendu vérifié dans Chromium : connexion desktop 1440 px et mobile 390 px,
  accueil authentifié desktop/mobile, page Personnalisation, admin Django.
  Header, sidebar sticky, formulaire et footer conformes ; aucun décalage
  bloquant.
- Tests manuels des droits : superuser 200, staff non-superuser 403, anonyme
  redirigé vers la connexion.

## Relecture finale (après merge)

Trois points importants signalés par le relecteur indépendant, corrigés avec
tests de régression :

- **Formulaire invalide** : la vue n'expose plus l'instance mutée par le
  formulaire ; le header et l'aperçu utilisent l'identité persistée du context
  processor. Tests : aperçu du logo enregistré après erreur, absence d'aperçu
  quand aucun logo n'est enregistré.
- **Traversée de l'exemption média** : helper `_est_media_identite()` qui
  normalise le chemin (`posixpath.normpath` + `unquote`) et dérive le préfixe
  de `MEDIA_URL`. `/media/identite/../autre` et `/media/identite2/` restent
  protégés. Documentation : ne servir que `/media/identite/` en production.
- **Couverture du logo** : ajout des tests JPEG/WebP, BMP/TIFF, contenu
  invalide, conservation du logo lors d'une édition texte, nouveau logo +
  suppression, nettoyage de l'ancien fichier, nom trop long en base, nom
  nettoyé, meta description absente, icône de repli, superuser non-staff,
  titres Exemplaires/notice/Suivi détail/Personnalisation.

Vérification ciblée : `./env/bin/python manage.py test identite
accounts.tests_acces.MediasIdentiteAccessiblesTest` → **44/44 OK**.

Minors différés (non bloquants) : suppression du fichier avant l'écriture en
base (le `on_commit` suffirait), fallback « MySIGB » dans l'admin, message SVG
peu explicite, variante JPEG « MPO », métadonnées EXIF du logo, double requête
PK sur la page d'édition, nom du footer sans troncature.

Note : la suite complète est actuellement rouge à cause de modifications non
commitées d'autres chantiers (018 accessibilité, 019 sécurité comptes) présentes
dans l'arbre de travail ; elles ne font pas partie de cette demande et n'ont
pas été commitées.
