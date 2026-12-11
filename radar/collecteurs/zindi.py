"""Collecteur Zindi : compétitions de data science et d'IA, plateforme africaine.

Source : API publique https://api.zindi.world/v1/competitions (JSON utilisé par
leur site ; Zindi a quitté zindi.africa pour zindi.world).

Règles respectées :
- pas de robots.txt publié (aucune restriction déclarée) ;
- une seule requête par jour, filtrée sur les compétitions ouvertes ;
- pas de copie des descriptions, lien vers la page Zindi.
"""

import logging
import re
from datetime import datetime
from typing import Any

from radar.collecteurs.base import ErreurCollecte, texte_ou_none
from radar.modeles import Format, Opportunite, TypeOpportunite
from radar.reseau import ClientWeb

journal = logging.getLogger(__name__)

URL_API = "https://api.zindi.world/v1/competitions"
_IDENTIFIANT = re.compile(r"^[A-Za-z0-9-]{1,150}$")


def _recompense(c: dict[str, Any]) -> str | None:
    montant = texte_ou_none(c.get("reward"), 200)
    if c.get("reward_type") == "points":
        return "Points Zindi uniquement (pas de prix en argent)"
    if c.get("reward_type") == "knowledge":
        return "Compétition d'apprentissage (pas de prix)"
    return montant


def _eligibilite(c: dict[str, Any]) -> str | None:
    conditions = []
    if c.get("is_access_restricted"):
        conditions.append("Accès restreint (conditions sur la page Zindi)")
    if c.get("secret_code_required"):
        conditions.append("Code d'accès requis")
    if c.get("is_beginner_friendly"):
        conditions.append("Adaptée aux débutants")
    return " ; ".join(conditions) or None


def convertir(c: dict[str, Any], maintenant: datetime) -> Opportunite:
    identifiant = str(c["id"])
    if not _IDENTIFIANT.match(identifiant):
        raise ValueError("identifiant Zindi inattendu")
    organisation = c.get("organization")
    if isinstance(organisation, dict):
        organisation = organisation.get("name")

    return Opportunite(
        source="zindi",
        id_source=identifiant,
        titre=texte_ou_none(c.get("title"), 300) or "",
        url=f"https://zindi.world/competitions/{identifiant}",  # construit par nous, pas copié
        type=TypeOpportunite.DATA_SCIENCE,
        organisateur=texte_ou_none(organisation, 200),
        format=Format.EN_LIGNE,
        date_debut=c.get("start_time"),
        date_fin=c.get("end_time"),
        date_limite_inscription=c.get("entries_close_at"),
        recompenses=_recompense(c),
        eligibilite=_eligibilite(c),
        premiere_detection=maintenant,
        derniere_mise_a_jour=maintenant,
    )


class CollecteurZindi:
    nom = "zindi"
    domaines = ("api.zindi.world",)
    delai_min = 10.0

    def collecter(self, client: ClientWeb, maintenant: datetime) -> list[Opportunite]:
        brut = client.get_json(URL_API, params={"status": "open", "per_page": 50})
        if not isinstance(brut, dict) or not isinstance(brut.get("data"), list):
            raise ErreurCollecte("réponse Zindi inattendue")
        resultats: list[Opportunite] = []
        for c in brut["data"]:
            try:
                if not isinstance(c, dict):
                    raise TypeError("compétition qui n'est pas un objet JSON")
                if c.get("open") is False:
                    continue  # double sécurité si le filtre côté Zindi changeait
                resultats.append(convertir(c, maintenant))
            except (KeyError, TypeError, ValueError) as erreur:
                ident = c.get("id", "?") if isinstance(c, dict) else "?"
                journal.warning("compétition Zindi %s ignorée : %s", ident, erreur)
        return resultats
