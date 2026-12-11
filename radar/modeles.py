"""Format commun de toutes les opportunités, quelle que soit leur source.

Chaque collecteur transforme ce qu'il récupère en objets `Opportunite`.
Pydantic vérifie le format à la création : une donnée invalide (titre vide,
lien non web, date sans fuseau horaire...) est refusée immédiatement au lieu
de se propager dans le reste du radar.
"""

from datetime import UTC, datetime
from enum import StrEnum

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    model_validator,
)


def maintenant() -> datetime:
    """Date et heure actuelles en UTC (toujours avec fuseau horaire)."""
    return datetime.now(UTC)


class TypeOpportunite(StrEnum):
    HACKATHON = "hackathon"
    CTF = "ctf"
    IA = "ia"
    DATA_SCIENCE = "data_science"
    CLOUD_DEVOPS = "cloud_devops"
    PROGRAMMATION = "programmation"
    UNIVERSITAIRE = "universitaire"
    APPEL_A_PROJETS = "appel_a_projets"
    INNOVATION = "innovation"
    AUTRE = "autre"


class Format(StrEnum):
    EN_LIGNE = "en_ligne"
    PRESENTIEL = "presentiel"
    HYBRIDE = "hybride"
    INCONNU = "inconnu"


class Statut(StrEnum):
    """Statuts définis dans le cahier des charges (section 5)."""

    VERIFIE = "verifie"
    A_VERIFIER = "a_verifier"
    INFORMATIONS_INSUFFISANTES = "informations_insuffisantes"
    SUSPECT = "suspect"
    EXPIRE = "expire"
    ANNULE = "annule"


class TypeSignal(StrEnum):
    CONFIRME = "confirme"  # fait établi par la source
    MANQUE = "manque"  # information absente (ce n'est pas un risque en soi)
    RISQUE = "risque"  # signal qui demande une vérification


class _Base(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,  # "  titre  " devient "titre"
        extra="forbid",  # un champ inconnu est une erreur, pas un oubli silencieux
        validate_assignment=True,  # les modifications sont aussi vérifiées
    )


class Lieu(_Base):
    pays: str | None = Field(default=None, max_length=100)
    ville: str | None = Field(default=None, max_length=100)
    texte: str | None = Field(default=None, max_length=300)  # lieu tel qu'annoncé


class Signal(_Base):
    code: str = Field(min_length=1, max_length=50)
    type: TypeSignal
    points: int = Field(ge=-100, le=100)
    message: str = Field(min_length=1, max_length=300)


class Verification(_Base):
    """Rapport anti-fraude d'une opportunité (cahier des charges, section 5)."""

    score: int = Field(ge=0, le=100)
    signaux: list[Signal]
    conclusion: str = Field(max_length=300)
    sources_consultees: list[str]
    date: AwareDatetime
    version_regles: int = Field(ge=1)


class Opportunite(_Base):
    # Identification : (source, id_source) est unique.
    source: str = Field(min_length=1, max_length=50, pattern=r"^[a-z0-9_-]+$")
    id_source: str = Field(min_length=1, max_length=200)

    # Informations principales
    titre: str = Field(min_length=1, max_length=300)
    url: HttpUrl  # page de l'annonce sur la source, http ou https uniquement
    url_officielle: HttpUrl | None = None  # site de l'organisateur, s'il est connu
    type: TypeOpportunite = TypeOpportunite.AUTRE
    organisateur: str | None = Field(default=None, max_length=200)
    # Thèmes annoncés par la source (« Machine Learning/AI », « Web », « Jeopardy »…).
    themes: list[str] = Field(default_factory=list, max_length=15)
    description: str | None = Field(default=None, max_length=5000)

    # Où et quand
    format: Format = Format.INCONNU
    lieu: Lieu = Field(default_factory=Lieu)
    date_debut: AwareDatetime | None = None
    date_fin: AwareDatetime | None = None
    date_limite_inscription: AwareDatetime | None = None
    # Vrai si la source ne donne que des jours, sans heure (ex. Devpost) : on
    # affiche alors la date seule, pour ne pas inventer une heure trompeuse.
    dates_approximatives: bool = False

    # Conditions
    recompenses: str | None = Field(default=None, max_length=1000)
    frais_participation: str | None = Field(default=None, max_length=500)
    eligibilite: str | None = Field(default=None, max_length=500)

    # Suivi par le radar
    statut: Statut = Statut.A_VERIFIER
    doublon_de: str | None = Field(default=None, max_length=260)  # clé de la fiche principale
    verification: Verification | None = None
    premiere_detection: AwareDatetime = Field(default_factory=maintenant)
    derniere_mise_a_jour: AwareDatetime = Field(default_factory=maintenant)

    @model_validator(mode="after")
    def _dates_coherentes(self) -> "Opportunite":
        if self.date_debut and self.date_fin and self.date_fin < self.date_debut:
            raise ValueError("date_fin est antérieure à date_debut")
        return self

    @property
    def cle(self) -> str:
        """Identifiant unique dans le radar, par exemple 'ctftime:2871'."""
        return f"{self.source}:{self.id_source}"
