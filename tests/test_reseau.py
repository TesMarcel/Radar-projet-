import httpx
import pytest

from radar.reseau import ClientWeb, ErreurReseau


def client(gestionnaire, **options) -> ClientWeb:
    options.setdefault("dormir", lambda s: None)
    return ClientWeb(["exemple.org"], transport=httpx.MockTransport(gestionnaire), **options)


def ok(requete: httpx.Request) -> httpx.Response:
    return httpx.Response(200, json={"ok": True})


def test_requete_json_autorisee():
    assert client(ok).get_json("https://exemple.org/api") == {"ok": True}
    assert client(ok).get_json("https://api.exemple.org/x") == {"ok": True}  # sous-domaine


@pytest.mark.parametrize(
    "url",
    [
        "http://exemple.org/api",  # pas HTTPS
        "https://autre.org/api",  # domaine non autorisé
        "https://exemple.org.pirate.com/",  # faux sous-domaine
        "https://pirateexemple.org/",  # suffixe trompeur
        "https://127.0.0.1/",  # adresse interne (SSRF)
        "https://localhost/",
        "file:///etc/passwd",
    ],
)
def test_url_refusee_sans_requete(url):
    appels = []

    def espion(requete):
        appels.append(requete)
        return ok(requete)

    with pytest.raises(ErreurReseau):
        client(espion).get_json(url)
    assert appels == []  # la requête n'est jamais partie


def test_redirection_non_suivie():
    def redirige(requete):
        return httpx.Response(302, headers={"Location": "https://169.254.169.254/"})

    with pytest.raises(ErreurReseau, match="redirection"):
        client(redirige).get_json("https://exemple.org/api")


def test_erreur_http():
    with pytest.raises(ErreurReseau, match="503"):
        client(lambda r: httpx.Response(503)).get_json("https://exemple.org/api")


def test_reponse_trop_grosse():
    with pytest.raises(ErreurReseau, match="volumineuse"):
        client(lambda r: httpx.Response(200, content=b"x" * 100), taille_max=50).get_json(
            "https://exemple.org/api"
        )


def test_reponse_non_json():
    with pytest.raises(ErreurReseau, match="non JSON"):
        client(lambda r: httpx.Response(200, content=b"<html>")).get_json("https://exemple.org/")


def test_panne_reseau():
    def panne(requete):
        raise httpx.ConnectError("injoignable")

    with pytest.raises(ErreurReseau):
        client(panne).get_json("https://exemple.org/api")


def test_delai_entre_requetes_respecte():
    temps = [100.0]
    pauses = []

    def dormir(secondes):
        pauses.append(secondes)
        temps[0] += secondes

    c = client(ok, delai_min=10.0, horloge=lambda: temps[0], dormir=dormir)
    c.get_json("https://exemple.org/a")
    temps[0] += 3  # 3 s plus tard
    c.get_json("https://exemple.org/b")
    assert pauses == [pytest.approx(7.0)]


def test_user_agent_envoye():
    recus = []

    def espion(requete):
        recus.append(requete.headers["User-Agent"])
        return ok(requete)

    client(espion).get_json("https://exemple.org/api")
    assert recus[0].startswith("HackathonRadar/")
