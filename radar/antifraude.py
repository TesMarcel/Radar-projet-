"""Anti-fraude : score de confiance explicable, par règles déterministes (sans IA).

Principes (cahier des charges, section 5) :
- chaque point du score est justifié par un signal lisible ;
- les faits (✅ confirmé), les manques (❔) et les risques (⚠️) sont séparés ;
- une annonce inconnue ou mal documentée n'est JAMAIS déclarée suspecte pour
  cette seule raison : elle reçoit « informations insuffisantes » ;
- un score élevé n'est pas une garantie : c'est une aide à la décision.

Limite assumée : aucune visite des sites des organisateurs pour l'instant.
L'analyse porte sur les données des sources, et le rapport le dit.
"""

import ipaddress
import re
from datetime import datetime, timedelta
from typing import TYPE_CHECKING

from radar.modeles import Opportunite, Signal, Statut, TypeSignal, Verification

if TYPE_CHECKING:
    from radar.collecte import Bilan

VERSION_REGLES = 1
SCORE_DE_DEPART = 50

# Ce que garantit (ou non) chaque source.
REPUTATION_SOURCES = {
    "ctftime": (15, "Annonce publiée sur CTFtime, où les événements sont modérés par une équipe humaine"),
    "mlh": (20, "Événement membre officiel de la ligue MLH (Major League Hacking)"),
    "zindi": (15, "Compétition publiée par la plateforme Zindi"),
    "devpost": (5, "Hébergé sur Devpost (plateforme connue, mais où chacun peut créer un hackathon)"),
}
SOURCES_MODEREES = {"ctftime", "mlh", "zindi"}
# Plateformes qui hébergent elles-mêmes la compétition : leur page EST la page officielle.
SOURCES_HEBERGEANTES = {"devpost", "zindi"}

RACCOURCISSEURS = {"bit.ly", "tinyurl.com", "t.co", "goo.gl", "ow.ly", "is.gd", "cutt.ly", "rebrand.ly", "shorturl.at"}
# Extensions souvent utilisées par des sites jetables : indice faible, jamais une preuve.
EXTENSIONS_FAIBLES = {"xyz", "top", "click", "zip", "mov", "loan", "work", "gq", "tk", "ml", "cf", "ga"}

DUREE_INHABITUELLE = timedelta(days=365)
TRES_LOIN = timedelta(days=730)


def _hote(opp: Opportunite) -> str | None:
    return opp.url_officielle.host.lower() if opp.url_officielle and opp.url_officielle.host else None


def _est_adresse_ip(hote: str) -> bool:
    try:
        ipaddress.ip_address(hote.strip("[]"))
        return True
    except ValueError:
        return False


def _titre_peu_informatif(titre: str) -> bool:
    """Un seul « mot » en minuscules, sans espace ni chiffre : ex. « evensonarisnord »."""
    return " " not in titre and titre.islower() and len(titre) >= 8 and not re.search(r"\d", titre)


def evaluer(
    opp: Opportunite, toutes: dict[str, Opportunite], maintenant: datetime
) -> tuple[Verification, Statut]:
    signaux: list[Signal] = []

    def signal(code: str, type_: TypeSignal, points: int, message: str) -> None:
        signaux.append(Signal(code=code, type=type_, points=points, message=message))

    # --- Étapes 1 et 2 : organisateur et source --------------------------------
    points, message = REPUTATION_SOURCES.get(opp.source, (0, f"Source : {opp.source}"))
    signal("source", TypeSignal.CONFIRME, points, message)

    if opp.organisateur:
        signal("organisateur", TypeSignal.CONFIRME, 5, f"Organisateur indiqué : {opp.organisateur}")
    else:
        signal("organisateur_absent", TypeSignal.MANQUE, -5, "Organisateur non indiqué par la source")

    # --- Étape 3 : vérification croisée -----------------------------------------
    autres_sources = sorted(
        {o.source for o in toutes.values() if o.doublon_de == opp.cle or opp.doublon_de == o.cle}
        - {opp.source}
    )
    if autres_sources:
        signal("multi_sources", TypeSignal.CONFIRME, 10,
               f"Également annoncée sur : {', '.join(autres_sources)}")

    # --- Étape 4 : domaines et liens ---------------------------------------------
    hote = _hote(opp)
    if hote is None and opp.source in SOURCES_HEBERGEANTES:
        signal("page_hebergee", TypeSignal.CONFIRME, 0,
               f"Compétition hébergée directement sur {opp.source} : sa page fait office de site officiel")
    elif hote is None:
        signal("site_absent", TypeSignal.MANQUE, -5, "Pas de site officiel fourni par la source")
    else:
        signal("site", TypeSignal.CONFIRME, 5, f"Site officiel indiqué : {hote}")
        if opp.url_officielle.scheme != "https":
            signal("site_http", TypeSignal.RISQUE, -5, "Le site officiel n'est pas sécurisé (http, sans « s »)")
        if _est_adresse_ip(hote):
            signal("site_ip", TypeSignal.RISQUE, -20,
                   "Le site officiel est une adresse IP brute, pas un nom de domaine")
        if hote.removeprefix("www.") in RACCOURCISSEURS:
            signal("raccourcisseur", TypeSignal.RISQUE, -10,
                   "Lien raccourci : la destination réelle est masquée")
        if hote.rsplit(".", 1)[-1] in EXTENSIONS_FAIBLES:
            signal("extension", TypeSignal.RISQUE, -5,
                   f"Extension « .{hote.rsplit('.', 1)[-1]} » souvent utilisée par des sites jetables (indice faible)")

    # --- Étape 5 : frais et paiements --------------------------------------------
    if opp.frais_participation:
        signal("frais", TypeSignal.RISQUE, -15,
               "Des frais de participation sont mentionnés : vérifier l'organisateur avant de payer")

    # --- Étape 6 : cohérence des dates et du contenu ------------------------------
    if opp.date_debut and opp.date_fin:
        signal("dates", TypeSignal.CONFIRME, 5, "Dates de début et de fin indiquées")
        if opp.date_fin - opp.date_debut > DUREE_INHABITUELLE:
            signal("duree", TypeSignal.RISQUE, -10, "Durée inhabituelle (plus d'un an)")
    else:
        signal("dates_absentes", TypeSignal.MANQUE, -10, "Dates incomplètes")
    if opp.date_limite_inscription and opp.date_fin and opp.date_limite_inscription > opp.date_fin:
        signal("inscription_apres_fin", TypeSignal.RISQUE, -15,
               "Incohérence : la fin des inscriptions est après la fin de l'événement")
    if opp.date_debut and opp.date_debut - maintenant > TRES_LOIN:
        signal("tres_loin", TypeSignal.RISQUE, -5, "Commence dans plus de deux ans")
    if _titre_peu_informatif(opp.titre):
        signal("titre", TypeSignal.RISQUE, -10, "Titre peu informatif (un seul mot sans majuscule)")

    # --- Étape 7 : conclusion ------------------------------------------------------
    score = max(0, min(100, SCORE_DE_DEPART + sum(s.points for s in signaux)))
    risques = [s for s in signaux if s.type is TypeSignal.RISQUE]
    risque_fort = any(s.points <= -15 for s in risques)
    manques = [s for s in signaux if s.type is TypeSignal.MANQUE]

    if risque_fort and score < 50:
        statut = Statut.SUSPECT
        conclusion = "Plusieurs signaux de risque : à éviter sans vérification approfondie."
    elif not risques and score >= 75 and (opp.source in SOURCES_MODEREES or autres_sources):
        statut = Statut.VERIFIE
        conclusion = "Source modérée ou recoupée, aucun signal de risque détecté."
    elif len(manques) >= 2 and not risques:
        statut = Statut.INFORMATIONS_INSUFFISANTES
        conclusion = "Pas de signal de risque, mais trop peu d'informations pour conclure."
    else:
        statut = Statut.A_VERIFIER
        conclusion = (
            "Des points demandent une vérification manuelle."
            if risques
            else "Aucun signal de risque, mais la source ne garantit pas l'organisateur."
        )

    sources_consultees = [str(opp.url)] + sorted(
        str(o.url) for o in toutes.values() if o.doublon_de == opp.cle
    )
    verification = Verification(
        score=score,
        signaux=signaux,
        conclusion=conclusion,
        sources_consultees=sources_consultees,
        date=maintenant,
        version_regles=VERSION_REGLES,
    )
    return verification, statut


def verifier_tout(
    donnees: dict[str, Opportunite], maintenant: datetime, bilan: "Bilan"
) -> dict[str, Opportunite]:
    """Évalue chaque opportunité active. Expirées et annulées ne sont pas touchées.

    La date de vérification n'est changée que si le résultat change : sinon le
    fichier serait réécrit chaque jour pour rien (historique git illisible).
    """
    resultat = {}
    for cle, opp in donnees.items():
        if opp.statut in (Statut.EXPIRE, Statut.ANNULE):
            resultat[cle] = opp
            continue
        verification, statut = evaluer(opp, donnees, maintenant)
        ancienne = opp.verification
        if ancienne and _meme_resultat(ancienne, verification):
            verification = ancienne
        if statut is Statut.SUSPECT and opp.statut is not Statut.SUSPECT:
            bilan.suspectes.append(cle)
        if verification != ancienne or statut is not opp.statut:
            opp = opp.model_copy(update={"verification": verification, "statut": statut})
        resultat[cle] = opp
    return resultat


def _meme_resultat(a: Verification, b: Verification) -> bool:
    champs = {"date"}
    return a.model_dump(exclude=champs) == b.model_dump(exclude=champs)
