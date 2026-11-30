import re
from pathlib import Path

import markdown as _markdown
import nh3
from django.conf import settings
from markdown.extensions import Extension
from markdown.treeprocessors import Treeprocessor, etree

NOM_PLAN_VALIDE = re.compile(r"^[0-9]{3}-[a-z0-9-]+$")
NUMERO_COURT_VALIDE = re.compile(r"^[0-9]{3}$")


def _dossier_workflow(base_dir=None) -> Path:
    if base_dir is not None:
        return _normaliser_base(base_dir)
    return Path(settings.BASE_DIR) / "workflow"


def _normaliser_base(base_dir) -> Path:
    chemin = Path(base_dir)
    # Les tests service passent directement le dossier contenant les plans,
    # les vues passent BASE_DIR (qui contient un sous-dossier workflow/).
    if (chemin / "workflow").is_dir():
        return chemin / "workflow"
    return chemin


def _lire_titre(fichier: Path, defaut: str) -> str:
    try:
        for ligne in fichier.read_text(encoding="utf-8").splitlines():
            if ligne.startswith("# "):
                return ligne[2:].strip() or defaut
    except OSError:
        pass
    return defaut


TITRES_ANGLAIS = frozenset(
    {
        "Architecture",
        "Common Rationalizations",
        "Debugging Integration",
        "Execution Handoff",
        "File Structure",
        "Final Rule",
        "Global Constraints",
        "Goal",
        "Good Tests",
        "Interfaces",
        "Overview",
        "Plan Document Header",
        "Red Flags",
        "Review Focus",
        "Self-Review",
        "Step Granularity",
        "Task Structure",
        "Tasks",
        "Tech Stack",
        "The Iron Law",
        "The Rule",
        "Verification",
        "Verification Checklist",
        "When Stuck",
        "When to Use",
    }
)


class _EntetesTableaux(Treeprocessor):
    """Ajoute légende, `scope="col"` et scroll clavier aux tableaux Markdown."""

    def _traiter(self, parent, dernier_titre=None):
        for index, enfant in enumerate(list(parent)):
            if enfant.tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
                dernier_titre = "".join(enfant.itertext()).strip() or dernier_titre
            elif enfant.tag == "table":
                if enfant.find("caption") is None:
                    legende = etree.Element("caption")
                    legende.text = (
                        f"Tableau : {dernier_titre}"
                        if dernier_titre
                        else "Tableau de données"
                    )
                    enfant.insert(0, legende)
                for entete in enfant.iter("th"):
                    entete.set("scope", "col")
                parent.remove(enfant)
                conteneur = etree.Element("div")
                conteneur.set("class", "overflow-x-auto")
                conteneur.set("role", "region")
                conteneur.set(
                    "aria-label",
                    f"Tableau : {dernier_titre}"
                    if dernier_titre
                    else "Tableau de données",
                )
                conteneur.set("tabindex", "0")
                conteneur.append(enfant)
                parent.insert(index, conteneur)
            else:
                dernier_titre = self._traiter(enfant, dernier_titre)
        return dernier_titre

    def run(self, root):
        self._traiter(root)
        return root


class _LangueTitres(Treeprocessor):
    """Déclare la langue des titres de plan rédigés en anglais."""

    def run(self, root):
        for titre in root.iter():
            if titre.tag not in {"h1", "h2", "h3", "h4", "h5", "h6"}:
                continue
            texte = "".join(titre.itertext()).strip()
            if texte in TITRES_ANGLAIS:
                titre.set("lang", "en")
        return root


class _AccessibiliteMarkdownExtension(Extension):
    def extendMarkdown(self, md):
        md.treeprocessors.register(
            _EntetesTableaux(md),
            "entetes_tableaux",
            5,
        )
        md.treeprocessors.register(
            _LangueTitres(md),
            "langue_titres",
            4,
        )


# Allowlist nh3 : tags par défaut de nh3, attributs restreints à ceux produits
# par le Markdown (liens, images, code) et par nos treeprocessors d'accessibilité
# (conteneur de tableau scrollable au clavier, langue des titres, portées).
# Tout le reste (script, style, iframe, form, on*, ...) est supprimé.
_ATTRIBUTS_AUTORISES = {
    "a": {"href", "title"},
    "code": {"class"},
    "div": {"aria-label", "class", "role", "tabindex"},
    "h1": {"lang"},
    "h2": {"lang"},
    "h3": {"lang"},
    "h4": {"lang"},
    "h5": {"lang"},
    "h6": {"lang"},
    "img": {"alt", "src", "title"},
    "td": {"colspan", "rowspan"},
    "th": {"scope"},
}


def rendre_markdown(texte: str) -> str:
    if not texte or not texte.strip():
        return ""
    html = _markdown.markdown(
        texte,
        extensions=["fenced_code", "tables", _AccessibiliteMarkdownExtension()],
    )
    # Python-Markdown laisse passer le HTML brut : on neutralise scripts,
    # gestionnaires d'événements et balises actives, tout en conservant les
    # attributs ajoutés par nos treeprocessors (tableaux accessibles, langue
    # des titres, coloration des blocs de code).
    return nh3.clean(html, attributes=_ATTRIBUTS_AUTORISES)


def list_plans(base_dir=None) -> list[dict]:
    dossier = _dossier_workflow(base_dir) if base_dir is None else _normaliser_base(base_dir)
    if not dossier.is_dir():
        return []
    plans = []
    for entree in sorted(dossier.iterdir()):
        if not entree.is_dir() or not NOM_PLAN_VALIDE.match(entree.name):
            continue
        fichier = entree / "plan.md"
        plans.append(
            {
                "numero": entree.name[:3],
                "nom": entree.name,
                "titre": _lire_titre(fichier, entree.name) if fichier.is_file() else entree.name,
                "chemin": entree,
            }
        )
    return plans


def get_plan(numero: str, base_dir=None) -> dict | None:
    if not isinstance(numero, str):
        return None
    numero = numero.strip()
    dossier = _dossier_workflow(base_dir) if base_dir is None else _normaliser_base(base_dir)
    candidat: Path | None = None
    if NOM_PLAN_VALIDE.match(numero):
        candidat = dossier / numero
    elif NUMERO_COURT_VALIDE.match(numero):
        trouves = sorted(dossier.glob(f"{numero}-*")) if dossier.is_dir() else []
        if len(trouves) == 1 and trouves[0].is_dir():
            candidat = trouves[0]
        else:
            return None
    else:
        return None
    try:
        resolu = candidat.resolve()
        racine = dossier.resolve()
    except OSError:
        return None
    if not resolu.is_relative_to(racine) or not resolu.is_dir():
        return None
    fichier = resolu / "plan.md"
    contenu = ""
    if fichier.is_file():
        try:
            contenu = fichier.read_text(encoding="utf-8")
        except OSError:
            contenu = ""
    return {
        "numero": resolu.name[:3],
        "nom": resolu.name,
        "titre": _lire_titre(fichier, resolu.name) if fichier.is_file() else resolu.name,
        "contenu": contenu,
        "chemin": resolu,
    }
