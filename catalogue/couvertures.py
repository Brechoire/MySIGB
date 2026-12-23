"""Conversion et optimisation des couvertures de notices en WebP."""
from __future__ import annotations

import hashlib
from io import BytesIO

from django.core.files.base import ContentFile
from PIL import Image, ImageOps, UnidentifiedImageError

TAILLE_MAX_SOURCE = 10 * 1024 * 1024
DIMENSION_MAX = 1200
DIMENSION_MIN = 240
PIXELS_MAX = 40_000_000
POIDS_CIBLE = 300 * 1024
QUALITE_INITIALE = 80
QUALITE_MIN = 50
PAS_QUALITE = 10
FACTEUR_REDUCTION = 0.85


class ErreurCouverture(ValueError):
    """Erreur de validation ou de conversion d'une image de couverture."""


def _lire_source(fichier) -> bytes:
    try:
        fichier.seek(0)
        donnees = fichier.read()
    except (AttributeError, OSError) as exc:
        raise ErreurCouverture("Impossible de lire le fichier envoyé.") from exc
    finally:
        try:
            fichier.seek(0)
        except (AttributeError, OSError):
            pass
    if not donnees:
        raise ErreurCouverture("Le fichier envoyé est vide.")
    if len(donnees) > TAILLE_MAX_SOURCE:
        raise ErreurCouverture(
            "L'image ne doit pas dépasser 10 Mo."
        )
    return donnees


def _ouvrir_image(donnees: bytes) -> Image.Image:
    try:
        with Image.open(BytesIO(donnees)) as source:
            source.seek(0)
            largeur, hauteur = source.size
            if (
                largeur <= 0
                or hauteur <= 0
                or largeur * hauteur > PIXELS_MAX
            ):
                raise ErreurCouverture(
                    "Les dimensions de l'image sont trop importantes."
                )
            image = ImageOps.exif_transpose(source)
            if image is source:
                image = source.copy()
            image.load()
    except ErreurCouverture:
        raise
    except (
        Image.DecompressionBombError,
        UnidentifiedImageError,
        OSError,
        ValueError,
    ) as exc:
        raise ErreurCouverture(
            "Le fichier doit être une image valide (PNG, JPEG, WebP, GIF…)."
        ) from exc
    if image.mode in ("RGBA", "LA") or (
        image.mode == "P" and "transparency" in image.info
    ):
        return image.convert("RGBA")
    return image.convert("RGB")


def _encoder_webp(image: Image.Image, qualite: int) -> bytes:
    tampon = BytesIO()
    image.save(
        tampon,
        format="WEBP",
        quality=qualite,
        method=4,
        optimize=True,
    )
    return tampon.getvalue()


def _optimiser(image: Image.Image) -> bytes:
    image.thumbnail((DIMENSION_MAX, DIMENSION_MAX), Image.Resampling.LANCZOS)
    qualite = QUALITE_INITIALE
    while True:
        donnees = _encoder_webp(image, qualite)
        if len(donnees) <= POIDS_CIBLE:
            return donnees
        if qualite > QUALITE_MIN:
            qualite = max(QUALITE_MIN, qualite - PAS_QUALITE)
            continue
        largeur, hauteur = image.size
        if max(largeur, hauteur) <= DIMENSION_MIN:
            return donnees
        image.thumbnail(
            (
                max(1, int(largeur * FACTEUR_REDUCTION)),
                max(1, int(hauteur * FACTEUR_REDUCTION)),
            ),
            Image.Resampling.LANCZOS,
        )


def convertir_couverture_webp(
    fichier, legacy_notice_id: int
) -> tuple[str, ContentFile]:
    """Convertit et optimise une image en WebP ; retourne (nom, contenu)."""
    donnees = _lire_source(fichier)
    image = _ouvrir_image(donnees)
    webp = _optimiser(image)
    empreinte = hashlib.sha1(webp).hexdigest()[:12]
    nom = f"catalogue/couvertures/{legacy_notice_id}-{empreinte}.webp"
    return nom, ContentFile(webp)
