"""Point d'entrée : `uv run python -m radar`.

Lance tous les collecteurs actifs, met à jour data/opportunites.json,
puis envoie les alertes sur les canaux configurés.

Options utiles :
  --apercu        affiche les messages au lieu de les envoyer
  --sans-alertes  n'envoie rien

Code de sortie : 0 si tout va bien, 1 si une source, une alerte ou le fichier est en erreur.
"""

import argparse
import logging
import os
import sys
from pathlib import Path

from radar.alertes import resume as alertes
from radar.alertes.canaux import charger_canaux, envoyer_partout
from radar.collecte import lancer
from radar.collecteurs import TOUS
from radar.modeles import maintenant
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
    alertes_options = parser.add_mutually_exclusive_group()
    alertes_options.add_argument(
        "--apercu", action="store_true", help="affiche les alertes au lieu de les envoyer"
    )
    alertes_options.add_argument("--sans-alertes", action="store_true", help="n'envoie aucune alerte")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbeux else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s : %(message)s",
    )

    instant = maintenant()
    try:
        bilan = lancer(TOUS, args.donnees, instant)
        donnees = charger(args.donnees)
    except ErreurStockage as erreur:
        journal.error("%s", erreur)
        return 1

    echecs_alertes: list[str] = []
    if not args.sans_alertes:
        resume = alertes.construire(bilan, donnees, instant)
        if args.apercu:
            if resume.vide:
                print("(rien à signaler : aucune alerte ne serait envoyée)")
            else:
                print("===== Version longue (email, Telegram) =====")
                print(alertes.texte_long(resume, os.environ.get("RADAR_URL_TABLEAU")))
                print("===== Version courte (ntfy, WhatsApp) =====")
                print(alertes.titre(resume))
                print(alertes.texte_court(resume))
        else:
            canaux = charger_canaux(os.environ)
            if not canaux:
                journal.info("aucun canal d'alerte configuré")
            echecs_alertes = envoyer_partout(resume, canaux)

    return 1 if bilan.sources_en_erreur or echecs_alertes else 0


if __name__ == "__main__":
    sys.exit(main())
