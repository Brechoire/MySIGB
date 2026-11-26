"""Chargement minimal d'un fichier .env, sans dépendance externe.

Le fichier est facultatif. Les variables déjà présentes dans l'environnement
ont toujours la priorité : un fichier .env local ne peut pas écraser une
variable exportée par le système ou le conteneur.
"""
import os
import re
from pathlib import Path

_CLE_VALIDE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def charger_env(chemin, environ=None):
    """Charge les paires ``CLE=valeur`` de ``chemin`` dans ``environ``.

    - ignore les lignes vides, les commentaires et les lignes sans ``=`` ;
    - accepte le préfixe ``export `` et les valeurs entre guillemets ;
    - ne remplace jamais une variable déjà définie.
    """
    if environ is None:
        environ = os.environ

    chemin = Path(chemin)
    if not chemin.is_file():
        return

    for ligne in chemin.read_text(encoding="utf-8-sig").splitlines():
        ligne = ligne.strip()
        if not ligne or ligne.startswith("#"):
            continue
        if ligne.startswith("export "):
            ligne = ligne[len("export "):].strip()
        if "=" not in ligne:
            continue

        cle, valeur = ligne.split("=", 1)
        cle = cle.strip()
        if not _CLE_VALIDE.fullmatch(cle) or cle in environ:
            continue

        valeur = valeur.strip()
        if len(valeur) >= 2 and valeur[0] == valeur[-1] and valeur[0] in ("'", '"'):
            valeur = valeur[1:-1]
        environ[cle] = valeur
