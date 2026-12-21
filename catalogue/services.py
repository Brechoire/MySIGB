"""Recherche des notices : index plein texte SQLite (FTS5).

L'index ``catalogue_notice_fts`` est maintenu par des triggers (migrations
``0003`` et ``0006``). La recherche porte sur le début des mots du titre, des
trois compléments de titre et du code, sans tenir compte des accents ni des
majuscules.

Une requête sans résultat peut proposer une correction à partir d'un index
approximatif construit une seule fois à partir du vocabulaire FTS5 : les
candidats sont retrouvés par bigrammes puis vérifiés par distance de
Damerau-Levenshtein. Cet index est partagé par toutes les notices et toutes
les requêtes du processus ; il est reconstruit lorsque la base change.
"""
from __future__ import annotations

import bisect
import re
import unicodedata
from dataclasses import dataclass
from itertools import product

from django.core.paginator import Paginator
from django.db import DatabaseError, connection
from django.db.backends.signals import connection_created
from django.db.models import Q, QuerySet
from django.utils.functional import cached_property

from .models import Notice

TABLE_FTS = "catalogue_notice_fts"
TABLE_VOCAB = "catalogue_notice_vocab"
MOTIF_MOT = re.compile(r"\w+", re.UNICODE)
MOTIF_DERNIER_MOT = re.compile(r"(\w+)\W*$", re.UNICODE)
MAX_MOTS = 10
LONGUEUR_MIN_CORRECTION = 3
LONGUEUR_SEUIL_2 = 6
MAX_LONGUEUR_MOT_CORRIGE = 64
MAX_INCONNUS_CORRIGES = 3
MAX_CANDIDATS_PAR_MOT = 5
MAX_COMBINAISONS = 12
MAX_SUGGESTIONS = 3
MAX_TERMES_SUGGERES = 8


@dataclass(frozen=True)
class SuggestionRecherche:
    """Requête corrigée proposée après une recherche sans résultat."""

    termes: tuple[str, ...]
    requete: str
    expression: str
    total: int = 0


@dataclass(frozen=True)
class _Candidat:
    terme: str
    distance: int
    anagramme: bool
    prefixe: int
    documents: int

    @property
    def cle(self):
        return (
            self.distance,
            -int(self.anagramme),
            -self.documents,
            -self.prefixe,
            len(self.terme),
            self.terme,
        )


@dataclass(frozen=True)
class _Vocabulaire:
    """Instantané du vocabulaire FTS et de son index approximatif."""

    termes: tuple[str, ...]
    documents: tuple[int, ...]
    bigrammes: dict[str, tuple[int, ...]]
    anagrammes: dict[str, tuple[int, ...]]
    termes_courts: tuple[int, ...]


_CACHE_VOCABULAIRE: tuple[tuple, _Vocabulaire] | None = None


def normaliser_mot(mot: str) -> str:
    """Normalise un mot comme FTS5 (minuscules, sans accents)."""
    decompose = unicodedata.normalize("NFKD", mot)
    sans_accents = "".join(
        caractere
        for caractere in decompose
        if not unicodedata.combining(caractere)
    )
    return sans_accents.casefold()


def distance_edition(a: str, b: str, limite: int | None = None) -> int:
    """Distance de Damerau-Levenshtein (inversions adjacentes incluses)."""
    if a == b:
        return 0
    if limite is not None and abs(len(a) - len(b)) > limite:
        return limite + 1
    precedente = list(range(len(b) + 1))
    avant_precedente = None
    for i, caractere_a in enumerate(a, 1):
        courante = [i] + [0] * len(b)
        for j, caractere_b in enumerate(b, 1):
            cout = 0 if caractere_a == caractere_b else 1
            courante[j] = min(
                precedente[j] + 1,
                courante[j - 1] + 1,
                precedente[j - 1] + cout,
            )
            if (
                i > 1
                and j > 1
                and caractere_a == b[j - 2]
                and a[i - 2] == caractere_b
            ):
                courante[j] = min(
                    courante[j], avant_precedente[j - 2] + 1
                )
        avant_precedente, precedente = precedente, courante
    resultat = precedente[-1]
    if limite is not None and resultat > limite:
        return limite + 1
    return resultat


def _prefixe_commun(a: str, b: str) -> int:
    longueur = 0
    for caractere_a, caractere_b in zip(a, b, strict=False):
        if caractere_a != caractere_b:
            break
        longueur += 1
    return longueur


def _seuil(longueur: int) -> int:
    return 1 if longueur < LONGUEUR_SEUIL_2 else 2


def _corrigeable(mot: str) -> bool:
    return (
        LONGUEUR_MIN_CORRECTION <= len(mot) <= MAX_LONGUEUR_MOT_CORRIGE
        and any(caractere.isalpha() for caractere in mot)
        and not any(caractere.isdigit() for caractere in mot)
    )


def _etat_base() -> tuple:
    """Signature peu coûteuse permettant d'invalider le cache."""
    connection.ensure_connection()
    with connection.cursor() as curseur:
        curseur.execute("PRAGMA data_version")
        version = curseur.fetchone()[0]
    brute = connection.connection
    return (
        connection.alias,
        id(brute),
        version,
        getattr(brute, "total_changes", None),
    )


def invalider_cache_suggestions(**kwargs) -> None:
    """Force la reconstruction de l'index approximatif au prochain appel."""
    global _CACHE_VOCABULAIRE
    _CACHE_VOCABULAIRE = None


def _invalider_sur_nouvelle_connexion(sender, connection, **kwargs):
    invalider_cache_suggestions()


connection_created.connect(
    _invalider_sur_nouvelle_connexion,
    dispatch_uid="catalogue_invalider_cache_suggestions_connexion",
)


def _preparer_vocabulaire(cursor) -> None:
    cursor.execute(f"DROP TABLE IF EXISTS temp.{TABLE_VOCAB}")
    cursor.execute(
        f"CREATE VIRTUAL TABLE temp.{TABLE_VOCAB} "
        f"USING fts5vocab(main, {TABLE_FTS}, row)"
    )


def _construire_vocabulaire() -> _Vocabulaire:
    with connection.cursor() as cursor:
        _preparer_vocabulaire(cursor)
        cursor.execute(f"SELECT term, doc FROM temp.{TABLE_VOCAB}")
        lignes = cursor.fetchall()
    lignes.sort(key=lambda ligne: ligne[0])
    termes = tuple(terme for terme, _documents in lignes)
    documents = tuple(int(documents or 0) for _terme, documents in lignes)
    index_bigrammes: dict[str, list[int]] = {}
    index_anagrammes: dict[str, list[int]] = {}
    for indice, terme in enumerate(termes):
        for position in range(len(terme) - 1):
            gramme = terme[position : position + 2]
            index_bigrammes.setdefault(gramme, []).append(indice)
        signature = "".join(sorted(terme))
        index_anagrammes.setdefault(signature, []).append(indice)
    bigrammes = {
        gramme: tuple(indices) for gramme, indices in index_bigrammes.items()
    }
    anagrammes = {
        signature: tuple(indices)
        for signature, indices in index_anagrammes.items()
    }
    termes_courts = tuple(
        indice for indice, terme in enumerate(termes) if len(terme) <= 3
    )
    return _Vocabulaire(
        termes=termes,
        documents=documents,
        bigrammes=bigrammes,
        anagrammes=anagrammes,
        termes_courts=termes_courts,
    )


def _obtenir_vocabulaire() -> _Vocabulaire:
    global _CACHE_VOCABULAIRE
    etat = _etat_base()
    cache = _CACHE_VOCABULAIRE
    if cache is not None and cache[0] == etat:
        return cache[1]
    vocabulaire = _construire_vocabulaire()
    _CACHE_VOCABULAIRE = (_etat_base(), vocabulaire)
    return vocabulaire


def _prefixe_existe(vocabulaire: _Vocabulaire, mot: str) -> bool:
    indice = bisect.bisect_left(vocabulaire.termes, mot)
    return (
        indice < len(vocabulaire.termes)
        and vocabulaire.termes[indice].startswith(mot)
    )


def _classer_candidats(
    vocabulaire: _Vocabulaire,
    indices: set[int],
    mot: str,
    seuil: int,
    anagrammes: set[int],
) -> list[_Candidat]:
    candidats = []
    for indice in indices:
        terme = vocabulaire.termes[indice]
        if abs(len(terme) - len(mot)) > seuil:
            continue
        if len(mot) <= 3 and len(terme) < 3:
            continue
        distance = distance_edition(mot, terme, seuil)
        if distance > seuil:
            continue
        candidats.append(
            _Candidat(
                terme=terme,
                distance=distance,
                anagramme=indice in anagrammes,
                prefixe=_prefixe_commun(mot, terme),
                documents=vocabulaire.documents[indice],
            )
        )
    candidats.sort(key=lambda candidat: candidat.cle)
    return candidats


def _candidats_pour_mot(
    vocabulaire: _Vocabulaire, mot: str
) -> list[_Candidat]:
    seuil = _seuil(len(mot))
    grammes = list(dict.fromkeys(
        mot[position : position + 2] for position in range(len(mot) - 1)
    ))
    comptes: dict[int, int] = {}
    for gramme in grammes:
        for indice in vocabulaire.bigrammes.get(gramme, ()):
            comptes[indice] = comptes.get(indice, 0) + 1
    partages_minimum = max(1, len(grammes) - 2 * seuil)
    signature = "".join(sorted(mot))
    anagrammes = set(vocabulaire.anagrammes.get(signature, ()))
    for indice in anagrammes:
        # Une inversion adjacente peut ne partager aucun bigramme : les
        # anagrammes exacts sont donc ajoutés comme candidats directs.
        comptes[indice] = max(comptes.get(indice, 0), partages_minimum)
    if len(mot) <= 3:
        for indice in vocabulaire.termes_courts:
            comptes.setdefault(indice, partages_minimum)
    if not comptes:
        return []
    indices = {
        indice
        for indice, partages in comptes.items()
        if partages >= partages_minimum
    }
    candidats = _classer_candidats(
        vocabulaire, indices, mot, seuil, anagrammes
    )
    return candidats[:MAX_CANDIDATS_PAR_MOT]


def construire_expression_fts(q: str, *, limite: int | None = MAX_MOTS) -> str | None:
    """Transforme la saisie en expression FTS5 sûre (préfixe par mot).

    Les opérateurs FTS (guillemets, ``*``, ``AND``, ``NEAR``…) ne peuvent pas
    être injectés : seuls les mots Unicode sont conservés, puis requotés.
    """
    mots = MOTIF_MOT.findall(q)[:limite]
    if not mots:
        return None
    return " AND ".join(f'"{mot}"*' for mot in mots)


def rechercher_notices(q: str, *, titres_seuls=False) -> tuple[QuerySet[Notice], str | None]:
    """Retourne les notices correspondantes et l'expression FTS utilisée.

    Sur SQLite, la recherche utilise l'index FTS5. Sur un autre backend, elle
    retombe sur ``icontains`` pour rester fonctionnelle, sans le gain de
    performance.
    """
    if connection.vendor != "sqlite":
        filtre = (
            Q(titre__icontains=q)
            | Q(titre_complement__icontains=q)
            | Q(titre_complement_2__icontains=q)
            | Q(titre_complement_3__icontains=q)
        )
        if not titres_seuls:
            filtre |= Q(code__icontains=q)
        return Notice.objects.filter(filtre), None

    # La recherche des périodiques est déjà bornée à 255 caractères.
    expression = construire_expression_fts(q, limite=None if titres_seuls else MAX_MOTS)
    if expression is None:
        return Notice.objects.none(), None
    if titres_seuls:
        expression = f"-code : ({expression})"
    return (
        Notice.objects.extra(
            tables=[TABLE_FTS],
            where=[
                f"{TABLE_FTS}.rowid = catalogue_notice.id",
                f"{TABLE_FTS} MATCH %s",
            ],
            params=[expression],
        ),
        expression,
    )


def compter_notices_fts(expression: str) -> int:
    """Compte les correspondances directement dans l'index FTS."""
    with connection.cursor() as cursor:
        cursor.execute(
            f"SELECT COUNT(*) FROM {TABLE_FTS} WHERE {TABLE_FTS} MATCH %s",
            [expression],
        )
        return cursor.fetchone()[0]


def _combinaisons_candidates(
    candidats_par_mot: list[list[_Candidat]],
) -> list[tuple[_Candidat, ...]]:
    nombre_mots = len(candidats_par_mot)
    if nombre_mots == 1:
        limite = MAX_CANDIDATS_PAR_MOT
    elif nombre_mots == 2:
        limite = 3
    else:
        limite = 2
    combinaisons = list(
        product(*(candidats[:limite] for candidats in candidats_par_mot))
    )
    combinaisons.sort(
        key=lambda combinaison: (
            sum(candidat.distance for candidat in combinaison),
            -sum(candidat.anagramme for candidat in combinaison),
            -sum(candidat.documents for candidat in combinaison),
            -sum(candidat.prefixe for candidat in combinaison),
            tuple(candidat.terme for candidat in combinaison),
        )
    )
    return combinaisons[:MAX_COMBINAISONS]


def suggerer_recherche(q: str) -> list[SuggestionRecherche]:
    """Propose des requêtes corrigées pour une recherche sans résultat.

    Seuls les mots absents du vocabulaire de l'index sont corrigés. Les codes
    numériques et les mots de moins de trois caractères sont conservés tels
    quels. Chaque suggestion est vérifiée contre l'index FTS avant retour.
    """
    if connection.vendor != "sqlite":
        return []
    mots_bruts = MOTIF_MOT.findall(q)[:MAX_MOTS]
    if not mots_bruts:
        return []
    mots = [normaliser_mot(mot) for mot in mots_bruts]
    if not any(mots):
        return []
    try:
        vocabulaire = _obtenir_vocabulaire()
    except DatabaseError:
        # SQLite sans FTS5 vocabulaire : la recherche normale reste disponible.
        return []

    inconnus = []
    for index, mot in enumerate(mots):
        if not _corrigeable(mot):
            continue
        if _prefixe_existe(vocabulaire, mot):
            continue
        inconnus.append(index)
    if not inconnus or len(inconnus) > MAX_INCONNUS_CORRIGES:
        return []

    candidats_par_mot = []
    for index in inconnus:
        candidats = _candidats_pour_mot(vocabulaire, mots[index])
        if not candidats:
            return []
        candidats_par_mot.append(candidats)

    combinaisons = _combinaisons_candidates(candidats_par_mot)
    suggestions = []
    deja_vues = set()
    for combinaison in combinaisons:
        termes = list(mots)
        for index, candidat in zip(inconnus, combinaison, strict=True):
            termes[index] = candidat.terme
        requete = " ".join(termes)
        if requete in deja_vues:
            continue
        expression = construire_expression_fts(requete)
        if expression is None:
            continue
        total = compter_notices_fts(expression)
        if total == 0:
            continue
        deja_vues.add(requete)
        suggestions.append(
            SuggestionRecherche(
                termes=tuple(termes),
                requete=requete,
                expression=expression,
                total=total,
            )
        )
        if len(suggestions) >= MAX_SUGGESTIONS:
            break
    return suggestions


def suggerer_termes(q: str, limite: int = MAX_TERMES_SUGGERES) -> list[str]:
    """Propose des compléments ou corrections pour le dernier mot saisi."""
    if connection.vendor != "sqlite":
        return []
    requete = q.strip()[:100]
    if not requete:
        return []
    correspondance = MOTIF_DERNIER_MOT.search(requete)
    if correspondance is None:
        return []
    debut = requete[: correspondance.start(1)]
    saisie = correspondance.group(1)
    mot = normaliser_mot(saisie)
    if len(mot) < 2:
        return []
    try:
        vocabulaire = _obtenir_vocabulaire()
    except DatabaseError:
        return []

    borne_basse = bisect.bisect_left(vocabulaire.termes, mot)
    borne_haute = bisect.bisect_left(
        vocabulaire.termes, mot + "\U0010ffff"
    )
    classement = []
    for indice in range(borne_basse, borne_haute):
        terme = vocabulaire.termes[indice]
        if len(terme) <= len(mot):
            continue
        classement.append(
            (-vocabulaire.documents[indice], len(terme), terme)
        )
    classement.sort()
    candidats_prefixe = [
        f"{debut}{terme}"
        for _documents, _longueur, terme in classement[:20]
    ]
    if not debut.strip():
        resultats = []
        for valeur in candidats_prefixe[:limite]:
            if valeur not in resultats:
                resultats.append(valeur)
        if resultats:
            return resultats
    else:
        resultats = _valider_suggestions(
            iter(candidats_prefixe), limite
        )
        if resultats:
            return resultats
    if _prefixe_existe(vocabulaire, mot) or len(mot) < LONGUEUR_MIN_CORRECTION:
        return []
    candidats_flous = [
        f"{debut}{candidat.terme}"
        for candidat in _candidats_pour_mot(vocabulaire, mot)
    ]
    if not debut.strip():
        return list(dict.fromkeys(candidats_flous))[:limite]
    return _valider_suggestions(iter(candidats_flous), limite)


def _valider_suggestions(valeurs, limite: int) -> list[str]:
    resultats = []
    for valeur in valeurs:
        expression = construire_expression_fts(valeur)
        if expression is None or compter_notices_fts(expression) == 0:
            continue
        resultats.append(valeur)
        if len(resultats) >= limite:
            break
    return resultats


class PaginatorFts(Paginator):
    """Paginator dont le total vient de l'index FTS, sans scan des notices."""

    def __init__(
        self, object_list, per_page: int, expression: str, total=None, **kwargs
    ):
        self.expression_fts = expression
        self.total_fts = total
        super().__init__(object_list, per_page, **kwargs)

    @cached_property
    def count(self) -> int:
        if self.total_fts is not None:
            return self.total_fts
        return compter_notices_fts(self.expression_fts)
