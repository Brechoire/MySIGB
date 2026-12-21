"""Gestion locale des accès lecteurs. Aucun accès aux comptes des agents."""
import secrets
from datetime import timedelta
from smtplib import SMTPException
from urllib.parse import urlencode

from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.hashers import make_password
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.mail import send_mail
from django.core.validators import validate_email
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters, sensitive_variables
from django.views.decorators.http import require_POST
from django_ratelimit.decorators import ratelimit

from acces.regles import utilisateur_peut_voir_vue

from .forms import ModifierAdherentForm
from .models import AccesOpac, Adherent
from .services import url_retour_sure


class MotDePasseForm(forms.Form):
    required_css_class = "required"
    nouveau = forms.CharField(
        label="Nouveau mot de passe OPAC", strip=False, max_length=128,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        help_text="Au moins 8 caractères. Évitez les mots de passe courants ou entièrement numériques.",
    )
    confirmation = forms.CharField(
        label="Confirmer le mot de passe", strip=False, max_length=128,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    def clean_nouveau(self):
        valeur = self.cleaned_data["nouveau"]
        validate_password(valeur)
        return valeur

    def clean(self):
        donnees = super().clean()
        if donnees.get("nouveau") and donnees.get("confirmation") != donnees["nouveau"]:
            self.add_error("confirmation", "Les deux mots de passe doivent correspondre.")
        return donnees


class ActivationForm(MotDePasseForm):
    code = forms.CharField(
        label="Code temporaire reçu par e-mail", max_length=64,
        widget=forms.PasswordInput(attrs={"autocomplete": "one-time-code"}),
    )
    field_order = ["code", "nouveau", "confirmation"]


def _empreinte(code):
    return salted_hmac("adherents.opac", code, algorithm="sha256").hexdigest()


@sensitive_variables()
def envoyer_code(adherent):
    try:
        validate_email(adherent.mail)
    except ValidationError:
        return "Renseignez une adresse e-mail valide avant l’envoi."
    if settings.EMAIL_BACKEND.endswith(("console.EmailBackend", "filebased.EmailBackend")):
        return "Envoi désactivé sur ce serveur. Configurez le service e-mail."
    origine = settings.OPAC_URL_PUBLIQUE
    if not origine.startswith("https://"):
        return "Configurez l’adresse publique HTTPS du service OPAC."
    code = secrets.token_urlsafe(24)
    url = origine + reverse("adherents:activation")
    try:
        resultat = send_mail(
            "Choisissez votre mot de passe OPAC",
            f"Pour définir votre mot de passe, ouvrez {url}\n\n"
            f"Code temporaire à usage unique (30 minutes) : {code}\n\n"
            "Si vous n’avez pas demandé ce changement, ignorez cet e-mail.",
            settings.DEFAULT_FROM_EMAIL, [adherent.mail],
        )
    except (OSError, SMTPException, ValueError):
        resultat = 0
    if resultat != 1:
        return "Envoi impossible. Vérifiez la configuration ou réessayez plus tard."
    AccesOpac.objects.update_or_create(
        adherent=adherent,
        defaults={"empreinte": _empreinte(code), "expiration": timezone.now() + timedelta(minutes=30)},
    )
    return None


def _url_detail_avec_retour(empr_id, retour_url):
    url = reverse("adherents:detail", args=[empr_id])
    if retour_url:
        return f"{url}?{urlencode({'next': retour_url})}"
    return url


@sensitive_post_parameters()
@never_cache
@require_POST
@ratelimit(key="user", rate="20/m", method="POST")
def gerer_opac(request, empr_id):
    if not utilisateur_peut_voir_vue(request.user, "adherents:detail"):
        raise PermissionDenied
    if not utilisateur_peut_voir_vue(request.user, "adherents:modifier"):
        raise PermissionDenied
    adherent = get_object_or_404(Adherent, legacy_empr_id=empr_id)
    retour_url = url_retour_sure(request, reverse("adherents:index"))
    if not adherent.identifiant_opac:
        messages.error(request, "Identifiant OPAC manquant.")
    elif request.POST.get("action") == "envoyer":
        erreur = envoyer_code(adherent)
        if erreur:
            messages.error(request, erreur)
        else:
            messages.success(request, "Code temporaire envoyé. Il est valable 30 minutes.")
    elif request.POST.get("action") == "modifier":
        form = MotDePasseForm(request.POST)
        if not form.is_valid():
            return render(
                request,
                "adherents/modifier.html",
                {
                    "adherent": adherent,
                    "form": ModifierAdherentForm(instance=adherent),
                    "form_opac": form,
                    "retour_url": retour_url,
                },
            )
        AccesOpac.objects.update_or_create(
            adherent=adherent,
            defaults={"mot_de_passe": make_password(form.cleaned_data["nouveau"]),
                      "empreinte": None, "expiration": None},
        )
        messages.success(request, "Mot de passe OPAC modifié.")
    return redirect(_url_detail_avec_retour(empr_id, retour_url))


@sensitive_post_parameters()
@never_cache
@ratelimit(key="ip", rate="10/m", method="POST")
def activation(request):
    form = ActivationForm(request.POST if request.method == "POST" else None)
    if form.is_valid():
        # Mise à jour conditionnelle atomique : une seule utilisation, même en concurrence.
        changements = AccesOpac.objects.filter(
            empreinte=_empreinte(form.cleaned_data["code"]), expiration__gt=timezone.now(),
        ).update(mot_de_passe=make_password(form.cleaned_data["nouveau"]),
                 empreinte=None, expiration=None)
        if changements:
            messages.success(request, "Votre mot de passe OPAC a été enregistré.")
            return redirect("adherents:activation")
        form.add_error("code", "Ce code est invalide ou expiré. Demandez un nouveau code.")
    return render(request, "adherents/mot_de_passe.html", {"form": form})
