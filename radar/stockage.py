"""Lecture et écriture des opportunités dans un fichier JSON.

Le fichier est commité dans git : chaque exécution du radar laisse donc une
trace, et `git log` / `git diff` donnent l'historique gratuitement.

Pour que ces différences restent lisibles, l'écriture est déterministe :
mêmes données => exactement le même fichier (tri par clé, indentation fixe).
"""

import json
import os
import tempfile
from collections.abc import Iterable
from pathlib import Path

from radar.modeles import Opportunite

FICHIER_PAR_DEFAUT = Path("data/opportunites.json")
VERSION_FORMAT = 1


class ErreurStockage(Exception):
    """Le fichier de données est illisible ou incohérent."""


def charger(chemin: Path = FICHIER_PAR_DEFAUT) -> dict[str, Opportunite]:
    """Charge les opportunités, indexées par leur clé. Fichier absent => vide."""
    if not chemin.exists():
        return {}

    try:
        contenu = json.loads(chemin.read_text(encoding="utf-8"))
    except json.JSONDecodeError as erreur:
        raise ErreurStockage(f"{chemin} n'est pas un JSON valide : {erreur}") from erreur

    if not isinstance(contenu, dict) or contenu.get("version") != VERSION_FORMAT:
        raise ErreurStockage(
            f"{chemin} : version de format inattendue (attendu {VERSION_FORMAT})"
        )

    opportunites: dict[str, Opportunite] = {}
    for brut in contenu.get("opportunites", []):
        opp = Opportunite.model_validate(brut)
        if opp.cle in opportunites:
            raise ErreurStockage(f"{chemin} : clé en double {opp.cle!r}")
        opportunites[opp.cle] = opp
    return opportunites


def sauvegarder(
    opportunites: Iterable[Opportunite], chemin: Path = FICHIER_PAR_DEFAUT
) -> None:
    """Écrit les opportunités de façon déterministe et atomique.

    Atomique : on écrit d'abord un fichier temporaire, puis on le renomme.
    Si le programme s'arrête au milieu, l'ancien fichier reste intact.
    """
    triees = sorted(opportunites, key=lambda o: o.cle)
    cles = [o.cle for o in triees]
    if len(cles) != len(set(cles)):
        raise ErreurStockage("plusieurs opportunités ont la même clé")

    contenu = {
        "version": VERSION_FORMAT,
        "nombre": len(triees),
        "opportunites": [o.model_dump(mode="json") for o in triees],
    }
    texte = json.dumps(contenu, ensure_ascii=False, indent=2) + "\n"

    chemin.parent.mkdir(parents=True, exist_ok=True)
    descripteur, temporaire = tempfile.mkstemp(
        dir=chemin.parent, prefix=f".{chemin.name}.", suffix=".tmp"
    )
    try:
        with os.fdopen(descripteur, "w", encoding="utf-8") as fichier:
            fichier.write(texte)
        # mkstemp crée le fichier en lecture privée (600) ; ce fichier est public par nature.
        os.chmod(temporaire, 0o644)
        os.replace(temporaire, chemin)
    except BaseException:
        Path(temporaire).unlink(missing_ok=True)
        raise
