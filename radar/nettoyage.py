"""Nettoyage après collecte : expiration, purge, doublons.

Uniquement des règles déterministes (pas d'IA) : simples, explicables, testées.
Rien n'est perdu : un doublon est marqué, pas supprimé, et la purge des
vieilles fiches reste consultable dans l'historique git.
"""

import logging
import re
import unicodedata
from datetime import date, datetime, timedelta
from typing import TYPE_CHECKING

from radar.modeles import Opportunite, Statut

if TYPE_CHECKING:
    from radar.collecte import Bilan

journal = logging.getLogger(__name__)

DELAI_SANS_DATE_FIN = timedelta(days=7)
CONSERVATION_EXPIREES = timedelta(days=180)


# --- Expiration -------------------------------------------------------------


def _date_de_reference(opp: Opportunite) -> datetime | None:
    if opp.date_fin:
        return opp.date_fin
    if opp.date_debut:
        return opp.date_debut + DELAI_SANS_DATE_FIN
    return None


def est_expiree(opp: Opportunite, maintenant: datetime) -> bool:
    reference = _date_de_reference(opp)
    return reference is not None and reference < maintenant


def mettre_a_jour_expiration(
    donnees: dict[str, Opportunite], maintenant: datetime, bilan: "Bilan"
) -> dict[str, Opportunite]:
    resultat = {}
    for cle, opp in donnees.items():
        if opp.statut is not Statut.ANNULE:
            expiree = est_expiree(opp, maintenant)
            if expiree and opp.statut is not Statut.EXPIRE:
                opp = opp.model_copy(update={"statut": Statut.EXPIRE})
                bilan.expirees.append(cle)
            elif not expiree and opp.statut is Statut.EXPIRE:
                # Dates repoussées par la source : l'opportunité redevient active.
                opp = opp.model_copy(update={"statut": Statut.A_VERIFIER})
                bilan.reactivees.append(cle)
        resultat[cle] = opp
    return resultat


def purger(
    donnees: dict[str, Opportunite], maintenant: datetime, bilan: "Bilan"
) -> dict[str, Opportunite]:
    resultat = {}
    for cle, opp in donnees.items():
        reference = _date_de_reference(opp)
        if (
            opp.statut is Statut.EXPIRE
            and reference is not None
            and reference + CONSERVATION_EXPIREES < maintenant
        ):
            bilan.supprimees.append(cle)
            continue
        resultat[cle] = opp
    return resultat


# --- Doublons ---------------------------------------------------------------


def normaliser_titre(titre: str) -> str:
    """'Hackathon IA — Édition 2027 !' -> 'hackathon ia edition 2027'."""
    sans_accents = "".join(
        c for c in unicodedata.normalize("NFKD", titre) if not unicodedata.combining(c)
    )
    return " ".join(re.sub(r"[^a-z0-9]+", " ", sans_accents.lower()).split())


def normaliser_url(opp: Opportunite) -> str | None:
    if opp.url_officielle is None or not opp.url_officielle.host:
        return None
    hote = opp.url_officielle.host.lower().removeprefix("www.")
    chemin = (opp.url_officielle.path or "").rstrip("/")
    return f"{hote}{chemin}"


def _signatures(opp: Opportunite) -> list[tuple[str, str, date]]:
    """Deux fiches qui partagent une signature décrivent le même événement.

    Le jour de début fait partie de la signature : deux éditions annuelles
    d'un même concours ne sont pas des doublons.
    """
    if opp.date_debut is None:
        return []
    jour = opp.date_debut.date()
    signatures = [("titre", normaliser_titre(opp.titre), jour)]
    if url := normaliser_url(opp):
        signatures.append(("url", url, jour))
    return signatures


def marquer_doublons(
    donnees: dict[str, Opportunite], bilan: "Bilan"
) -> dict[str, Opportunite]:
    """Recalcule entièrement les doublons à chaque exécution (résultat stable)."""
    # Union-find : regroupe les fiches qui partagent au moins une signature.
    parent = {cle: cle for cle in donnees}

    def racine(cle: str) -> str:
        while parent[cle] != cle:
            parent[cle] = parent[parent[cle]]
            cle = parent[cle]
        return cle

    premier_vu: dict[tuple[str, str, date], str] = {}
    for cle in sorted(donnees):
        for signature in _signatures(donnees[cle]):
            if signature in premier_vu:
                parent[racine(cle)] = racine(premier_vu[signature])
            else:
                premier_vu[signature] = cle

    groupes: dict[str, list[str]] = {}
    for cle in donnees:
        groupes.setdefault(racine(cle), []).append(cle)

    resultat = dict(donnees)
    for membres in groupes.values():
        # La fiche principale est la plus ancienne détectée (puis ordre alphabétique).
        principale = min(membres, key=lambda c: (donnees[c].premiere_detection, c))
        for cle in membres:
            attendu = None if cle == principale else principale
            if donnees[cle].doublon_de != attendu:
                resultat[cle] = donnees[cle].model_copy(update={"doublon_de": attendu})
                if attendu is not None:
                    bilan.doublons.append(cle)
    return resultat


# --- Point d'entrée ---------------------------------------------------------


def nettoyer(
    donnees: dict[str, Opportunite], maintenant: datetime, bilan: "Bilan"
) -> dict[str, Opportunite]:
    donnees = mettre_a_jour_expiration(donnees, maintenant, bilan)
    donnees = purger(donnees, maintenant, bilan)
    return marquer_doublons(donnees, bilan)
