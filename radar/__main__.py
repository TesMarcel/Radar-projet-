"""Point d'entrée : `uv run python -m radar`.

Lance tous les collecteurs actifs et met à jour data/opportunites.json.
Code de sortie : 0 si tout va bien, 1 si une source ou le fichier est en erreur.
"""

import argparse
import logging
import sys
from pathlib import Path

from radar.collecte import lancer
from radar.collecteurs import TOUS
from radar.modeles import maintenant
from radar.stockage import FICHIER_PAR_DEFAUT, ErreurStockage

journal = logging.getLogger("radar")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="radar", description="Hackathon Radar")
    parser.add_argument(
        "--donnees",
        type=Path,
        default=FICHIER_PAR_DEFAUT,
        help=f"fichier des opportunités (défaut : {FICHIER_PAR_DEFAUT})",
    )
    parser.add_argument("-v", "--verbeux", action="store_true", help="plus de détails")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbeux else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s : %(message)s",
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)  # évite les doublons de journal

    try:
        bilan = lancer(TOUS, args.donnees, maintenant())
    except ErreurStockage as erreur:
        journal.error("%s", erreur)
        return 1

    return 1 if bilan.sources_en_erreur else 0


if __name__ == "__main__":
    sys.exit(main())
