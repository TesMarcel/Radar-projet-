"""Liste des collecteurs actifs. Ajouter une source = l'ajouter ici."""

from radar.collecteurs.base import Collecteur
from radar.collecteurs.ctftime import CollecteurCtftime
from radar.collecteurs.devpost import CollecteurDevpost
from radar.collecteurs.mlh import CollecteurMlh
from radar.collecteurs.zindi import CollecteurZindi

TOUS: list[Collecteur] = [
    CollecteurCtftime(),
    CollecteurDevpost(),
    CollecteurMlh(),
    CollecteurZindi(),
]
