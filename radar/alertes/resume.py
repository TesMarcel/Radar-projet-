"""Ce qui mérite une alerte, et comment l'écrire.

Le même résumé sert à tous les canaux : version longue (email, Telegram)
ou courte (notification push, WhatsApp).

Les textes viennent de sites web, donc ne sont pas fiables : ils sont envoyés
en texte brut (jamais interprétés comme du HTML ou du Markdown).
"""

import os
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from radar.collecte import Bilan
from radar.modeles import Format, Opportunite, Statut

# Rappel envoyé quand une échéance tombe entre J+2 et J+3. Le radar tournant
# une fois par jour, chaque échéance déclenche exactement un rappel.
RAPPEL_MIN = timedelta(days=2)
RAPPEL_MAX = timedelta(days=3)

# Seules ces modifications valent une alerte (un titre corrigé, non).
CHAMPS_IMPORTANTS = {
    "date_debut": "dates",
    "date_fin": "dates",
    "date_limite_inscription": "date limite d'inscription",
    "format": "format",
    "lieu": "lieu",
    "frais_participation": "frais",
    "eligibilite": "conditions",
}

ECHEANCES = (
    ("date_limite_inscription", "Fin des inscriptions"),
    ("date_debut", "Début"),
)

MAX_PAR_SECTION = 15  # au-delà : « … et N autres »


@dataclass
class Resume:
    nouvelles: list[Opportunite] = field(default_factory=list)
    modifiees: list[tuple[Opportunite, list[str]]] = field(default_factory=list)
    echeances: list[tuple[Opportunite, str, datetime]] = field(default_factory=list)

    @property
    def vide(self) -> bool:
        return not (self.nouvelles or self.modifiees or self.echeances)


def _active(opp: Opportunite) -> bool:
    return opp.doublon_de is None and opp.statut not in (Statut.EXPIRE, Statut.ANNULE)


def _ordre(opp: Opportunite) -> tuple:
    return (opp.date_debut is None, opp.date_debut or datetime.max, opp.cle)


def construire(bilan: Bilan, donnees: dict[str, Opportunite], maintenant: datetime) -> Resume:
    resume = Resume()

    resume.nouvelles = sorted(
        (donnees[c] for c in bilan.nouvelles if c in donnees and _active(donnees[c])),
        key=_ordre,
    )

    for cle, champs in sorted(bilan.champs_modifies.items()):
        opp = donnees.get(cle)
        libelles = sorted({CHAMPS_IMPORTANTS[c] for c in champs if c in CHAMPS_IMPORTANTS})
        if opp and libelles and _active(opp) and cle not in bilan.nouvelles:
            resume.modifiees.append((opp, libelles))

    deja = {o.cle for o in resume.nouvelles}
    for opp in sorted(donnees.values(), key=_ordre):
        if not _active(opp) or opp.cle in deja:
            continue
        for champ, libelle in ECHEANCES:
            quand = getattr(opp, champ)
            if quand and maintenant + RAPPEL_MIN <= quand < maintenant + RAPPEL_MAX:
                resume.echeances.append((opp, libelle, quand))
    return resume


# --- Mise en forme ----------------------------------------------------------


def fuseau() -> ZoneInfo:
    try:
        return ZoneInfo(os.environ.get("RADAR_FUSEAU") or "Africa/Douala")
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("UTC")


def _date(d: datetime | None, approximative: bool = False) -> str:
    if d is None:
        return "?"
    # Date sans heure : le jour est celui de la source (UTC), sans conversion.
    return d.strftime("%d/%m") if approximative else d.astimezone(fuseau()).strftime("%d/%m %H:%M")


def _format(opp: Opportunite) -> str:
    match opp.format:
        case Format.EN_LIGNE:
            return "En ligne"
        case Format.PRESENTIEL:
            return f"Présentiel ({opp.lieu.texte})" if opp.lieu.texte else "Présentiel"
        case Format.HYBRIDE:
            return "Hybride"
        case _:
            return "Format inconnu"


def _ligne(opp: Opportunite) -> str:
    approx = opp.dates_approximatives
    morceaux = [opp.titre, _format(opp), f"{_date(opp.date_debut, approx)} → {_date(opp.date_fin, approx)}"]
    if opp.eligibilite:
        morceaux.append(opp.eligibilite)
    alerte = "⚠️ [Suspect] " if opp.statut is Statut.SUSPECT else ""
    return f"• {alerte}" + " | ".join(morceaux) + f"\n  {opp.url}"


def _section(titre: str, lignes: list[str]) -> list[str]:
    if not lignes:
        return []
    affichees = lignes[:MAX_PAR_SECTION]
    if reste := len(lignes) - len(affichees):
        affichees.append(f"… et {reste} autre(s)")
    return [titre, *affichees, ""]


def titre(resume: Resume) -> str:
    parties = []
    if n := len(resume.nouvelles):
        parties.append(f"{n} nouvelle{'s' if n > 1 else ''} opportunité{'s' if n > 1 else ''}")
    if n := len(resume.echeances):
        parties.append(f"{n} échéance{'s' if n > 1 else ''} proche{'s' if n > 1 else ''}")
    if n := len(resume.modifiees):
        parties.append(f"{n} modification{'s' if n > 1 else ''}")
    return "Hackathon Radar : " + ", ".join(parties)


def texte_long(resume: Resume, url_tableau: str | None = None) -> str:
    lignes = [titre(resume), ""]
    lignes += _section("🆕 NOUVELLES", [_ligne(o) for o in resume.nouvelles])
    lignes += _section(
        "⏰ ÉCHÉANCES DANS 3 JOURS",
        [f"• {lib} le {_date(q, o.dates_approximatives)} : {o.titre}\n  {o.url}" for o, lib, q in resume.echeances],
    )
    lignes += _section(
        "✏️ MODIFIÉES",
        [f"• {o.titre} ({', '.join(ch)} changé)\n  {o.url}" for o, ch in resume.modifiees],
    )
    if url_tableau:
        lignes.append(f"Tableau de bord : {url_tableau}")
    lignes.append("Vérifie toujours les informations sur le site officiel avant de t'inscrire.")
    return "\n".join(lignes).strip() + "\n"


def texte_court(resume: Resume) -> str:
    noms = [o.titre for o in resume.nouvelles[:3]] + [o.titre for o, _, _ in resume.echeances[:2]]
    return "\n".join(f"• {n}" for n in noms) or titre(resume)
