"""Collecteur MLH (Major League Hacking) : hackathons étudiants à venir.

Source : la page publique https://www.mlh.com/seasons/<saison>/events.
Ses données sont intégrées dans la page au format JSON (balise
<script data-page="app">, application Inertia.js) : on lit ce JSON plutôt
que le HTML visible, c'est plus fiable.

Règles respectées :
- robots.txt de MLH : /seasons/ est autorisé (« Allow: / ») ;
- une seule requête par jour ; lien vers la page MLH de l'événement.

Limite : ce JSON est interne au site, pas une API documentée. Si MLH change
sa page, le collecteur s'arrête proprement (erreur signalée, rien d'effacé).
"""

import json
import logging
import re
from datetime import datetime
from typing import Any

from radar.collecteurs.base import ErreurCollecte, texte_ou_none, themes_propres, url_ou_none
from radar.modeles import Format, Lieu, Opportunite, TypeOpportunite
from radar.reseau import ClientWeb

journal = logging.getLogger(__name__)

_DONNEES = re.compile(r"<script[^>]*\bdata-page=\"app\"[^>]*>(.*?)</script>", re.S)
_SLUG = re.compile(r"^[a-z0-9-]{1,150}$")

FORMATS = {
    "physical": Format.PRESENTIEL,
    "digital": Format.EN_LIGNE,
    "online": Format.EN_LIGNE,
    "virtual": Format.EN_LIGNE,
    "hybrid": Format.HYBRIDE,
}


def saison(maintenant: datetime) -> int:
    """Les saisons MLH vont d'août à juillet et portent le nom de leur seconde année."""
    return maintenant.year + 1 if maintenant.month >= 8 else maintenant.year


def extraire_evenements(page_html: str) -> list[Any]:
    trouve = _DONNEES.search(page_html)
    if not trouve:
        raise ErreurCollecte("données MLH introuvables dans la page (structure modifiée ?)")
    try:
        donnees = json.loads(trouve.group(1))
    except json.JSONDecodeError as erreur:
        raise ErreurCollecte("données MLH illisibles") from erreur
    evenements = (donnees.get("props") or {}).get("upcomingEvents") if isinstance(donnees, dict) else None
    if not isinstance(evenements, list):
        raise ErreurCollecte("liste des événements MLH absente")
    return evenements


def convertir(e: dict[str, Any], maintenant: datetime) -> Opportunite:
    slug = str(e["slug"])
    if not _SLUG.match(slug):
        raise ValueError("identifiant MLH inattendu")
    adresse = e.get("venueAddress") if isinstance(e.get("venueAddress"), dict) else {}
    format_ = FORMATS.get(str(e.get("formatType")), Format.INCONNU)
    champs = e.get("customFields") if isinstance(e.get("customFields"), dict) else {}

    return Opportunite(
        source="mlh",
        id_source=slug,
        titre=texte_ou_none(e.get("name"), 300) or "",
        url=f"https://www.mlh.com/events/{slug}",  # construit par nous, pas copié
        url_officielle=url_ou_none(e.get("websiteUrl")),
        type=TypeOpportunite.HACKATHON,
        organisateur=texte_ou_none(e.get("organizationName"), 200),
        themes=themes_propres(champs.get("hackathon_focus")),
        format=format_,
        lieu=Lieu(
            ville=texte_ou_none(adresse.get("city"), 100),
            pays=texte_ou_none(adresse.get("country"), 100),
            texte=None if format_ is Format.EN_LIGNE else texte_ou_none(e.get("location"), 300),
        ),
        date_debut=e.get("startsAt"),
        date_fin=e.get("endsAt"),
        premiere_detection=maintenant,
        derniere_mise_a_jour=maintenant,
    )


class CollecteurMlh:
    nom = "mlh"
    domaines = ("www.mlh.com",)
    delai_min = 10.0

    def collecter(self, client: ClientWeb, maintenant: datetime) -> list[Opportunite]:
        page = client.get_texte(f"https://www.mlh.com/seasons/{saison(maintenant)}/events")
        resultats: list[Opportunite] = []
        for e in extraire_evenements(page):
            try:
                if not isinstance(e, dict):
                    raise TypeError("événement qui n'est pas un objet JSON")
                resultats.append(convertir(e, maintenant))
            except (KeyError, TypeError, ValueError) as erreur:
                ident = e.get("slug", "?") if isinstance(e, dict) else "?"
                journal.warning("événement MLH %s ignoré : %s", ident, erreur)
        return resultats
