from datetime import UTC, datetime, timedelta

import httpx

from radar.collecte import lancer
from radar.modeles import Opportunite, Statut
from radar.reseau import ClientWeb
from radar.stockage import charger

T0 = datetime(2026, 12, 11, 8, tzinfo=UTC)
T1 = T0 + timedelta(days=1)


class FauxCollecteur:
    """Collecteur de test : renvoie une liste fixe, ou lève une erreur."""

    domaines = ("exemple.org",)
    delai_min = 0.0

    def __init__(self, nom, titres=None, erreur=None):
        self.nom = nom
        self.titres = titres or {}
        self.erreur = erreur

    def collecter(self, client: ClientWeb, maintenant: datetime) -> list[Opportunite]:
        if self.erreur:
            raise self.erreur
        return [
            Opportunite(
                source=self.nom,
                id_source=ident,
                titre=titre,
                url=f"https://exemple.org/{ident}",
                premiere_detection=maintenant,
                derniere_mise_a_jour=maintenant,
            )
            for ident, titre in self.titres.items()
        ]


def test_premiere_collecte(tmp_path):
    chemin = tmp_path / "opps.json"
    bilan = lancer([FauxCollecteur("a", {"1": "Un", "2": "Deux"})], chemin, T0)
    assert sorted(bilan.nouvelles) == ["a:1", "a:2"]
    assert bilan.modifiees == []
    assert set(charger(chemin)) == {"a:1", "a:2"}


def test_rien_ne_change_si_contenu_identique(tmp_path):
    chemin = tmp_path / "opps.json"
    lancer([FauxCollecteur("a", {"1": "Un"})], chemin, T0)
    avant = chemin.read_bytes()

    bilan = lancer([FauxCollecteur("a", {"1": "Un"})], chemin, T1)
    assert bilan.nouvelles == [] and bilan.modifiees == []
    assert chemin.read_bytes() == avant  # aucun diff git inutile


def test_modification_detectee_et_historique_conserve(tmp_path):
    chemin = tmp_path / "opps.json"
    lancer([FauxCollecteur("a", {"1": "Un"})], chemin, T0)
    donnees = charger(chemin)
    donnees["a:1"].statut = Statut.ANNULE  # statut que ni le nettoyage ni l'anti-fraude ne modifient
    from radar.stockage import sauvegarder

    sauvegarder(donnees.values(), chemin)

    bilan = lancer([FauxCollecteur("a", {"1": "Un (dates changées)"})], chemin, T1)
    opp = charger(chemin)["a:1"]
    assert bilan.modifiees == ["a:1"]
    assert opp.titre == "Un (dates changées)"
    assert opp.premiere_detection == T0
    assert opp.derniere_mise_a_jour == T1
    assert opp.statut is Statut.ANNULE


def test_source_en_panne_n_efface_rien(tmp_path):
    chemin = tmp_path / "opps.json"
    lancer([FauxCollecteur("a", {"1": "Un"}), FauxCollecteur("b", {"9": "Neuf"})], chemin, T0)

    bilan = lancer(
        [FauxCollecteur("a", erreur=RuntimeError("panne")), FauxCollecteur("b", {"8": "Huit"})],
        chemin,
        T1,
    )
    assert bilan.sources_en_erreur == ["a"]
    assert bilan.nouvelles == ["b:8"]
    assert set(charger(chemin)) == {"a:1", "b:8", "b:9"}


def test_collecteur_ctftime_de_bout_en_bout(tmp_path):
    from radar.collecteurs.ctftime import CollecteurCtftime
    from tests.test_ctftime import evenement

    transport = httpx.MockTransport(lambda r: httpx.Response(200, json=[evenement()]))
    chemin = tmp_path / "opps.json"
    bilan = lancer([CollecteurCtftime()], chemin, T0, transport=transport)
    assert bilan.nouvelles == ["ctftime:3498"]
    assert charger(chemin)["ctftime:3498"].titre == "Exemple CTF 2026"
