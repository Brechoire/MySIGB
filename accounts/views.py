"""Vues de connexion (habillage FR des vues d'authentification Django)."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import PasswordChangeView
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.decorators import method_decorator
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

from acces.decorateurs import superuser_requis
from accounts.forms import LocalisationsComptesForm, MotDePasseChangeForm
from accounts.models import Compte, Preferences
from catalogue.models import Site


@login_required
@require_POST
def couleurs(request):
    """Préférence du seul compte connecté, indépendante des droits sur les modules."""
    choix = request.POST.get("palette")
    if choix in ("standard", "inverse"):
        Compte.objects.filter(pk=request.user.pk).update(inverser_couleurs=choix == "inverse")
    retour = request.POST.get("next", "")
    if retour.startswith("/") and url_has_allowed_host_and_scheme(retour, allowed_hosts=set()):
        return redirect(retour)
    return redirect("home:index")


# Aides en français simple pour la fiche compte. Le `help_text` des modèles
# reste la source de vérité technique (« Reprend PMB users.… ») ; ces textes
# expliquent ce que la valeur change concrètement pour l'agent.
AIDES_COMPTE = {
    "langue": "Langue d'interface de l'agent, reprise de PMB (par exemple « fr_FR » devient « fr »).",
    "site": "Localisation de rattachement : limite les retards du compte à cette localisation et la propose par défaut dans la recherche emprunteur ; vide, toutes les localisations.",
    "est_actif": "Un compte inactif ne peut plus se connecter, mais reste conservé pour l'historique.",
    "est_staff": "Compte d'une structure (médiathèque, portage à domicile, …) : signale l'appartenance à une structure. N'accorde aucun droit d'administration ; les pages accessibles dépendent des groupes.",
    "est_superuser": "Administrateur principal : tous les droits, y compris la zone Administration, la gestion des comptes et des groupes, et la personnalisation du réseau.",
    "force_password_change": "« Oui » après un import ou une réinitialisation : l'agent devra choisir un nouveau mot de passe à sa prochaine connexion.",
    "legacy_userid": "Identifiant d'origine dans PMB (colonne userid). Conservé pour la traçabilité, jamais réutilisé comme clé.",
    "legacy_rights": "Nombre conservé pour l'audit de la reprise PMB. Il n'a aucun effet : seuls les groupes et permissions Django comptent.",
}

AIDES_PREFERENCES = {
    "nb_per_page_search": "Nombre de résultats affichés par page dans l'écran de recherche.",
    "nb_per_page_select": "Nombre de résultats affichés par page dans l'écran de sélection.",
    "nb_per_page_gestion": "Nombre de résultats affichés par page dans l'écran de gestion.",
    "param_popup_ticket": "Si oui, le ticket de prêt s'ouvre dans une fenêtre surgissante.",
    "param_sounds": "Si oui, des sons confirment les actions (prêt, retour, erreur).",
    "param_rfid_activate": "Si oui, la lecture RFID est proposée sur ce poste.",
    "param_chat_activate": "Si oui, la messagerie interne est disponible.",
    "param_licence": "Indique si l'agent a accepté la licence d'utilisation.",
    "deflt_notice_statut": "Statut appliqué par défaut à la création d'une notice.",
    "deflt_notice_statut_analysis": "Statut de dépouillement proposé par défaut.",
    "deflt_integration_notice_statut": "Statut d'intégration proposé par défaut.",
    "xmlta_indexation_lang": "Langue utilisée par défaut pour l'indexation.",
    "deflt_docs_type": "Type de document proposé par défaut à la création d'un exemplaire.",
    "deflt_serials_docs_type": "Type de périodique proposé par défaut.",
    "deflt_lenders": "Prêteur proposé par défaut (0 signifie aucun).",
    "deflt_styles": "Feuille de style proposée par défaut.",
    "deflt_docs_statut": "Statut d'exemplaire proposé par défaut.",
    "deflt_docs_codestat": "Code statistique proposé par défaut pour les exemplaires.",
    "value_deflt_lang": "Code langue proposé par défaut en catalogage (par exemple « fre » pour le français).",
    "value_deflt_fonction": "Code fonction d'auteur proposé par défaut (070 signifie auteur).",
    "value_deflt_relation": "Type de relation proposé par défaut entre notices.",
    "value_deflt_relation_serial": "Type de relation proposé par défaut pour les périodiques.",
}


def _champ_preference(prefs, nom):
    """Construit la ligne d'affichage d'une préférence (jamais de secret)."""
    champ = Preferences._meta.get_field(nom)
    valeur = getattr(prefs, nom)
    if isinstance(valeur, bool):
        valeur_affichee = "Oui" if valeur else "Non"
    elif valeur in (None, ""):
        valeur_affichee = "—"
    else:
        valeur_affichee = str(valeur)
    return {
        "nom": nom,
        "libelle": champ.verbose_name,
        "valeur_affichee": valeur_affichee,
        "est_bool": isinstance(valeur, bool),
        "est_vrai": valeur is True,
        "est_vide": valeur in (None, ""),
        "aide": AIDES_PREFERENCES.get(nom, champ.help_text),
        "ancre_id": f"tt-{nom}",
    }


@method_decorator(never_cache, name="dispatch")
class MotDePasseChangeView(PasswordChangeView):
    """Changement de mot de passe qui lève le forçage une fois réussi.

    ``never_cache`` : la page véhicule des secrets et des données
    personnelles (``data-*``) — elle ne doit jamais finir dans le cache
    disque du navigateur, notamment sur poste partagé. La vue mère applique
    déjà ``sensitive_post_parameters``, ``csrf_protect`` et ``login_required``.
    """

    form_class = MotDePasseChangeForm

    def form_valid(self, form):
        reponse = super().form_valid(form)
        self.request.user.force_password_change = False
        self.request.user.save(update_fields=["force_password_change"])
        return reponse


@superuser_requis
def detail(request, username):
    """Fiche d'un compte (superusers uniquement). N'affiche aucun secret."""
    compte = get_object_or_404(Compte.objects.select_related("site"), username=username)
    prefs, _ = Preferences.objects.get_or_create(compte=compte)
    groupes_compte = list(compte.groups.order_by("name").values_list("name", flat=True))
    groupes = {
        "Pagination": ("nb_per_page_search", "nb_per_page_select", "nb_per_page_gestion"),
        "Affichage": (
            "param_popup_ticket", "param_sounds", "param_rfid_activate",
            "param_chat_activate", "param_licence",
        ),
        "Catalogage": (
            "deflt_notice_statut", "deflt_notice_statut_analysis",
            "deflt_integration_notice_statut", "xmlta_indexation_lang",
            "deflt_docs_type", "deflt_serials_docs_type", "deflt_lenders",
            "deflt_styles", "deflt_docs_statut", "deflt_docs_codestat",
            "value_deflt_lang", "value_deflt_fonction", "value_deflt_relation",
            "value_deflt_relation_serial",
        ),
    }
    sections = []
    for titre, noms in groupes.items():
        champs = [_champ_preference(prefs, nom) for nom in noms]
        if titre == "Pagination":
            resume = (
                f"{prefs.nb_per_page_search} / {prefs.nb_per_page_select} / "
                f"{prefs.nb_per_page_gestion} par page"
            )
        elif titre == "Affichage":
            actives = sum(1 for champ in champs if champ["est_vrai"])
            resume = f"{actives} option{'s' if actives > 1 else ''} activée{'s' if actives > 1 else ''} sur {len(champs)}"
        else:
            resume = f"{len(champs)} réglages par défaut"
        sections.append({"titre": titre, "resume": resume, "champs": champs})
    if compte.get_full_name().strip():
        nom_affiche = compte.get_full_name()
    else:
        nom_affiche = f"@{compte.username}"
    if compte.is_superuser:
        role = "Administrateur"
    elif compte.is_staff:
        role = "Structure"
    else:
        role = "Agent"
    return render(
        request,
        "accounts/detail.html",
        {
            "compte": compte,
            "sections": sections,
            "nom_affiche": nom_affiche,
            "role": role,
            "aides_compte": AIDES_COMPTE,
            "groupes_compte": groupes_compte,
        },
    )


@superuser_requis
@require_http_methods(["GET", "POST"])
def localisations_comptes(request):
    """Associer les comptes agents à une localisation (superusers uniquement)."""
    sites = list(Site.objects.only("pk", "libelle").order_by("libelle"))
    comptes = list(
        Compte.objects.filter(is_superuser=False)
        .select_related("site")
        .prefetch_related("groups")
        .order_by("username")
    )
    if request.method == "POST":
        form = LocalisationsComptesForm(
            request.POST, comptes=comptes, sites=sites
        )
        if form.is_valid():
            modifies = form.enregistrer()
            if modifies == 1:
                messages.success(
                    request, "La localisation de 1 compte a été mise à jour."
                )
            elif modifies > 1:
                messages.success(
                    request,
                    f"La localisation de {modifies} comptes a été mise à jour.",
                )
            else:
                messages.info(request, "Aucune localisation n’a été modifiée.")
            return redirect("accounts_admin:localisations")
    else:
        form = LocalisationsComptesForm(comptes=comptes, sites=sites)
    return render(
        request,
        "accounts/administration_localisations.html",
        {
            "form": form,
            "lignes": form.lignes_pour_gabarit(),
            "nb_comptes": len(comptes),
            "nb_sites": len(sites),
        },
    )
