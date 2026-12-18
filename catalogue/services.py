"""Recherche des notices : index plein texte SQLite (FTS5).

L'index ``catalogue_notice_fts`` est maintenu par des triggers (migrations
``0003`` et ``0006``). La recherche porte sur le début des mots du titre, des
trois compléments de titre et du code, sans tenir compte des accents ni des
majuscules.
"""
from __future__ import annotations

import re

from django.core.paginator import Paginator
from django.db import connection
from django.db.models import Q, QuerySet
from django.utils.functional import cached_property

from .models import Notice

TABLE_FTS = "catalogue_notice_fts"
MOTIF_MOT = re.compile(r"\w+", re.UNICODE)
MAX_MOTS = 10


def construire_expression_fts(q: str) -> str | None:
    """Transforme la saisie en expression FTS5 sûre (préfixe par mot).

    Les opérateurs FTS (guillemets, ``*``, ``AND``, ``NEAR``…) ne peuvent pas
    être injectés : seuls les mots Unicode sont conservés, puis requotés.
    """
    mots = MOTIF_MOT.findall(q)[:MAX_MOTS]
    if not mots:
        return None
    return " AND ".join(f'"{mot}"*' for mot in mots)


def rechercher_notices(q: str) -> tuple[QuerySet[Notice], str | None]:
    """Retourne les notices correspondantes et l'expression FTS utilisée.

    Sur SQLite, la recherche utilise l'index FTS5. Sur un autre backend, elle
    retombe sur ``icontains`` pour rester fonctionnelle, sans le gain de
    performance.
    """
    if connection.vendor != "sqlite":
        return (
            Notice.objects.filter(
                Q(titre__icontains=q)
                | Q(titre_complement__icontains=q)
                | Q(code__icontains=q)
            ),
            None,
        )

    expression = construire_expression_fts(q)
    if expression is None:
        return Notice.objects.none(), None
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


class PaginatorFts(Paginator):
    """Paginator dont le total vient de l'index FTS, sans scan des notices."""

    def __init__(self, object_list, per_page: int, expression: str, **kwargs):
        self.expression_fts = expression
        super().__init__(object_list, per_page, **kwargs)

    @cached_property
    def count(self) -> int:
        return compter_notices_fts(self.expression_fts)
