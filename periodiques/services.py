"""Services de la circulation des périodiques.

Portée de localisation, filtres, classement, scan et transitions de suivi.
Toutes les actions valident la sélection complète avant d'écrire et s'exécutent
dans une transaction atomique : aucune modification partielle en cas d'erreur.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta

from django.db import transaction
from django.db.models import Case, F, IntegerField, Prefetch, QuerySet, Value, When
from django.utils import timezone

from catalogue.models import Notice, Site

from .models import Abonnement, EtapeCirculation, ExemplaireCirculation

PAR_PAGE = 20


class ErreurCirculation(Exception):
    """Erreur métier présentable à l'utilisateur."""


def site_impose_pour(compte) -> int | None:
    """Localisation imposée : celle du compte non-superuser, sinon toutes."""
    if compte is None or not getattr(compte, "is_authenticated", False):
        return None
    if getattr(compte, "is_superuser", False):
        return None
    return getattr(compte, "site_id", None)


@dataclass(frozen=True)
class FiltresCirculation:
    """Critères validés de la liste des documents en circulation."""

    site: int | None
    abonnements: tuple[int, ...]
    periodiques: tuple[int, ...]
    sites: list[Site]
    abonnements_options: list[Abonnement]
    periodiques_options: list[Notice]
    site_impose: int | None

    def nb_filtres_actifs(self) -> int:
        return (
            int(self.site is not None and self.site_impose is None)
            + int(bool(self.abonnements))
            + int(bool(self.periodiques))
        )


def _id_valide(valeur, identifiants):
    try:
        identifiant = int(valeur)
    except (TypeError, ValueError):
        return None
    return identifiant if identifiant in identifiants else None


def _ids_valides(valeurs, identifiants):
    resultat = []
    for valeur in valeurs:
        identifiant = _id_valide(valeur, identifiants)
        if identifiant is not None and identifiant not in resultat:
            resultat.append(identifiant)
    return tuple(resultat)


def lire_filtres(request) -> FiltresCirculation:
    """Lit et valide les filtres GET dans le périmètre de localisation."""
    site_impose = site_impose_pour(request.user)
    tous_les_sites = list(Site.objects.only("pk", "libelle"))
    if site_impose is not None:
        sites = [site for site in tous_les_sites if site.pk == site_impose]
        site = site_impose
    else:
        sites = tous_les_sites
        site = _id_valide(
            request.GET.get("site"), {site_courant.pk for site_courant in sites}
        )

    abonnements_qs = (
        Abonnement.objects.filter(
            actif=True, listes_circulation__isnull=False
        )
        .select_related("periodique", "site")
        .distinct()
    )
    if site_impose is not None:
        abonnements_qs = abonnements_qs.filter(site_id=site_impose)
    abonnements_options = list(abonnements_qs.order_by("nom", "pk"))

    conditions_periodiques = {
        "abonnements_periodiques__actif": True,
        "abonnements_periodiques__listes_circulation__isnull": False,
    }
    if site_impose is not None:
        conditions_periodiques["abonnements_periodiques__site_id"] = site_impose
    periodiques_qs = Notice.objects.filter(**conditions_periodiques)
    periodiques_options = list(
        periodiques_qs.distinct().order_by("titre", "legacy_notice_id")
    )

    return FiltresCirculation(
        site=site,
        abonnements=_ids_valides(
            request.GET.getlist("abonnements"),
            {abonnement.pk for abonnement in abonnements_options},
        ),
        periodiques=_ids_valides(
            request.GET.getlist("periodiques"),
            {periodique.pk for periodique in periodiques_options},
        ),
        sites=sites,
        abonnements_options=abonnements_options,
        periodiques_options=periodiques_options,
        site_impose=site_impose,
    )


def _documents_base() -> QuerySet[ExemplaireCirculation]:
    return ExemplaireCirculation.objects.select_related(
        "exemplaire__bulletin__notice",
        "exemplaire__site",
        "liste__abonnement__periodique",
        "liste__abonnement__site",
    ).prefetch_related(
        Prefetch(
            "etapes",
            queryset=EtapeCirculation.objects.select_related(
                "destinataire__adherent"
            ).order_by("ordre", "pk"),
        ),
        "liste__destinataires__adherent",
    )


def _filtrer_localisation(documents, filtres: FiltresCirculation):
    site = (
        filtres.site_impose
        if filtres.site_impose is not None
        else filtres.site
    )
    if site:
        return documents.filter(exemplaire__site_id=site)
    return documents


def filtrer_documents(filtres: FiltresCirculation):
    """Applique localisation, abonnements, périodiques et l'ordre d'affichage."""
    documents = _documents_base().filter(
        exemplaire__bulletin__isnull=False,
        exemplaire__bulletin__notice__isnull=False,
    )
    documents = _filtrer_localisation(documents, filtres)
    if filtres.abonnements:
        documents = documents.filter(
            liste__abonnement_id__in=filtres.abonnements
        )
    if filtres.periodiques:
        documents = documents.filter(
            liste__abonnement__periodique_id__in=filtres.periodiques
        )
    groupe = Case(
        When(liste__sans_retour=True, then=Value(3)),
        When(
            etat=ExemplaireCirculation.Etat.A_FAIRE_CIRCULER,
            then=Value(1),
        ),
        default=Value(2),
        output_field=IntegerField(),
    )
    return documents.annotate(groupe_affichage=groupe).order_by(
        "groupe_affichage",
        F("exemplaire__bulletin__date").desc(nulls_last=True),
        "-exemplaire__bulletin__legacy_bulletin_id",
        "-pk",
    )


def grouper_documents(documents):
    """Regroupe des documents consécutifs par classement pour l'affichage."""
    sections = []
    for document in documents:
        cle = document.classement
        if not sections or sections[-1]["cle"] != cle:
            sections.append(
                {
                    "cle": cle,
                    "libelle": document.classement_libelle,
                    "documents": [],
                }
            )
        sections[-1]["documents"].append(document)
    return sections


def scanner_code_barres(code, filtres: FiltresCirculation):
    """Retrouve un exemplaire en circulation par son code-barres exact.

    Le scan ignore les filtres abonnement/périodique mais respecte la portée
    de localisation.
    """
    code = (code or "").strip()
    if not code:
        return None
    documents = _documents_base().filter(
        exemplaire__code_barres=code,
        exemplaire__bulletin__isnull=False,
        exemplaire__bulletin__notice__isnull=False,
    )
    documents = _filtrer_localisation(documents, filtres)
    return documents.first()


def _parser_selection(valeurs) -> list[int]:
    identifiants = []
    for valeur in valeurs:
        try:
            identifiant = int(str(valeur).strip())
        except (TypeError, ValueError) as exc:
            raise ErreurCirculation("Sélection invalide.") from exc
        if identifiant <= 0:
            raise ErreurCirculation("Sélection invalide.")
        if identifiant not in identifiants:
            identifiants.append(identifiant)
    if not identifiants:
        raise ErreurCirculation("Cochez au moins un bulletin.")
    return identifiants


def _selectionner(valeurs, filtres: FiltresCirculation):
    identifiants = _parser_selection(valeurs)
    documents = list(filtrer_documents(filtres).filter(pk__in=identifiants))
    if len(documents) != len(identifiants):
        raise ErreurCirculation(
            "Un ou plusieurs documents sélectionnés ne sont plus accessibles."
        )
    return identifiants, documents


def _dates_prevues(document, date_depart):
    destinataires = list(
        document.liste.destinataires.select_related("adherent").order_by(
            "ordre", "pk"
        )
    )
    if not destinataires:
        raise ErreurCirculation(
            "La liste de circulation ne comporte aucun destinataire."
        )
    date_courante = date_depart
    etapes = []
    for ordre, destinataire in enumerate(destinataires):
        duree = destinataire.duree_consultation
        if duree is None:
            duree = document.liste.duree_consultation
        date_prevue = date_courante + timedelta(days=max(0, duree or 0))
        etapes.append((destinataire, ordre, date_prevue))
        date_courante = date_prevue
    return etapes


def imprimer_documents(valeurs, filtres: FiltresCirculation):
    """Démarre si besoin la circulation puis retourne les documents à imprimer."""
    aujourdhui = timezone.localdate()
    with transaction.atomic():
        identifiants, documents = _selectionner(valeurs, filtres)
        for document in documents:
            if not document.etapes.all():
                _dates_prevues(document, document.date_debut or aujourdhui)
        for document in documents:
            if not document.etapes.all():
                document.date_debut = document.date_debut or aujourdhui
                document.etat = ExemplaireCirculation.Etat.EN_CIRCULATION
                document.save(
                    update_fields=["date_debut", "etat", "modifie_le"]
                )
                for destinataire, ordre, date_prevue in _dates_prevues(
                    document, document.date_debut
                ):
                    EtapeCirculation.objects.create(
                        exemplaire_circulation=document,
                        destinataire=destinataire,
                        ordre=ordre,
                        date_prevue=date_prevue,
                    )
            elif document.date_debut is None or (
                document.etat != ExemplaireCirculation.Etat.EN_CIRCULATION
            ):
                document.date_debut = document.date_debut or aujourdhui
                document.etat = ExemplaireCirculation.Etat.EN_CIRCULATION
                document.save(
                    update_fields=["date_debut", "etat", "modifie_le"]
                )
        return list(filtrer_documents(filtres).filter(pk__in=identifiants))


def retourner_documents(valeurs, filtres: FiltresCirculation):
    """Pointe l'étape courante et avance ou clôture chaque circulation."""
    aujourdhui = timezone.localdate()
    with transaction.atomic():
        _, documents = _selectionner(valeurs, filtres)
        if any(document.classement != "en_circulation" for document in documents):
            raise ErreurCirculation(
                "Seuls les bulletins en cours de circulation peuvent être "
                "retournés."
            )
        retournes = len(documents)
        clotures = 0
        for document in documents:
            etapes = list(document.etapes.all())
            courante = next(
                (etape for etape in etapes if etape.date_pointage is None),
                None,
            )
            if courante is None:
                raise ErreurCirculation(
                    "Aucune étape en cours pour ce bulletin."
                )
            courante.date_pointage = aujourdhui
            courante.save(update_fields=["date_pointage"])
            restantes = [
                etape
                for etape in etapes
                if etape.date_pointage is None and etape.pk != courante.pk
            ]
            if not restantes:
                document.delete()
                clotures += 1
    return retournes, clotures


def supprimer_documents(valeurs, filtres: FiltresCirculation) -> int:
    """Supprime les suivis de circulation sans retour sélectionnés."""
    with transaction.atomic():
        _, documents = _selectionner(valeurs, filtres)
        if any(
            document.classement != "sans_retour" for document in documents
        ):
            raise ErreurCirculation(
                "Seuls les bulletins en circulation sans retour peuvent être "
                "supprimés."
            )
        identifiants = [document.pk for document in documents]
        ExemplaireCirculation.objects.filter(pk__in=identifiants).delete()
    return len(identifiants)
