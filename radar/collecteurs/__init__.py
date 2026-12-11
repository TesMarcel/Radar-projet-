"""Liste des collecteurs actifs. Ajouter une source = l'ajouter ici."""

from radar.collecteurs.base import Collecteur
from radar.collecteurs.ctftime import CollecteurCtftime

TOUS: list[Collecteur] = [
    CollecteurCtftime(),
]
