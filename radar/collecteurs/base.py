"""Contrat commun à tous les collecteurs.

Ajouter une source = écrire une classe qui respecte ce contrat, puis
l'ajouter à la liste `TOUS` dans `radar/collecteurs/__init__.py`.
"""

from datetime import datetime
from typing import Protocol

from radar.modeles import Opportunite
from radar.reseau import ClientWeb


class ErreurCollecte(Exception):
    """La source a répondu, mais pas dans le format attendu."""


class Collecteur(Protocol):
    nom: str  # identique au champ `source` des opportunités produites
    domaines: tuple[str, ...]  # seuls domaines que ce collecteur peut appeler
    delai_min: float  # secondes minimum entre deux requêtes (robots.txt)

    def collecter(self, client: ClientWeb, maintenant: datetime) -> list[Opportunite]: ...


def texte_ou_none(valeur: object, longueur_max: int) -> str | None:
    """Nettoie un texte venant d'une source : vide => None, trop long => tronqué."""
    if not isinstance(valeur, str):
        return None
    valeur = valeur.strip()
    if not valeur:
        return None
    if len(valeur) > longueur_max:
        valeur = valeur[: longueur_max - 1].rstrip() + "…"
    return valeur
