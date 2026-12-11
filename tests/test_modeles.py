from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from radar.modeles import Format, Opportunite, Statut, TypeOpportunite


def creer(**changements) -> Opportunite:
    donnees = {
        "source": "ctftime",
        "id_source": "123",
        "titre": "Super CTF",
        "url": "https://exemple.org/ctf",
    }
    donnees.update(changements)
    return Opportunite(**donnees)


def test_valeurs_par_defaut():
    opp = creer()
    assert opp.cle == "ctftime:123"
    assert opp.type is TypeOpportunite.AUTRE
    assert opp.format is Format.INCONNU
    assert opp.statut is Statut.A_VERIFIER
    assert opp.premiere_detection.tzinfo is not None


def test_espaces_supprimes():
    assert creer(titre="  Super CTF  ").titre == "Super CTF"


@pytest.mark.parametrize("titre", ["", "   "])
def test_titre_vide_refuse(titre):
    with pytest.raises(ValidationError):
        creer(titre=titre)


@pytest.mark.parametrize(
    "url", ["ftp://exemple.org", "javascript:alert(1)", "file:///etc/passwd", "pas une url"]
)
def test_url_non_web_refusee(url):
    with pytest.raises(ValidationError):
        creer(url=url)


@pytest.mark.parametrize("source", ["CTFtime", "ctf time", "ctf/../x", ""])
def test_nom_de_source_invalide(source):
    with pytest.raises(ValidationError):
        creer(source=source)


def test_date_sans_fuseau_horaire_refusee():
    with pytest.raises(ValidationError):
        creer(date_debut=datetime(2027, 1, 1, 10, 0))


def test_date_fin_avant_debut_refusee():
    debut = datetime(2027, 1, 10, tzinfo=UTC)
    with pytest.raises(ValidationError):
        creer(date_debut=debut, date_fin=debut - timedelta(days=1))


def test_champ_inconnu_refuse():
    with pytest.raises(ValidationError):
        creer(champ_invente="x")


def test_modification_aussi_verifiee():
    opp = creer()
    with pytest.raises(ValidationError):
        opp.titre = ""
