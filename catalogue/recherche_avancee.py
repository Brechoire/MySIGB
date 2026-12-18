"""Recherche avancée du catalogue : libellés, facettes et filtres."""
from __future__ import annotations

import calendar
import re
from dataclasses import dataclass
from datetime import date

from django.db import connection
from django.db.models import Count, Q

from .models import (
    Auteur,
    Categorie,
    Collection,
    Editeur,
    Exemplaire,
    Notice,
    NoticeCategorie,
    Responsabilite,
    Section,
    Serie,
    Site,
    SousCollection,
    StatutExemplaire,
    TypeDocument,
)
from .services import (
    TABLE_FTS,
    _etat_base,
    construire_expression_fts,
    rechercher_notices,
)

VALEUR_VIDE = "__vide__"

TYPES_NOTICE_LIBELLES = {
    "a": "Texte imprimé",
    "c": "Partition musicale imprimée",
    "g": "Document projeté ou vidéo",
    "i": "Livre audio",
    "j": "Enregistrement sonore musical",
    "l": "Ressource électronique",
    "m": "Méthode de langue",
    "r": "Jeu / objet",
    "x": "Autre type (x)",
    "y": "Autre type (y)",
    "": "Type non renseigné",
}

STATUTS_NOTICE_LIBELLES = {
    "1": "Visible à l’OPAC",
    "4": "En cours d’import / saisie",
}

_FORMAT_ANNEE = re.compile(r"^(\d{4})$")
_FORMAT_MOIS = re.compile(r"^(\d{1,2})/(\d{4})$")
_FORMAT_JOUR = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})$")
_FORMAT_ISO = re.compile(r"^(\d{4})-(\d{1,2})-(\d{1,2})$")
_MESSAGE_DATE = "Saisissez une date au format AAAA, MM/AAAA ou JJ/MM/AAAA."


@dataclass(frozen=True)
class Facette:
    valeur: str
    code: str
    libelle: str
    nombre: int


_CACHE: dict[str, tuple[tuple, object]] = {}


def libelle_type_notice(code: str) -> str:
    return TYPES_NOTICE_LIBELLES.get(code, f"Autre type ({code or 'non renseigné'})")


def libelle_statut_notice(code: str) -> str:
    return STATUTS_NOTICE_LIBELLES.get(code, f"Statut {code}")


def bornes_date_souple(valeur: str) -> tuple[date, date]:
    """Convertit AAAA, MM/AAAA ou JJ/MM/AAAA en bornes inclusives."""
    texte = valeur.strip()
    correspondance = _FORMAT_ANNEE.match(texte)
    if correspondance:
        annee = int(correspondance.group(1))
        try:
            return date(annee, 1, 1), date(annee, 12, 31)
        except ValueError as exc:
            raise ValueError(_MESSAGE_DATE) from exc
    correspondance = _FORMAT_MOIS.match(texte)
    if correspondance:
        mois, annee = int(correspondance.group(1)), int(correspondance.group(2))
        if not 1 <= mois <= 12:
            raise ValueError(_MESSAGE_DATE)
        try:
            return (
                date(annee, mois, 1),
                date(annee, mois, calendar.monthrange(annee, mois)[1]),
            )
        except ValueError as exc:
            raise ValueError(_MESSAGE_DATE) from exc
    correspondance = _FORMAT_JOUR.match(texte)
    if correspondance:
        jour, mois, annee = (
            int(correspondance.group(1)),
            int(correspondance.group(2)),
            int(correspondance.group(3)),
        )
        try:
            jour_date = date(annee, mois, jour)
            return jour_date, jour_date
        except ValueError as exc:
            raise ValueError(_MESSAGE_DATE) from exc
    correspondance = _FORMAT_ISO.match(texte)
    if correspondance:
        annee, mois, jour = (
            int(correspondance.group(1)),
            int(correspondance.group(2)),
            int(correspondance.group(3)),
        )
        try:
            jour_date = date(annee, mois, jour)
            return jour_date, jour_date
        except ValueError as exc:
            raise ValueError(_MESSAGE_DATE) from exc
    raise ValueError(_MESSAGE_DATE)


def _en_cache(cle: str, calcul):
    etat = _etat_base()
    entree = _CACHE.get(cle)
    if entree is not None and entree[0] == etat:
        return entree[1]
    valeur = calcul()
    _CACHE[cle] = (etat, valeur)
    return valeur


def _construire_facettes() -> dict[str, tuple[Facette, ...]]:
    types = {
        ligne["typdoc"]: ligne["nombre"]
        for ligne in Notice.objects.values("typdoc").annotate(nombre=Count("id"))
    }
    statuts = {
        str(ligne["statut"]): ligne["nombre"]
        for ligne in Notice.objects.values("statut").annotate(nombre=Count("id"))
    }
    facettes_types = tuple(
        sorted(
            (
                Facette(
                    valeur=code or VALEUR_VIDE,
                    code=code,
                    libelle=libelle_type_notice(code),
                    nombre=nombre,
                )
                for code, nombre in types.items()
            ),
            key=lambda facette: (-facette.nombre, facette.libelle),
        )
    )
    facettes_statuts = tuple(
        sorted(
            (
                Facette(
                    valeur=code,
                    code=code,
                    libelle=libelle_statut_notice(code),
                    nombre=nombre,
                )
                for code, nombre in statuts.items()
            ),
            key=lambda facette: (-facette.nombre, facette.libelle),
        )
    )
    return {"types": facettes_types, "statuts": facettes_statuts}


def facettes_notices() -> dict[str, tuple[Facette, ...]]:
    """Retourne les compteurs Types/Statuts mis en cache par état de base."""
    return _en_cache("facettes", _construire_facettes)


def _construire_options() -> dict[str, list[tuple[str, str]]]:
    return {
        "site": [("", "Tous les sites")]
        + list(Site.objects.order_by("libelle").values_list("pk", "libelle")),
        "section": [("", "Toutes les sections")]
        + list(Section.objects.order_by("libelle").values_list("pk", "libelle")),
        "statut_exemplaire": [("", "Tous les statuts")]
        + list(
            StatutExemplaire.objects.order_by("libelle").values_list("pk", "libelle")
        ),
        "type_exemplaire": [("", "Tous les types")]
        + list(TypeDocument.objects.order_by("libelle").values_list("pk", "libelle")),
    }


def options_exemplaires() -> dict[str, list[tuple[str, str]]]:
    """Options des listes déroulantes d'exemplaires, mises en cache."""
    def calcul():
        options = _construire_options()
        return {
            cle: [(str(valeur), libelle) for valeur, libelle in lignes]
            for cle, lignes in options.items()
        }

    return _en_cache("options", calcul)


def _motif_like(valeur: str) -> str:
    return (
        "%"
        + valeur.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        + "%"
    )


def _filtrer_tous_champs(qs, texte: str):
    if connection.vendor == "sqlite":
        expression = construire_expression_fts(texte)
        branches = []
        params = []
        like = _motif_like(texte)
        if expression:
            branches.append(
                f"SELECT rowid FROM {TABLE_FTS} "
                f"WHERE {TABLE_FTS} MATCH %s"
            )
            params.append(expression)
        else:
            branches.append(
                'SELECT id FROM "catalogue_notice" '
                'WHERE "titre" LIKE %s ESCAPE \'\\\' '
                'OR "titre_complement" LIKE %s ESCAPE \'\\\' '
                'OR "code" LIKE %s ESCAPE \'\\\''
            )
            params.extend([like, like, like])
        branches.extend(
            [
                'SELECT r.notice_id FROM "catalogue_responsabilite" r '
                'WHERE r.auteur_id IN (SELECT a.id FROM "catalogue_auteur" a '
                "WHERE a.nom LIKE %s ESCAPE '\\')",
                'SELECT nc.notice_id FROM "catalogue_noticecategorie" nc '
                'WHERE nc.categorie_id IN (SELECT c.id FROM "catalogue_categorie" c '
                "WHERE c.libelle LIKE %s ESCAPE '\\')",
                'SELECT n.id FROM "catalogue_notice" n '
                'WHERE n.editeur_1_id IN (SELECT e.id FROM "catalogue_editeur" e '
                "WHERE e.nom LIKE %s ESCAPE '\\')",
                'SELECT n.id FROM "catalogue_notice" n '
                'WHERE n.editeur_2_id IN (SELECT e.id FROM "catalogue_editeur" e '
                "WHERE e.nom LIKE %s ESCAPE '\\')",
                'SELECT n.id FROM "catalogue_notice" n '
                'WHERE n.collection_id IN (SELECT c.id FROM "catalogue_collection" c '
                "WHERE c.nom LIKE %s ESCAPE '\\')",
                'SELECT n.id FROM "catalogue_notice" n '
                'WHERE n.sous_collection_id IN ('
                'SELECT sc.id FROM "catalogue_souscollection" sc '
                "WHERE sc.nom LIKE %s ESCAPE '\\')",
                'SELECT n.id FROM "catalogue_notice" n '
                'WHERE n.serie_id IN (SELECT s.id FROM "catalogue_serie" s '
                "WHERE s.nom LIKE %s ESCAPE '\\')",
            ]
        )
        params.extend([like] * 7)
        union = " UNION ".join(branches)
        return qs.extra(
            where=[f'"catalogue_notice"."id" IN ({union})'],
            params=params,
        )
    return qs.filter(
        Q(titre__icontains=texte)
        | Q(titre_complement__icontains=texte)
        | Q(titre_complement_2__icontains=texte)
        | Q(titre_complement_3__icontains=texte)
        | Q(code__icontains=texte)
        | Q(
            pk__in=Responsabilite.objects.filter(
                auteur__nom__icontains=texte
            ).values("notice_id")
        )
        | Q(
            pk__in=NoticeCategorie.objects.filter(
                categorie__libelle__icontains=texte
            ).values("notice_id")
        )
        | Q(editeur_1__nom__icontains=texte)
        | Q(editeur_2__nom__icontains=texte)
        | Q(collection__nom__icontains=texte)
        | Q(sous_collection__nom__icontains=texte)
        | Q(serie__nom__icontains=texte)
    )


def construire_queryset_recherche(
    cleaned_data: dict, date_min: date | None = None, date_max: date | None = None
):
    """Construit le queryset des notices correspondant aux critères."""
    qs = Notice.objects.all()

    q = (cleaned_data.get("q") or "").strip()
    if q:
        qs = _filtrer_tous_champs(qs, q)

    titre = (cleaned_data.get("titre") or "").strip()
    if titre:
        if connection.vendor == "sqlite":
            expression = construire_expression_fts(titre)
            if expression:
                qs = qs.extra(
                    where=[
                        f'"catalogue_notice"."id" IN ('
                        f"SELECT rowid FROM {TABLE_FTS} "
                        f"WHERE {TABLE_FTS} MATCH %s)"
                    ],
                    params=[expression],
                )
            else:
                qs = qs.none()
        else:
            notices_titre, _expression = rechercher_notices(titre)
            qs = qs.filter(pk__in=notices_titre.values("pk"))

    auteur = (cleaned_data.get("auteur") or "").strip()
    if auteur:
        auteurs = Auteur.objects.filter(nom__icontains=auteur).values("pk")
        qs = qs.filter(
            pk__in=Responsabilite.objects.filter(
                auteur_id__in=auteurs
            ).values("notice_id")
        )

    categorie = (cleaned_data.get("categorie") or "").strip()
    if categorie:
        categories = Categorie.objects.filter(libelle__icontains=categorie).values(
            "pk"
        )
        qs = qs.filter(
            pk__in=NoticeCategorie.objects.filter(
                categorie_id__in=categories
            ).values("notice_id")
        )

    editeur = (cleaned_data.get("editeur") or "").strip()
    if editeur:
        editeurs = Editeur.objects.filter(nom__icontains=editeur).values("pk")
        qs = qs.filter(
            Q(editeur_1_id__in=editeurs) | Q(editeur_2_id__in=editeurs)
        )

    for champ, modele in (
        ("collection", Collection),
        ("sous_collection", SousCollection),
        ("serie", Serie),
    ):
        valeur = (cleaned_data.get(champ) or "").strip()
        if valeur:
            identifiants = modele.objects.filter(
                nom__icontains=valeur
            ).values("pk")
            qs = qs.filter(**{f"{champ}_id__in": identifiants})

    types_notice = cleaned_data.get("type_notice") or []
    if types_notice:
        codes = ["" if valeur == VALEUR_VIDE else valeur for valeur in types_notice]
        qs = qs.filter(typdoc__in=codes)

    statuts_notice = cleaned_data.get("statut_notice") or []
    if statuts_notice:
        try:
            qs = qs.filter(statut__in=[int(valeur) for valeur in statuts_notice])
        except (TypeError, ValueError):
            return qs.none()

    if date_min is not None:
        qs = qs.filter(date_parution__gte=date_min)
    if date_max is not None:
        qs = qs.filter(date_parution__lte=date_max)

    identifiant = (cleaned_data.get("identifiant") or "").strip()
    if identifiant:
        try:
            qs = qs.filter(legacy_notice_id=int(identifiant))
        except (TypeError, ValueError):
            return qs.none()

    code = (cleaned_data.get("code") or "").strip()
    if code:
        qs = qs.filter(code__icontains=code)

    filtres_exemplaire = {}
    code_barres = (cleaned_data.get("code_barres") or "").strip()
    if code_barres:
        filtres_exemplaire["code_barres__icontains"] = code_barres
    cote = (cleaned_data.get("cote") or "").strip()
    if cote:
        filtres_exemplaire["cote__icontains"] = cote
    for champ in ("site", "section", "statut_exemplaire", "type_exemplaire"):
        valeur = cleaned_data.get(champ)
        if valeur:
            try:
                identifiant = int(valeur)
            except (TypeError, ValueError):
                continue
            if champ == "statut_exemplaire":
                filtres_exemplaire["statut_id"] = identifiant
            elif champ == "type_exemplaire":
                filtres_exemplaire["type_document_id"] = identifiant
            else:
                filtres_exemplaire[f"{champ}_id"] = identifiant
    if filtres_exemplaire:
        exemplaires = Exemplaire.objects.filter(**filtres_exemplaire)
        qs = qs.filter(
            Q(
                pk__in=exemplaires.exclude(notice__isnull=True).values(
                    "notice_id"
                )
            )
            | Q(
                pk__in=exemplaires.exclude(
                    bulletin__notice__isnull=True
                ).values("bulletin__notice_id")
            )
        )

    return qs
