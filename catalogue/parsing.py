"""Outils de lecture en flux des dumps SQL PMB (aucune donnée accumulée)."""
import re

CREATE_RE = re.compile(
    r"^CREATE TABLE (?:IF NOT EXISTS )?`([^`]+)`", re.IGNORECASE
)
INSERT_RE = re.compile(
    r"^INSERT(?: IGNORE)? INTO `([^`]+)`\s*"
    r"(?:\((?P<colonnes>[^)]*)\))?\s*VALUES",
    re.IGNORECASE,
)
COLONNE_RE = re.compile(r"^\s*`([^`]+)`\s+")
COLONNE_INSERT_RE = re.compile(r"`([^`]+)`")

# Échappements des chaînes MySQL. Les séquences inconnues perdent le
# backslash ; ``\%`` et ``\_`` le conservent (motifs LIKE).
ECHAPPEMENTS = {
    "0": "\x00",
    "b": "\b",
    "n": "\n",
    "r": "\r",
    "t": "\t",
    "Z": "\x1a",
    "\\": "\\",
    "'": "'",
    '"': '"',
    "%": "\\%",
    "_": "\\_",
}


def decode_robuste(brute: bytes) -> str:
    """Décode une ligne : utf-8 strict, sinon cp1252, sinon latin-1."""
    try:
        return brute.decode("utf-8")
    except UnicodeDecodeError:
        pass
    try:
        return brute.decode("cp1252")
    except UnicodeDecodeError:
        return brute.decode("latin-1")


def instruction_complete(texte: str) -> bool:
    """Vrai si ``texte`` contient une instruction terminée par ``;``.

    Le point-virgule doit être hors chaîne, identifiant (backticks) et
    commentaire (``--``, ``#``, ``/* ... */``).
    """
    guillemet = None
    i, n = 0, len(texte)
    while i < n:
        c = texte[i]
        if guillemet:
            if guillemet != "`" and c == "\\" and i + 1 < n:
                i += 2
                continue
            if c == guillemet:
                if i + 1 < n and texte[i + 1] == guillemet:
                    i += 2
                    continue
                guillemet = None
            i += 1
            continue
        if c in "'\"`":
            guillemet = c
            i += 1
            continue
        if c == "#" or (c == "-" and texte[i:i + 2] == "--"):
            fin = texte.find("\n", i)
            if fin == -1:
                return False
            i = fin + 1
            continue
        if c == "/" and texte[i:i + 2] == "/*":
            fin = texte.find("*/", i + 2)
            if fin == -1:
                return False
            i = fin + 2
            continue
        if c == ";":
            return True
        i += 1
    return False


def iter_tuples(corps: str):
    """Génère les tuples ``(...)`` de premier niveau d'une clause VALUES."""
    profondeur, debut, guillemet = 0, None, None
    i, n = 0, len(corps)
    while i < n:
        c = corps[i]
        if guillemet:
            if guillemet != "`" and c == "\\" and i + 1 < n:
                i += 2
                continue
            if c == guillemet:
                if i + 1 < n and corps[i + 1] == guillemet:
                    i += 2
                    continue
                guillemet = None
            i += 1
            continue
        if c in "'\"`":
            guillemet = c
            i += 1
            continue
        if c == "(":
            if profondeur == 0:
                debut = i
            profondeur += 1
        elif c == ")":
            profondeur -= 1
            if profondeur == 0 and debut is not None:
                yield corps[debut:i + 1]
                debut = None
        elif c == ";" and profondeur == 0:
            break
        i += 1
    if profondeur != 0 or guillemet is not None:
        raise ValueError("tuple non terminé")


def decouper_valeurs(texte: str):
    """Découpe ``(a,'b',NULL,...)`` en str / None / int / float."""
    valeurs, i, n = [], 0, len(texte)
    while i < n:
        while i < n and texte[i] in " (, \t\r\n":
            i += 1
        if i >= n or texte[i] == ")":
            break
        if texte[i] == "'":
            i += 1
            tampon = []
            while i < n:
                c = texte[i]
                if c == "\\" and i + 1 < n:
                    suivant = texte[i + 1]
                    tampon.append(ECHAPPEMENTS.get(suivant, suivant))
                    i += 2
                    continue
                if c == "'":
                    if i + 1 < n and texte[i + 1] == "'":
                        tampon.append("'")
                        i += 2
                        continue
                    i += 1
                    break
                tampon.append(c)
                i += 1
            else:
                raise ValueError("chaîne non terminée")
            valeurs.append("".join(tampon))
        else:
            j = i
            while j < n and texte[j] not in ",)":
                j += 1
            brut = texte[i:j].strip()
            if brut == "NULL":
                valeurs.append(None)
            elif re.fullmatch(r"-?\d+", brut):
                valeurs.append(int(brut))
            elif re.fullmatch(r"-?\d+\.\d+", brut):
                valeurs.append(float(brut))
            elif brut == "":
                raise ValueError("valeur vide")
            else:
                valeurs.append(brut)
            i = j
        while i < n and texte[i] in " \t\r\n":
            i += 1
        if i < n and texte[i] == ",":
            i += 1
    return valeurs


def colonnes_create(bloc: str) -> list[str]:
    """Ordre des colonnes d'un bloc CREATE TABLE."""
    return [m.group(1) for ligne in bloc.splitlines() if (m := COLONNE_RE.match(ligne))]


def colonnes_insert(bloc: str) -> list[str]:
    """Colonnes d'une liste explicite ``(`a`, `b`)`` d'un INSERT."""
    return COLONNE_INSERT_RE.findall(bloc)
