"""Collecteur Devpost : hackathons ouverts ou à venir.

Source : https://devpost.com/api/hackathons (JSON utilisé par leur propre site,
public, non documenté officiellement).

Règles respectées :
- robots.txt de Devpost : aucune restriction pour les robots ordinaires ;
- conditions d'utilisation : l'automatisation est interdite pour voter,
  pas pour lire les annonces publiques ;
- au plus quelques requêtes par jour (40 résultats par page), espacées de 5 s ;
- pas de copie des descriptions, lien vers la page Devpost.

Limite : Devpost donne les dates sous forme de texte (« Dec 04 - 11, 2026 »),
sans heure ni fuseau. On les interprète en UTC, du début du premier jour à la
fin du dernier : c'est une approximation, signalée dans les données.
"""

import logging
import re
from datetime import UTC, datetime, time
from typing import Any

from radar.collecteurs.base import ErreurCollecte, sans_html, texte_ou_none, themes_propres, url_ou_none
from radar.modeles import Format, Lieu, Opportunite, TypeOpportunite
from radar.reseau import ClientWeb

journal = logging.getLogger(__name__)

URL_API = "https://devpost.com/api/hackathons"
PAR_PAGE = 40  # maximum accepté par Devpost
PAGES_MAX = 10  # garde-fou : jamais plus de 400 annonces / 10 requêtes

MOIS = {m: i for i, m in enumerate(
    ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], start=1
)}

# « Dec 04 - 11, 2026 » | « Nov 20 - Dec 15, 2026 » | « Nov 20, 2026 - Jan 10, 2027 » | « Dec 04, 2026 »
_PERIODE = re.compile(
    r"^(?P<m1>[A-Z][a-z]{2}) (?P<j1>\d{1,2})(?:, (?P<a1>\d{4}))?"
    r"(?: - (?:(?P<m2>[A-Z][a-z]{2}) )?(?P<j2>\d{1,2}), (?P<a2>\d{4}))?$"
)


def lire_periode(texte: str) -> tuple[datetime, datetime]:
    """Transforme la période texte de Devpost en (début, fin) UTC."""
    m = _PERIODE.match(texte.strip())
    if not m:
        raise ValueError(f"période Devpost non reconnue : {texte!r}")
    if m["j2"] is None:  # une seule date : « Dec 04, 2026 »
        if m["a1"] is None:
            raise ValueError(f"année absente : {texte!r}")
        jour = datetime(int(m["a1"]), MOIS[m["m1"]], int(m["j1"])).date()
        return (datetime.combine(jour, time.min, UTC), datetime.combine(jour, time(23, 59), UTC))

    mois1 = MOIS[m["m1"]]
    mois2 = MOIS[m["m2"]] if m["m2"] else mois1
    annee2 = int(m["a2"])
    # Sans année de début : même année, sauf si on passe d'une année à l'autre (Dec -> Jan).
    annee1 = int(m["a1"]) if m["a1"] else (annee2 - 1 if mois1 > mois2 else annee2)
    debut = datetime(annee1, mois1, int(m["j1"]), tzinfo=UTC)
    fin = datetime.combine(datetime(annee2, mois2, int(m["j2"])).date(), time(23, 59), UTC)
    return debut, fin


def _recompenses(h: dict[str, Any]) -> str | None:
    montant = texte_ou_none(sans_html(h.get("prize_amount")), 100)
    comptes = h.get("prizes_counts") or {}
    autres = comptes.get("other") if isinstance(comptes, dict) else None
    morceaux = []
    if montant and re.search(r"[1-9]", montant):  # « $0 » n'apporte rien
        morceaux.append(f"{montant} en espèces")
    if isinstance(autres, int) and autres > 0:
        morceaux.append(f"{autres} prix non monétaire{'s' if autres > 1 else ''}")
    return ", ".join(morceaux) or None


def convertir(h: dict[str, Any], maintenant: datetime) -> Opportunite:
    identifiant = int(h["id"])
    url = url_ou_none(h.get("url"))
    if url is None or not (url.host or "").endswith("devpost.com"):
        raise ValueError("lien Devpost absent ou inattendu")
    debut, fin = lire_periode(str(h.get("submission_period_dates", "")))

    lieu = h.get("displayed_location") or {}
    lieu_texte = texte_ou_none(lieu.get("location") if isinstance(lieu, dict) else None, 300)
    en_ligne = isinstance(lieu, dict) and (lieu.get("icon") == "globe" or lieu_texte == "Online")

    eligibilite = None
    if h.get("invite_only"):
        precision = texte_ou_none(h.get("eligibility_requirement_invite_only_description"), 400)
        eligibilite = f"Sur invitation : {precision}" if precision else "Sur invitation"

    return Opportunite(
        source="devpost",
        id_source=str(identifiant),
        titre=texte_ou_none(h.get("title"), 300) or "",
        url=url,
        type=TypeOpportunite.HACKATHON,
        organisateur=texte_ou_none(h.get("organization_name"), 200),
        themes=themes_propres([t.get("name") for t in h.get("themes") or [] if isinstance(t, dict)]),
        format=Format.EN_LIGNE if en_ligne else Format.PRESENTIEL,
        lieu=Lieu(texte=None if en_ligne else lieu_texte),
        date_debut=debut,
        date_fin=fin,
        dates_approximatives=True,
        recompenses=_recompenses(h),
        eligibilite=eligibilite,
        premiere_detection=maintenant,
        derniere_mise_a_jour=maintenant,
    )


class CollecteurDevpost:
    nom = "devpost"
    domaines = ("devpost.com",)
    delai_min = 5.0

    def collecter(self, client: ClientWeb, maintenant: datetime) -> list[Opportunite]:
        resultats: list[Opportunite] = []
        for page in range(1, PAGES_MAX + 1):
            brut = client.get_json(
                URL_API,
                params={"status[]": ["upcoming", "open"], "per_page": PAR_PAGE, "page": page},
            )
            if not isinstance(brut, dict) or not isinstance(brut.get("hackathons"), list):
                raise ErreurCollecte("réponse Devpost inattendue")
            annonces = brut["hackathons"]
            for h in annonces:
                try:
                    if not isinstance(h, dict):
                        raise TypeError("annonce qui n'est pas un objet JSON")
                    resultats.append(convertir(h, maintenant))
                except (KeyError, TypeError, ValueError) as erreur:
                    ident = h.get("id", "?") if isinstance(h, dict) else "?"
                    journal.warning("annonce Devpost %s ignorée : %s", ident, erreur)

            total = (brut.get("meta") or {}).get("total_count")
            if not annonces or (isinstance(total, int) and page * PAR_PAGE >= total):
                break
        else:
            journal.warning("Devpost : limite de %d pages atteinte, la suite est ignorée", PAGES_MAX)
        return resultats
