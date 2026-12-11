"""Contrat commun à tous les collecteurs.

Ajouter une source = écrire une classe qui respecte ce contrat, puis
l'ajouter à la liste `TOUS` dans `radar/collecteurs/__init__.py`.
"""

import html
import re
from datetime import datetime
from typing import Protocol

from pydantic import HttpUrl, TypeAdapter, ValidationError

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


_ADAPTATEUR_URL = TypeAdapter(HttpUrl)


def url_ou_none(valeur: object) -> HttpUrl | None:
    """Lien web valide (http ou https), sinon None."""
    texte = texte_ou_none(valeur, 2000)
    if texte is None:
        return None
    try:
        return _ADAPTATEUR_URL.validate_python(texte)
    except ValidationError:
        return None


def themes_propres(valeurs: object, maximum: int = 15) -> list[str]:
    """Liste de thèmes nettoyée : textes courts, sans doublon, dans l'ordre d'origine."""
    if not isinstance(valeurs, list):
        return []
    resultat: list[str] = []
    for v in valeurs:
        t = texte_ou_none(v, 60)
        if t and t not in resultat:
            resultat.append(t)
    return resultat[:maximum]


def sans_html(valeur: object) -> object:
    """Retire les balises HTML et décode les entités (« &amp; » -> « & »)."""
    if not isinstance(valeur, str):
        return valeur
    return html.unescape(re.sub(r"<[^>]*>", "", valeur))
