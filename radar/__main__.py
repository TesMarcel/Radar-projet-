"""Point d'entrée : `uv run python -m radar`.

Pour l'instant (M1), le radar ne fait que lire les données existantes.
La collecte arrive avec M2.
"""

import argparse
import logging
import sys
from pathlib import Path

from radar.stockage import FICHIER_PAR_DEFAUT, ErreurStockage, charger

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

    try:
        opportunites = charger(args.donnees)
    except ErreurStockage as erreur:
        journal.error("%s", erreur)
        return 1

    journal.info("%d opportunité(s) dans %s", len(opportunites), args.donnees)
    journal.info("Aucun collecteur actif pour l'instant (arrive avec M2).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
