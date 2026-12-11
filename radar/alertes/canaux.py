"""Canaux d'alerte : email, Telegram, ntfy (push), WhatsApp (CallMeBot).

Chaque canal se configure par des variables d'environnement (des « secrets »
GitHub en production) et n'est actif que si elles sont toutes présentes.
Aucun identifiant n'est jamais écrit dans le code ni dans les journaux.

| Canal    | Variables                                                    |
|----------|--------------------------------------------------------------|
| Email    | RADAR_EMAIL_ADRESSE, RADAR_EMAIL_MOT_DE_PASSE                |
|          | (optionnel : RADAR_EMAIL_DESTINATAIRE, RADAR_SMTP_HOTE)      |
| Telegram | RADAR_TELEGRAM_JETON, RADAR_TELEGRAM_CHAT_ID                 |
| ntfy     | RADAR_NTFY_SUJET (optionnel : RADAR_NTFY_SERVEUR)            |
| WhatsApp | RADAR_WHATSAPP_ACTIF=1, RADAR_WHATSAPP_TELEPHONE,            |
|          | RADAR_WHATSAPP_CLE                                           |
| Tous     | optionnel : RADAR_URL_TABLEAU (lien vers le tableau de bord) |
"""

import json
import logging
import re
import smtplib
import ssl
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from email.message import EmailMessage
from typing import Protocol

import httpx

from radar.alertes.resume import Resume, texte_court, texte_long, titre
from radar.reseau import ClientWeb, ErreurReseau

journal = logging.getLogger(__name__)


class ErreurConfiguration(Exception):
    """Variable présente mais invalide."""


class Canal(Protocol):
    nom: str

    def envoyer(self, resume: Resume) -> None: ...


def _client(domaine: str, transport: httpx.BaseTransport | None) -> ClientWeb:
    return ClientWeb([domaine], delai_min=1.0, timeout=30.0, taille_max=100_000, transport=transport)


# --- Email ------------------------------------------------------------------


@dataclass
class CanalEmail:
    adresse: str
    mot_de_passe: str
    destinataire: str
    hote: str = "smtp.gmail.com"
    port: int = 465
    url_tableau: str | None = None
    fabrique_smtp: Callable[..., smtplib.SMTP] = smtplib.SMTP_SSL
    nom: str = "email"

    def envoyer(self, resume: Resume) -> None:
        message = EmailMessage()
        message["Subject"] = titre(resume)
        message["From"] = self.adresse
        message["To"] = self.destinataire
        message.set_content(texte_long(resume, self.url_tableau))
        with self.fabrique_smtp(
            self.hote, self.port, timeout=30, context=ssl.create_default_context()
        ) as smtp:
            smtp.login(self.adresse, self.mot_de_passe)
            smtp.send_message(message)


# --- Telegram ---------------------------------------------------------------


@dataclass
class CanalTelegram:
    jeton: str
    chat_id: str
    url_tableau: str | None = None
    transport: httpx.BaseTransport | None = None
    nom: str = "telegram"

    LIMITE = 4096  # taille maximale d'un message Telegram

    def __post_init__(self) -> None:
        if not re.fullmatch(r"\d+:[A-Za-z0-9_-]+", self.jeton):
            raise ErreurConfiguration("RADAR_TELEGRAM_JETON a un format invalide")
        if not re.fullmatch(r"-?\d+", self.chat_id):
            raise ErreurConfiguration("RADAR_TELEGRAM_CHAT_ID doit être un nombre")

    def envoyer(self, resume: Resume) -> None:
        texte = texte_long(resume, self.url_tableau)
        if len(texte) > self.LIMITE:
            texte = texte[: self.LIMITE - 2] + "…"
        with _client("api.telegram.org", self.transport) as client:
            reponse = json.loads(
                client.requete(
                    "POST",
                    f"https://api.telegram.org/bot{self.jeton}/sendMessage",
                    # Pas de parse_mode : texte brut, rien n'est interprété.
                    json_corps={
                        "chat_id": self.chat_id,
                        "text": texte,
                        "disable_web_page_preview": True,
                    },
                )
            )
        if not reponse.get("ok"):
            raise RuntimeError("Telegram a refusé le message")


# --- ntfy (notifications push sur téléphone et PC) ---------------------------


@dataclass
class CanalNtfy:
    sujet: str
    serveur: str = "https://ntfy.sh"
    url_tableau: str | None = None
    transport: httpx.BaseTransport | None = None
    nom: str = "ntfy"

    def __post_init__(self) -> None:
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", self.sujet):
            raise ErreurConfiguration("RADAR_NTFY_SUJET : lettres, chiffres, - et _ uniquement")
        if len(self.sujet) < 20:
            journal.warning("sujet ntfy court : n'importe qui pourrait le deviner (20 caractères ou plus conseillés)")
        self.serveur = self.serveur.rstrip("/")
        self._domaine = httpx.URL(self.serveur).host

    def envoyer(self, resume: Resume) -> None:
        corps = {
            "topic": self.sujet,
            "title": titre(resume),
            "message": texte_court(resume),
            "tags": ["dart"],
        }
        lien = self.url_tableau or (str(resume.nouvelles[0].url) if resume.nouvelles else None)
        if lien:
            corps["click"] = lien
        with _client(self._domaine, self.transport) as client:
            client.requete("POST", self.serveur, json_corps=corps)


# --- WhatsApp via CallMeBot (optionnel, désactivé par défaut) -----------------


@dataclass
class CanalWhatsApp:
    """CallMeBot est un service tiers gratuit, non open source : il voit les messages."""

    telephone: str
    cle: str
    transport: httpx.BaseTransport | None = None
    nom: str = "whatsapp"

    def __post_init__(self) -> None:
        if not re.fullmatch(r"\+?\d{6,15}", self.telephone):
            raise ErreurConfiguration("RADAR_WHATSAPP_TELEPHONE : format international, ex. +237…")
        if not re.fullmatch(r"[A-Za-z0-9]{1,64}", self.cle):
            raise ErreurConfiguration("RADAR_WHATSAPP_CLE a un format invalide")

    def envoyer(self, resume: Resume) -> None:
        with _client("api.callmebot.com", self.transport) as client:
            client.requete(
                "GET",
                "https://api.callmebot.com/whatsapp.php",
                params={
                    "phone": self.telephone,
                    "text": f"{titre(resume)}\n{texte_court(resume)}",
                    "apikey": self.cle,
                },
            )


# --- Configuration ----------------------------------------------------------


def charger_canaux(
    env: Mapping[str, str], transport: httpx.BaseTransport | None = None
) -> list[Canal]:
    """Construit les canaux configurés. Un canal mal configuré est ignoré (avec un avertissement)."""

    def lire(nom: str) -> str | None:
        valeur = (env.get(nom) or "").strip()
        return valeur or None

    url_tableau = lire("RADAR_URL_TABLEAU")
    canaux: list[Canal] = []

    def ajouter(nom: str, variables: list[str], fabrique: Callable[[], Canal]) -> None:
        presentes = [v for v in variables if lire(v)]
        if not presentes:
            return
        if len(presentes) != len(variables):
            manquantes = sorted(set(variables) - set(presentes))
            journal.warning("canal %s ignoré : il manque %s", nom, ", ".join(manquantes))
            return
        try:
            canaux.append(fabrique())
        except ErreurConfiguration as erreur:
            journal.warning("canal %s ignoré : %s", nom, erreur)

    ajouter(
        "email",
        ["RADAR_EMAIL_ADRESSE", "RADAR_EMAIL_MOT_DE_PASSE"],
        lambda: CanalEmail(
            adresse=lire("RADAR_EMAIL_ADRESSE"),
            # Les mots de passe d'application Google s'affichent avec des espaces.
            mot_de_passe=lire("RADAR_EMAIL_MOT_DE_PASSE").replace(" ", ""),
            destinataire=lire("RADAR_EMAIL_DESTINATAIRE") or lire("RADAR_EMAIL_ADRESSE"),
            hote=lire("RADAR_SMTP_HOTE") or "smtp.gmail.com",
            url_tableau=url_tableau,
        ),
    )
    ajouter(
        "telegram",
        ["RADAR_TELEGRAM_JETON", "RADAR_TELEGRAM_CHAT_ID"],
        lambda: CanalTelegram(
            lire("RADAR_TELEGRAM_JETON"), lire("RADAR_TELEGRAM_CHAT_ID"), url_tableau, transport
        ),
    )
    ajouter(
        "ntfy",
        ["RADAR_NTFY_SUJET"],
        lambda: CanalNtfy(
            lire("RADAR_NTFY_SUJET"), lire("RADAR_NTFY_SERVEUR") or "https://ntfy.sh", url_tableau, transport
        ),
    )
    if lire("RADAR_WHATSAPP_ACTIF") == "1":
        ajouter(
            "whatsapp",
            ["RADAR_WHATSAPP_TELEPHONE", "RADAR_WHATSAPP_CLE"],
            lambda: CanalWhatsApp(lire("RADAR_WHATSAPP_TELEPHONE"), lire("RADAR_WHATSAPP_CLE"), transport),
        )
    return canaux


def envoyer_partout(resume: Resume, canaux: list[Canal]) -> list[str]:
    """Envoie sur chaque canal ; un canal en panne n'empêche pas les autres. Renvoie les échecs."""
    if resume.vide:
        journal.info("rien de nouveau : aucune alerte envoyée")
        return []
    echecs = []
    for canal in canaux:
        try:
            canal.envoyer(resume)
            journal.info("alerte envoyée via %s", canal.nom)
        except Exception as erreur:
            # Pas de trace complète, qui pourrait contenir un secret. Seuls les messages
            # dont on maîtrise le contenu (déjà nettoyés) sont affichés en entier.
            detail = str(erreur) if isinstance(erreur, (ErreurReseau, smtplib.SMTPException)) else ""
            journal.error("échec de l'alerte via %s : %s %s", canal.nom, type(erreur).__name__, detail)
            echecs.append(canal.nom)
    return echecs
