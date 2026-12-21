"""Autocomplétion par champ de la recherche avancée.

Chaque champ texte dispose d'un index en mémoire construit à la demande à
partir des valeurs réellement présentes en base : clés normalisées (accents et
casse), libellés d'origine et fréquences. Les préfixes sont retrouvés par
dichotomie ; un repli orthographique par distance de Damerau-Levenshtein est
utilisé sur les champs nommés lorsqu'aucun préfixe ne correspond.
"""
from __future__ import annotations

import bisect
import heapq
from collections import Counter
from dataclasses import dataclass

from django.db import DatabaseError, connection
from django.db.backends.signals import connection_created
from django.db.models import Count

from .models import (
    Auteur,
    Categorie,
    Collection,
    Editeur,
    Exemplaire,
    Notice,
    Serie,
    SousCollection,
)
from .services import (
    _etat_base,
    distance_edition,
    normaliser_mot,
)

CHAMPS_AUTOCOMPLETION = frozenset(
    {
        "titre",
        "auteur",
        "categorie",
        "editeur",
        "collection",
        "sous_collection",
        "serie",
        "code_barres",
        "cote",
    }
)
CHAMPS_CORRIGEABLES = frozenset(
    {
        "titre",
        "auteur",
        "categorie",
        "editeur",
        "collection",
        "sous_collection",
        "serie",
    }
)
MAX_SUGGESTIONS_CHAMP = 8
LONGUEUR_MIN_CORRECTION_CHAMP = 4


@dataclass(frozen=True)
class _IndexChamp:
    cles: tuple[str, ...]
    libelles: tuple[str, ...]
    frequences: tuple[int, ...]


_CACHE_CHAMPS: dict[str, tuple[tuple, _IndexChamp]] = {}


def invalider_cache_autocompletion(**kwargs) -> None:
    """Vide les index d'autocomplétion par champ."""
    _CACHE_CHAMPS.clear()


def _invalider_sur_nouvelle_connexion(sender, connection, **kwargs):
    invalider_cache_autocompletion()


connection_created.connect(
    _invalider_sur_nouvelle_connexion,
    dispatch_uid="catalogue_invalider_cache_autocompletion_connexion",
)


def _normaliser_cle(texte: str) -> str:
    return " ".join(normaliser_mot(texte).split())


def _indexer_valeurs(paires) -> _IndexChamp:
    """Agrège et trie des couples (libellé, fréquence) par clé normalisée."""
    agregat: dict[str, tuple[str, int]] = {}
    for libelle, frequence in paires:
        texte = (libelle or "").strip()
        if not texte:
            continue
        cle = _normaliser_cle(texte)
        if not cle:
            continue
        if cle in agregat:
            libelle_existant, frequence_existante = agregat[cle]
            agregat[cle] = (libelle_existant, frequence_existante + int(frequence or 0))
        else:
            agregat[cle] = (texte, int(frequence or 0))
    lignes = sorted(agregat.items(), key=lambda element: element[0])
    return _IndexChamp(
        cles=tuple(cle for cle, _valeur in lignes),
        libelles=tuple(valeur[0] for _cle, valeur in lignes),
        frequences=tuple(valeur[1] for _cle, valeur in lignes),
    )


def _paires_auteurs():
    return (
        Auteur.objects.exclude(nom="")
        .order_by()
        .annotate(nb=Count("responsabilites__notice_id", distinct=True))
        .values_list("nom", "nb")
    )


def _paires_categories():
    return (
        Categorie.objects.exclude(libelle="")
        .order_by()
        .annotate(nb=Count("notices_categories__notice_id", distinct=True))
        .values_list("libelle", "nb")
    )


def _paires_editeurs():
    noms = list(Editeur.objects.exclude(nom="").values_list("pk", "nom"))
    compteurs: Counter = Counter()
    for editeur_id, nombre in (
        Notice.objects.exclude(editeur_1_id__isnull=True)
        .order_by()
        .values("editeur_1_id")
        .annotate(nombre=Count("id"))
        .values_list("editeur_1_id", "nombre")
    ):
        compteurs[editeur_id] += nombre
    for editeur_id, nombre in (
        Notice.objects.exclude(editeur_2_id__isnull=True)
        .order_by()
        .values("editeur_2_id")
        .annotate(nombre=Count("id"))
        .values_list("editeur_2_id", "nombre")
    ):
        compteurs[editeur_id] += nombre
    return [(nom, compteurs.get(pk, 0)) for pk, nom in noms if nom.strip()]


def _paires_collections():
    return (
        Collection.objects.exclude(nom="")
        .order_by()
        .annotate(nb=Count("notices"))
        .values_list("nom", "nb")
    )


def _paires_sous_collections():
    return (
        SousCollection.objects.exclude(nom="")
        .order_by()
        .annotate(nb=Count("notices"))
        .values_list("nom", "nb")
    )


def _paires_series():
    return (
        Serie.objects.exclude(nom="")
        .order_by()
        .annotate(nb=Count("notices"))
        .values_list("nom", "nb")
    )


def _paires_titres():
    return (
        Notice.objects.exclude(titre="")
        .order_by()
        .values("titre")
        .annotate(nb=Count("id"))
        .values_list("titre", "nb")
    )


def _paires_codes_barres():
    return (
        (code, 1)
        for code in Exemplaire.objects.exclude(code_barres__isnull=True)
        .exclude(code_barres="")
        .order_by()
        .values_list("code_barres", flat=True)
    )


def _paires_cotes():
    return (
        Exemplaire.objects.exclude(cote="")
        .order_by()
        .values("cote")
        .annotate(nb=Count("id"))
        .values_list("cote", "nb")
    )


_CONSTRUCTEURS = {
    "titre": _paires_titres,
    "auteur": _paires_auteurs,
    "categorie": _paires_categories,
    "editeur": _paires_editeurs,
    "collection": _paires_collections,
    "sous_collection": _paires_sous_collections,
    "serie": _paires_series,
    "code_barres": _paires_codes_barres,
    "cote": _paires_cotes,
}


def _obtenir_index(champ: str) -> _IndexChamp:
    etat = _etat_base()
    entree = _CACHE_CHAMPS.get(champ)
    if entree is not None and entree[0] == etat:
        return entree[1]
    index = _indexer_valeurs(_CONSTRUCTEURS[champ]())
    _CACHE_CHAMPS[champ] = (_etat_base(), index)
    return index


def _suggestions_prefixe(index: _IndexChamp, requete: str, limite: int):
    borne = bisect.bisect_left(index.cles, requete)
    borne_haute = bisect.bisect_left(index.cles, requete + "\U0010ffff")
    if borne >= borne_haute:
        return []
    indices = heapq.nsmallest(
        limite,
        range(borne, borne_haute),
        key=lambda indice: (-index.frequences[indice], index.libelles[indice]),
    )
    return [index.libelles[indice] for indice in indices]


def _fuzzy_sur_intervalle(
    index: _IndexChamp,
    requete: str,
    seuil: int,
    debut: int,
    fin: int,
    limite: int,
):
    candidats = []
    for indice in range(debut, fin):
        cle = index.cles[indice]
        if abs(len(cle) - len(requete)) > seuil:
            continue
        distance = distance_edition(requete, cle, seuil)
        if distance > seuil:
            continue
        prefixe = 0
        for caractere_a, caractere_b in zip(requete, cle, strict=False):
            if caractere_a != caractere_b:
                break
            prefixe += 1
        candidats.append(
            (
                distance,
                -index.frequences[indice],
                -prefixe,
                index.libelles[indice],
            )
        )
    candidats.sort()
    return [candidat[3] for candidat in candidats[:limite]]


def _suggestions_fuzzy(index: _IndexChamp, requete: str, limite: int):
    seuil = 1 if len(requete) < 6 else 2
    # La très grande majorité des fautes conserve la première lettre : on
    # restreint d'abord le balayage aux clés de même initiale via bisect, puis
    # on retombe sur l'index complet seulement si rien ne correspond.
    initiale = requete[0]
    debut = bisect.bisect_left(index.cles, initiale)
    fin = bisect.bisect_left(index.cles, initiale + "\U0010ffff")
    resultats = _fuzzy_sur_intervalle(
        index, requete, seuil, debut, fin, limite
    )
    if resultats:
        return resultats
    return _fuzzy_sur_intervalle(
        index, requete, seuil, 0, len(index.cles), limite
    )


def suggerer_champ(
    champ: str, q: str, limite: int = MAX_SUGGESTIONS_CHAMP
) -> list[str]:
    """Retourne les suggestions d'un champ texte de la recherche avancée."""
    if champ not in CHAMPS_AUTOCOMPLETION:
        return []
    if connection.vendor != "sqlite":
        return []
    requete = _normaliser_cle((q or "").strip()[:100])
    if len(requete) < 2:
        return []
    try:
        index = _obtenir_index(champ)
    except DatabaseError:
        return []
    if not index.cles:
        return []
    limite = max(1, min(int(limite), MAX_SUGGESTIONS_CHAMP))
    resultats = _suggestions_prefixe(index, requete, limite)
    if resultats:
        return resultats
    if (
        champ in CHAMPS_CORRIGEABLES
        and len(requete) >= LONGUEUR_MIN_CORRECTION_CHAMP
    ):
        return _suggestions_fuzzy(index, requete, limite)
    return []
