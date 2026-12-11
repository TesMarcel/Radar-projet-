from datetime import UTC, datetime

import httpx
import pytest

from radar.collecteurs.base import ErreurCollecte
from radar.collecteurs.ctftime import CollecteurCtftime, convertir
from radar.modeles import Format, TypeOpportunite
from radar.reseau import ClientWeb

MAINTENANT = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)


def evenement(**changements) -> dict:
    """Événement au format de l'API CTFtime (données fictives)."""
    ev = {
        "id": 3498,
        "title": "Exemple CTF 2026",
        "ctftime_url": "https://ctftime.org/event/3498/",
        "url": "https://exemple-ctf.org",
        "organizers": [{"id": 1, "name": "Équipe Exemple"}, {"id": 2, "name": "Autre"}],
        "onsite": False,
        "location": "",
        "start": "2026-12-12T01:00:00+00:00",
        "finish": "2026-12-13T01:00:00+00:00",
        "prizes": "1er : 500 USD",
        "restrictions": "Open",
        "description": "Longue description qu'on ne doit PAS recopier.",
        "format": "Jeopardy",
        "weight": 0,
    }
    ev.update(changements)
    return ev


def test_conversion_complete():
    opp = convertir(evenement(), MAINTENANT)
    assert opp.cle == "ctftime:3498"
    assert opp.type is TypeOpportunite.CTF
    assert str(opp.url) == "https://ctftime.org/event/3498/"
    assert str(opp.url_officielle) == "https://exemple-ctf.org/"
    assert opp.organisateur == "Équipe Exemple, Autre"
    assert opp.format is Format.EN_LIGNE
    assert opp.date_debut == datetime(2026, 12, 12, 1, tzinfo=UTC)
    assert opp.recompenses == "1er : 500 USD"
    assert opp.eligibilite == "Ouvert à tous"
    assert opp.lieu.texte is None
    assert opp.description is None  # conditions de CTFtime : pas de copie
    assert opp.themes == ["Jeopardy"]


def test_presentiel_avec_lieu():
    opp = convertir(evenement(onsite=True, location="Paris, France"), MAINTENANT)
    assert opp.format is Format.PRESENTIEL
    assert opp.lieu.texte == "Paris, France"


def test_lien_ctftime_reconstruit_et_non_copie():
    opp = convertir(evenement(ctftime_url="https://pirate.example/"), MAINTENANT)
    assert str(opp.url) == "https://ctftime.org/event/3498/"


@pytest.mark.parametrize("url", ["", "javascript:alert(1)", "pas une url", None])
def test_url_officielle_invalide_ignoree(url):
    assert convertir(evenement(url=url), MAINTENANT).url_officielle is None


def test_restriction_inconnue_gardee():
    assert convertir(evenement(restrictions="Casual"), MAINTENANT).eligibilite == "Casual"


def test_titre_trop_long_tronque():
    assert len(convertir(evenement(title="A" * 500), MAINTENANT).titre) == 300


def collecteur_avec(reponse_json):
    recues = []

    def gestionnaire(requete):
        recues.append(requete)
        return httpx.Response(200, json=reponse_json)

    client = ClientWeb(["ctftime.org"], transport=httpx.MockTransport(gestionnaire))
    return client, recues


def test_collecte_requete_correcte():
    client, recues = collecteur_avec([evenement()])
    resultats = CollecteurCtftime().collecter(client, MAINTENANT)
    assert [o.cle for o in resultats] == ["ctftime:3498"]
    assert len(recues) == 1
    params = recues[0].url.params
    assert params["limit"] == "100"
    assert int(params["start"]) == int(MAINTENANT.timestamp())


def test_evenements_invalides_ignores_sans_tout_casser():
    client, _ = collecteur_avec(
        [
            evenement(id=1),
            evenement(id="pas-un-nombre"),
            evenement(id=2, title=""),
            evenement(id=3, start="2026-12-12T01:00:00"),  # sans fuseau
            evenement(id=4, start="2026-12-14T00:00:00+00:00"),  # fin avant début
            "pas un objet",
            {"title": "sans id"},
            evenement(id=5),
        ]
    )
    resultats = CollecteurCtftime().collecter(client, MAINTENANT)
    assert [o.id_source for o in resultats] == ["1", "5"]


def test_format_inattendu():
    client, _ = collecteur_avec({"erreur": "maintenance"})
    with pytest.raises(ErreurCollecte):
        CollecteurCtftime().collecter(client, MAINTENANT)
