import re
from functools import lru_cache
from pathlib import Path

import markdown as _markdown
import nh3
from django.conf import settings
from markdown.extensions import Extension
from markdown.extensions.toc import TocExtension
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


class _CasesACocher(Treeprocessor):
    """Rend les cases des todolists (`- [x]` / `- [ ]`) en pastilles CSS.

    Remplace le marqueur textuel par une pastille décorative (`aria-hidden`) suivie
    d'une mention d'état réservée aux lecteurs d'écran ; le texte du `<li>` reste
    le libellé. Pas de `<input>` : `nh3` le supprimerait et une case désactivée
    n'apporte rien au clavier.
    """

    _MARQUEUR = re.compile(r"^\[([ xX])\]\s*")

    def run(self, root):
        for puce in root.iter("li"):
            # Liste serrée : marqueur dans le texte du <li> ; liste lâche :
            # marqueur dans le texte du premier <p> enfant.
            conteneur = puce
            texte = puce.text or ""
            correspondance = self._MARQUEUR.match(texte)
            if not correspondance and len(puce) and puce[0].tag == "p":
                conteneur = puce[0]
                texte = conteneur.text or ""
                correspondance = self._MARQUEUR.match(texte)
            if not correspondance:
                continue
            cochee = correspondance.group(1).lower() == "x"
            puce.set("class", "tache " + ("tache-faite" if cochee else "tache-a-faire"))
            reste = texte[correspondance.end() :]
            conteneur.text = ""
            etat = etree.Element("span")
            etat.set("class", "etat-tache")
            etat.text = "Tâche effectuée : " if cochee else "Tâche à faire : "
            etat.tail = reste
            pastille = etree.Element("span")
            pastille.set("class", "case")
            pastille.set("aria-hidden", "true")
            # Insertion en tête pour conserver l'ordre même si l'élément
            # contient déjà des enfants (code, lien, sous-liste...).
            conteneur.insert(0, etat)
            conteneur.insert(0, pastille)
        return root


class _SectionsPlans(Treeprocessor):
    """Regroupe chaque section `h2` dans un conteneur carte.

    Le titre et le contenu qui suit (jusqu'au prochain `h1`/`h2`) sont déplacés
    dans un `<div class=\"section-plan\">` labellisé par le titre quand `toc` lui
    a donné un `id`. Exécuté après `toc` (priorité inférieure).
    """

    def run(self, root):
        section = None
        for enfant in list(root):
            if enfant.tag == "h1":
                section = None
            elif enfant.tag == "h2":
                section = etree.Element("div")
                section.set("class", "section-plan")
                identifiant = enfant.get("id")
                if identifiant:
                    section.set("role", "region")
                    section.set("aria-labelledby", identifiant)
                index = list(root).index(enfant)
                root.remove(enfant)
                section.append(enfant)
                root.insert(index, section)
            elif section is not None:
                root.remove(enfant)
                section.append(enfant)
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
        md.treeprocessors.register(
            _CasesACocher(md),
            "cases_a_cocher",
            3,
        )
        md.treeprocessors.register(
            _SectionsPlans(md),
            "sections_plans",
            2,
        )


# Allowlist nh3 : tags par défaut de nh3, attributs restreints à ceux produits
# par le Markdown (liens, images, code) et par nos treeprocessors d'accessibilité
# (conteneur de tableau scrollable au clavier, langue des titres, portées, ancres
# `toc`, cartes de section, cases des todolists).
# Tout le reste (script, style, iframe, form, input, on*, ...) est supprimé.
# Note : `input` et `section` ne sont pas émis justement parce que nh3 les
# supprimerait ; les cases et les cartes utilisent `span`/`div` + CSS dédié.
_ATTRIBUTS_AUTORISES = {
    "a": {"href", "title"},
    "code": {"class"},
    "div": {"aria-label", "aria-labelledby", "class", "role", "tabindex"},
    "h1": {"id", "lang"},
    "h2": {"id", "lang"},
    "h3": {"id", "lang"},
    "h4": {"id", "lang"},
    "h5": {"id", "lang"},
    "h6": {"id", "lang"},
    "img": {"alt", "src", "title"},
    "li": {"class"},
    "span": {"aria-hidden", "class"},
    "td": {"colspan", "rowspan"},
    "th": {"scope"},
}


def _convertir(texte: str, sommaire: bool = False):
    """Convertit le Markdown et assainit le HTML ; avec `sommaire`, renvoie
    aussi la table des matières (`toc_tokens` aplatie : niveau, ancre, libellé)."""
    if not texte or not texte.strip():
        return ("", []) if sommaire else ""
    convertisseur = _markdown.Markdown(
        extensions=["fenced_code", "tables", TocExtension(), _AccessibiliteMarkdownExtension()]
    )
    html = convertisseur.convert(texte)
    # Python-Markdown laisse passer le HTML brut : on neutralise scripts,
    # gestionnaires d'événements et balises actives, tout en conservant les
    # attributs ajoutés par nos treeprocessors (tableaux accessibles, langue
    # des titres, ancres, cartes de section, cases, coloration des blocs).
    propre = nh3.clean(html, attributes=_ATTRIBUTS_AUTORISES)
    if not sommaire:
        return propre
    entrees = []

    def _aplatir(noeuds):
        for noeud in noeuds:
            entrees.append(
                {"niveau": noeud["level"], "ancre": noeud["id"], "libelle": noeud["name"]}
            )
            _aplatir(noeud.get("children", []))

    _aplatir(convertisseur.toc_tokens)
    return propre, entrees


def rendre_markdown(texte: str) -> str:
    return _convertir(texte)


def rendre_markdown_avec_sommaire(texte: str) -> tuple[str, list[dict]]:
    """Variante pour la page détail : HTML assaini + sommaire (niveau, ancre, libellé)."""
    resultat = _convertir(texte, sommaire=True)
    if isinstance(resultat, str):
        return resultat, []
    return resultat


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


@lru_cache(maxsize=8)
def _dernier_nom_plan_cache(dossier: str, mtime_ns: int) -> str | None:
    """Calcule le dernier plan pour un dossier et un ``mtime`` donnés.

    Le couple (chemin, mtime) sert de clé de cache : un ajout, une suppression
    ou un renommage de dossier dans ``workflow/`` change le mtime du parent et
    invalide donc le résultat sans relire le dossier à chaque requête.
    """
    try:
        noms = [
            entree.name
            for entree in Path(dossier).iterdir()
            if entree.is_dir() and NOM_PLAN_VALIDE.match(entree.name)
        ]
    except OSError:
        return None
    return max(noms) if noms else None


def dernier_nom_plan(base_dir=None) -> str | None:
    """Renvoie le nom du plan le plus récent, ou ``None``.

    Seuls les noms de dossiers sont examinés : le pied de page n'a pas besoin
    de lire les titres des ``plan.md`` à chaque requête. Le résultat est mis en
    cache tant que le dossier ``workflow/`` n'a pas changé.
    """
    dossier = (
        _dossier_workflow(base_dir) if base_dir is None else _normaliser_base(base_dir)
    )
    if not dossier.is_dir():
        return None
    try:
        mtime_ns = dossier.stat().st_mtime_ns
    except OSError:
        return None
    return _dernier_nom_plan_cache(str(dossier), mtime_ns)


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
