"""Collecteur CTFtime : compétitions de cybersécurité (CTF) à venir.

Source : API publique https://ctftime.org/api/ (format JSON).

Conditions de CTFtime respectées :
- usage autorisé : analyse de données, pas de « clone » de CTFtime ;
  on ne garde donc que l'essentiel (pas les descriptions) et chaque fiche
  renvoie vers la page CTFtime de l'événement ;
- robots.txt : Crawl-delay de 10 s ; on ne fait qu'une requête par exécution.
"""

import logging
from datetime import datetime, timedelta
from typing import Any

from pydantic import HttpUrl, TypeAdapter, ValidationError

from radar.collecteurs.base import ErreurCollecte, texte_ou_none
from radar.modeles import Format, Lieu, Opportunite, TypeOpportunite
from radar.reseau import ClientWeb

journal = logging.getLogger(__name__)

URL_API = "https://ctftime.org/api/v1/events/"
HORIZON = timedelta(days=90)  # on regarde les 3 prochains mois
LIMITE = 100

# Restrictions CTFtime traduites ; une valeur inconnue est gardée telle quelle.
RESTRICTIONS = {
    "Open": "Ouvert à tous",
    "Academic": "Réservé aux étudiants / universitaires",
    "Prequalified": "Sur qualification préalable",
    "Invited": "Sur invitation",
    "High-school": "Réservé aux lycéens",
    "Individual": "Individuel (pas d'équipe)",
}

_ADAPTATEUR_URL = TypeAdapter(HttpUrl)


def _url_ou_none(valeur: object) -> HttpUrl | None:
    texte = texte_ou_none(valeur, 2000)
    if texte is None:
        return None
    try:
        return _ADAPTATEUR_URL.validate_python(texte)
    except ValidationError:
        return None


def convertir(evenement: dict[str, Any], maintenant: datetime) -> Opportunite:
    """Transforme un événement de l'API CTFtime en Opportunite."""
    identifiant = int(evenement["id"])  # refuse tout identifiant non numérique

    organisateurs = ", ".join(
        o["name"].strip()
        for o in evenement.get("organizers") or []
        if isinstance(o, dict) and isinstance(o.get("name"), str) and o["name"].strip()
    )

    match evenement.get("onsite"):
        case True:
            format_ = Format.PRESENTIEL
        case False:
            format_ = Format.EN_LIGNE
        case _:
            format_ = Format.INCONNU

    restriction = texte_ou_none(evenement.get("restrictions"), 100)

    return Opportunite(
        source="ctftime",
        id_source=str(identifiant),
        titre=texte_ou_none(evenement.get("title"), 300) or "",
        # Lien construit nous-mêmes : on ne fait pas confiance au champ fourni.
        url=f"https://ctftime.org/event/{identifiant}/",
        url_officielle=_url_ou_none(evenement.get("url")),
        type=TypeOpportunite.CTF,
        organisateur=texte_ou_none(organisateurs, 200),
        format=format_,
        lieu=Lieu(texte=texte_ou_none(evenement.get("location"), 300)),
        date_debut=evenement.get("start"),
        date_fin=evenement.get("finish"),
        recompenses=texte_ou_none(evenement.get("prizes"), 1000),
        eligibilite=RESTRICTIONS.get(restriction, restriction) if restriction else None,
        premiere_detection=maintenant,
        derniere_mise_a_jour=maintenant,
    )


class CollecteurCtftime:
    nom = "ctftime"
    domaines = ("ctftime.org",)
    delai_min = 10.0

    def collecter(self, client: ClientWeb, maintenant: datetime) -> list[Opportunite]:
        brut = client.get_json(
            URL_API,
            params={
                "limit": LIMITE,
                "start": int(maintenant.timestamp()),
                "finish": int((maintenant + HORIZON).timestamp()),
            },
        )
        if not isinstance(brut, list):
            raise ErreurCollecte(f"liste attendue, reçu {type(brut).__name__}")

        resultats: list[Opportunite] = []
        for evenement in brut:
            try:
                if not isinstance(evenement, dict):
                    raise TypeError("événement qui n'est pas un objet JSON")
                resultats.append(convertir(evenement, maintenant))
            except (KeyError, TypeError, ValueError) as erreur:  # ValidationError inclus
                ident = evenement.get("id", "?") if isinstance(evenement, dict) else "?"
                journal.warning("événement CTFtime %s ignoré : %s", ident, erreur)
        return resultats
