"""Orchestration : lance les collecteurs et met à jour le fichier de données.

Règles :
- une source en panne n'empêche pas les autres de tourner ;
- une source en panne n'efface jamais les données déjà connues ;
- une fiche inchangée n'est pas réécrite (historique git propre).
"""

import logging
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import httpx

from radar.collecteurs.base import Collecteur
from radar.antifraude import verifier_tout
from radar.modeles import Opportunite
from radar.nettoyage import nettoyer
from radar.reseau import ClientWeb
from radar.stockage import charger, sauvegarder

journal = logging.getLogger(__name__)

# Champs gérés par le radar lui-même, ignorés pour savoir si une annonce a changé.
_CHAMPS_DE_SUIVI = {
    "premiere_detection",
    "derniere_mise_a_jour",
    "statut",
    "doublon_de",
    "verification",
}


@dataclass
class Bilan:
    nouvelles: list[str] = field(default_factory=list)
    modifiees: list[str] = field(default_factory=list)
    champs_modifies: dict[str, list[str]] = field(default_factory=dict)
    expirees: list[str] = field(default_factory=list)
    reactivees: list[str] = field(default_factory=list)
    supprimees: list[str] = field(default_factory=list)
    doublons: list[str] = field(default_factory=list)
    suspectes: list[str] = field(default_factory=list)
    sources_en_erreur: list[str] = field(default_factory=list)


def _contenu(opp: Opportunite) -> dict:
    return opp.model_dump(mode="json", exclude=_CHAMPS_DE_SUIVI)


def fusionner(
    existantes: dict[str, Opportunite],
    collectees: Iterable[Opportunite],
    maintenant: datetime,
    bilan: Bilan,
) -> dict[str, Opportunite]:
    resultat = dict(existantes)
    for opp in collectees:
        ancienne = existantes.get(opp.cle)
        if ancienne is None:
            bilan.nouvelles.append(opp.cle)
            resultat[opp.cle] = opp
        elif (avant := _contenu(ancienne)) != (apres := _contenu(opp)):
            bilan.modifiees.append(opp.cle)
            bilan.champs_modifies[opp.cle] = sorted(
                c for c in avant.keys() | apres.keys() if avant.get(c) != apres.get(c)
            )
            resultat[opp.cle] = opp.model_copy(
                update={
                    "premiere_detection": ancienne.premiere_detection,
                    "statut": ancienne.statut,
                    "doublon_de": ancienne.doublon_de,
                    "verification": ancienne.verification,
                    "derniere_mise_a_jour": maintenant,
                }
            )
        # sinon : inchangée, on garde l'ancienne telle quelle
    return resultat


def lancer(
    collecteurs: Iterable[Collecteur],
    chemin: Path,
    maintenant: datetime,
    transport: httpx.BaseTransport | None = None,
) -> Bilan:
    bilan = Bilan()
    donnees = charger(chemin)

    for collecteur in collecteurs:
        try:
            with ClientWeb(
                collecteur.domaines, delai_min=collecteur.delai_min, transport=transport
            ) as client:
                collectees = collecteur.collecter(client, maintenant)
        except Exception:
            journal.exception("source %s en erreur, données existantes conservées", collecteur.nom)
            bilan.sources_en_erreur.append(collecteur.nom)
            continue
        journal.info("%s : %d opportunité(s) reçue(s)", collecteur.nom, len(collectees))
        donnees = fusionner(donnees, collectees, maintenant, bilan)

    donnees = nettoyer(donnees, maintenant, bilan)
    donnees = verifier_tout(donnees, maintenant, bilan)
    sauvegarder(donnees.values(), chemin)
    journal.info(
        "bilan : %d nouvelle(s), %d modifiée(s), %d expirée(s), %d réactivée(s), "
        "%d supprimée(s), %d doublon(s), %d suspecte(s), %d au total, %d source(s) en erreur",
        len(bilan.nouvelles),
        len(bilan.modifiees),
        len(bilan.expirees),
        len(bilan.reactivees),
        len(bilan.supprimees),
        len(bilan.doublons),
        len(bilan.suspectes),
        len(donnees),
        len(bilan.sources_en_erreur),
    )
    return bilan
