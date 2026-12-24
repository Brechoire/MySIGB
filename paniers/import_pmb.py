"""Reprise PMB des paniers : normalisation, suggestions et validation."""
from __future__ import annotations

import html
import re
import unicodedata
from collections import defaultdict

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from accounts.models import Compte
from catalogue.models import Exemplaire

from .models import (
    LigneExemplaire,
    MotifProprietairePMB,
    Panier,
    PanierPMBEnAttente,
    PartagePanier,
    ProvenancePanier,
    RolePanier,
    TypePanier,
)

BALISE_HTML_RE = re.compile(r"<[^>]+>")


def texte_affichable(valeur, *, max_length: int | None = None) -> str:
    """Retire le balisage HTML et normalise les espaces d'un libellé PMB."""
    texte = html.unescape(str(valeur or ""))
    texte = BALISE_HTML_RE.sub(" ", texte)
    texte = texte.replace("\xa0", " ")
    texte = re.sub(r"[ \t\r\f\v]+", " ", texte)
    texte = texte.strip()
    if max_length is not None:
        texte = texte[:max_length]
    return texte


def commentaire_affichable(valeur) -> str:
    """Retire le balisage HTML du commentaire en conservant ses lignes."""
    texte = html.unescape(str(valeur or ""))
    texte = BALISE_HTML_RE.sub(" ", texte)
    texte = texte.replace("\xa0", " ")
    lignes = [re.sub(r"[ \t]+", " ", ligne).strip() for ligne in texte.splitlines()]
    return "\n".join(ligne for ligne in lignes if ligne).strip()


def normaliser_nom(valeur) -> str:
    """Normalise un nom pour le rapprochement création PMB / compte local."""
    texte = texte_affichable(valeur)
    texte = texte.replace("’", "'").replace("‘", "'")
    texte = unicodedata.normalize("NFKD", texte)
    texte = texte.encode("ascii", "ignore").decode("ascii")
    texte = texte.casefold()
    return re.sub(r"\s+", " ", texte).strip()


def index_proprietaires(comptes) -> tuple[dict[str, set[int]], dict[int, Compte]]:
    """Index des noms complets (prénom nom et nom prénom) des comptes."""
    index: dict[str, set[int]] = defaultdict(set)
    par_id: dict[int, Compte] = {}
    for compte in comptes:
        if compte.is_superuser:
            continue
        par_id[compte.pk] = compte
        for premier, second in (
            (compte.first_name, compte.last_name),
            (compte.last_name, compte.first_name),
        ):
            nom = normaliser_nom(f"{premier or ''} {second or ''}")
            if nom:
                index[nom].add(compte.pk)
    return index, par_id


def suggerer_proprietaire(
    libelle,
    index: dict[str, set[int]],
    par_id: dict[int, Compte],
) -> tuple[Compte | None, str]:
    """Propose un propriétaire unique actif ou le motif d'absence de choix."""
    nom = normaliser_nom(libelle)
    if not nom:
        return None, MotifProprietairePMB.VIDE.value
    identifiants = index.get(nom, set())
    if not identifiants:
        return None, MotifProprietairePMB.INTROUVABLE.value
    if len(identifiants) > 1:
        return None, MotifProprietairePMB.AMBIGU.value
    compte = par_id.get(next(iter(identifiants)))
    if compte is None:
        return None, MotifProprietairePMB.INTROUVABLE.value
    if not compte.is_active:
        return None, MotifProprietairePMB.INACTIF.value
    return compte, MotifProprietairePMB.PROPOSE.value


def proposer_comptes_autorises(
    autorisations,
    comptes_par_legacy: dict[int, Compte],
    *,
    exclure_id: int | None = None,
    autorisations_all: bool = False,
    tous_comptes_actifs=None,
) -> tuple[list[int], int, int]:
    """Résout les comptes autorisés PMB en identifiants locaux actifs.

    Retourne ``(comptes_proposes, inconnus, inactifs)``. Les superusers sont
    ignorés comme destinataires de partage.
    """
    comptes_proposes: list[int] = []
    inconnus: set[int] = set()
    inactifs: set[int] = set()

    if autorisations_all:
        candidats = list(tous_comptes_actifs or ())
    else:
        identifiants: set[int] = set()
        for jeton in str(autorisations or "").replace(",", " ").split():
            try:
                identifiant = int(jeton)
            except (TypeError, ValueError):
                continue
            if identifiant > 0:
                identifiants.add(identifiant)
        candidats = []
        for identifiant in sorted(identifiants):
            compte = comptes_par_legacy.get(identifiant)
            if compte is None:
                inconnus.add(identifiant)
            elif compte.is_superuser:
                continue
            elif not compte.is_active:
                inactifs.add(identifiant)
            else:
                candidats.append(compte)

    for compte in candidats:
        if not compte.is_active or compte.is_superuser:
            continue
        if exclure_id is not None and compte.pk == exclure_id:
            continue
        if compte.pk not in comptes_proposes:
            comptes_proposes.append(compte.pk)

    return comptes_proposes, len(inconnus), len(inactifs)


def roles_partages_valides(attente: PanierPMBEnAttente) -> list[dict]:
    """Comptes proposés actifs avec le rôle Contributeur par défaut."""
    ids = {
        int(valeur)
        for valeur in (attente.comptes_proposes or [])
        if isinstance(valeur, (int, str)) and str(valeur).isdigit()
    }
    comptes = {
        compte.pk: compte
        for compte in Compte.objects.filter(
            pk__in=ids,
            is_active=True,
            is_superuser=False,
        ).only("pk", "username", "first_name", "last_name")
    }
    return [
        {
            "compte": comptes[compte_id],
            "role": RolePanier.CONTRIBUTEUR.value,
        }
        for compte_id in sorted(ids)
        if compte_id in comptes
    ]


@transaction.atomic
def valider_attente_pmb(
    attente: PanierPMBEnAttente,
    proprietaire: Compte,
    roles_par_compte: dict[int, str] | None = None,
) -> Panier:
    """Transforme une attente complète en panier local et provenance unique."""
    if (
        proprietaire is None
        or not getattr(proprietaire, "is_active", False)
        or getattr(proprietaire, "is_superuser", False)
    ):
        raise ValidationError("Choisissez un compte propriétaire actif.")
    pk_attente = attente.pk
    try:
        attente = PanierPMBEnAttente.objects.select_for_update().get(
            pk=pk_attente
        )
    except PanierPMBEnAttente.DoesNotExist as exc:
        raise ValidationError(
            "Ce panier PMB n'est plus en attente de validation."
        ) from exc
    if not attente.complet or attente.references_manquantes:
        raise ValidationError(
            "Ce panier PMB est incomplet : des références d’exemplaires sont "
            "introuvables."
        )
    if ProvenancePanier.objects.filter(
        source=attente.source, legacy_id=attente.legacy_id
    ).exists():
        raise ValidationError("Ce panier PMB a déjà été importé.")

    lignes_brutes = list(attente.lignes or [])
    legacy_ids: list[int] = []
    for entree in lignes_brutes:
        try:
            legacy = int(entree["legacy_expl_id"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValidationError(
                "Une ligne du panier PMB est invalide."
            ) from exc
        if legacy <= 0:
            raise ValidationError("Une ligne du panier PMB est invalide.")
        legacy_ids.append(legacy)
    if len(set(legacy_ids)) != len(legacy_ids):
        raise ValidationError("Le panier PMB contient des lignes en double.")
    exemplaires = {
        exemplaire.legacy_expl_id: exemplaire
        for exemplaire in Exemplaire.objects.filter(
            legacy_expl_id__in=legacy_ids
        ).only("pk", "legacy_expl_id")
    }
    if len(exemplaires) != len(legacy_ids):
        raise ValidationError(
            "Des exemplaires référencés par ce panier PMB sont introuvables."
        )

    roles_par_compte = roles_par_compte or {}
    maintenant = timezone.now()
    panier = Panier.objects.create(
        proprietaire=proprietaire,
        type=TypePanier.EXEMPLAIRES,
        nom=attente.nom,
        commentaire=attente.commentaire,
    )
    lignes = []
    for entree in lignes_brutes:
        legacy = int(entree["legacy_expl_id"])
        pointe = bool(entree.get("pointe"))
        lignes.append(
            LigneExemplaire(
                panier=panier,
                exemplaire=exemplaires[legacy],
                ajoute_par=proprietaire,
                pointe=pointe,
                pointe_par=None,
                pointe_le=maintenant if pointe else None,
            )
        )
    LigneExemplaire.objects.bulk_create(lignes)

    partages = []
    comptes_partage = {
        compte.pk: compte
        for compte in Compte.objects.filter(
            pk__in=[
                int(compte_id)
                for compte_id, role in roles_par_compte.items()
                if role and str(compte_id).isdigit()
            ],
            is_active=True,
            is_superuser=False,
        )
    }
    for compte_id, role in roles_par_compte.items():
        if not role:
            continue
        if role not in RolePanier.values:
            raise ValidationError("Rôle de partage invalide.")
        try:
            compte_pk = int(compte_id)
        except (TypeError, ValueError) as exc:
            raise ValidationError("Compte de partage invalide.") from exc
        if compte_pk == proprietaire.pk:
            continue
        compte = comptes_partage.get(compte_pk)
        if compte is None:
            raise ValidationError(
                "Un compte de partage est introuvable ou inactif."
            )
        partages.append(
            PartagePanier(panier=panier, role=role, compte=compte)
        )
    PartagePanier.objects.bulk_create(partages)
    ProvenancePanier.objects.create(
        source=attente.source,
        legacy_id=attente.legacy_id,
        panier=panier,
    )
    attente.delete()
    return panier
