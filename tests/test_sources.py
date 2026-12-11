"""Tests des collecteurs Devpost, MLH et Zindi (données fictives au format réel, sans réseau)."""

import json
from datetime import UTC, datetime

import httpx
import pytest

from radar.collecteurs import TOUS
from radar.collecteurs.base import ErreurCollecte, sans_html
from radar.collecteurs.devpost import CollecteurDevpost, lire_periode
from radar.collecteurs.devpost import convertir as devpost
from radar.collecteurs.mlh import CollecteurMlh, extraire_evenements, saison
from radar.collecteurs.mlh import convertir as mlh
from radar.collecteurs.zindi import CollecteurZindi
from radar.collecteurs.zindi import convertir as zindi
from radar.modeles import Format, TypeOpportunite
from radar.reseau import ClientWeb

MAINTENANT = datetime(2026, 12, 11, 12, tzinfo=UTC)


def client(domaine, gestionnaire):
    return ClientWeb([domaine], transport=httpx.MockTransport(gestionnaire), dormir=lambda s: None)


def test_tous_les_collecteurs_ont_un_nom_unique():
    noms = [c.nom for c in TOUS]
    assert noms == ["ctftime", "devpost", "mlh", "zindi"] and len(set(noms)) == len(noms)


def test_sans_html():
    assert sans_html("$<span data-currency-value>120,000</span>") == "$120,000"
    assert sans_html("R&amp;D") == "R&D"


# --- Devpost ----------------------------------------------------------------


@pytest.mark.parametrize(
    "texte,debut,fin",
    [
        ("Dec 04 - 11, 2026", (2026, 12, 4), (2026, 12, 11)),
        ("Nov 20 - Dec 15, 2026", (2026, 11, 20), (2026, 12, 15)),
        ("Nov 20, 2026 - Jan 10, 2027", (2026, 11, 20), (2027, 1, 10)),
        ("Dec 20 - Jan 05, 2027", (2026, 12, 20), (2027, 1, 5)),  # changement d'année sans la 1re année
        ("Dec 04, 2026", (2026, 12, 4), (2026, 12, 4)),
    ],
)
def test_periode_devpost(texte, debut, fin):
    d, f = lire_periode(texte)
    assert (d.year, d.month, d.day) == debut and (d.hour, d.minute) == (0, 0)
    assert (f.year, f.month, f.day) == fin and (f.hour, f.minute) == (23, 59)
    assert d.tzinfo is UTC and f.tzinfo is UTC


@pytest.mark.parametrize("texte", ["", "bientôt", "Foo 04 - 11, 2026", "Dec 04 - 11"])
def test_periode_devpost_invalide(texte):
    with pytest.raises((ValueError, KeyError)):
        lire_periode(texte)


def annonce_devpost(**changements):
    h = {
        "id": 31468,
        "title": "Exemple Hackathon",
        "displayed_location": {"icon": "globe", "location": "Online"},
        "url": "https://exemple-hackathon.devpost.com/",
        "submission_period_dates": "Nov 20 - Dec 15, 2026",
        "prize_amount": "$<span data-currency-value>10,000</span>",
        "prizes_counts": {"cash": 3, "other": 2},
        "organization_name": "Exemple Org",
        "invite_only": False,
        "eligibility_requirement_invite_only_description": None,
        "themes": [{"id": 1, "name": "Machine Learning/AI"}],
    }
    h.update(changements)
    return h


def test_conversion_devpost():
    o = devpost(annonce_devpost(), MAINTENANT)
    assert o.cle == "devpost:31468" and o.type is TypeOpportunite.HACKATHON
    assert o.format is Format.EN_LIGNE and o.lieu.texte is None
    assert o.recompenses == "$10,000 en espèces, 2 prix non monétaires"
    assert o.organisateur == "Exemple Org" and o.eligibilite is None
    assert o.date_fin == datetime(2026, 12, 15, 23, 59, tzinfo=UTC)
    assert o.dates_approximatives is True  # Devpost ne donne pas d'heure
    assert o.themes == ["Machine Learning/AI"]


def test_devpost_presentiel_sur_invitation_sans_argent():
    o = devpost(
        annonce_devpost(
            displayed_location={"icon": "map-marker-alt", "location": "University of Maryland"},
            invite_only=True,
            eligibility_requirement_invite_only_description="UMD students only",
            prize_amount="$<span data-currency-value>0</span>",
            prizes_counts={"cash": 0, "other": 1},
        ),
        MAINTENANT,
    )
    assert o.format is Format.PRESENTIEL and o.lieu.texte == "University of Maryland"
    assert o.eligibilite == "Sur invitation : UMD students only"
    assert o.recompenses == "1 prix non monétaire"


@pytest.mark.parametrize("url", ["https://pirate.example/", "javascript:alert(1)", None])
def test_devpost_lien_hors_devpost_refuse(url):
    with pytest.raises(ValueError):
        devpost(annonce_devpost(url=url), MAINTENANT)


def test_devpost_pagination_et_annonces_invalides():
    requetes = []

    def gestionnaire(requete):
        requetes.append(requete)
        page = int(requete.url.params["page"])
        annonces = {
            1: [annonce_devpost(id=i) for i in range(40)],
            2: [annonce_devpost(id=100), annonce_devpost(id=101, submission_period_dates="?"), "x"],
        }[page]
        return httpx.Response(200, json={"hackathons": annonces, "meta": {"total_count": 43}})

    resultats = CollecteurDevpost().collecter(client("devpost.com", gestionnaire), MAINTENANT)
    assert len(requetes) == 2  # s'arrête quand tout est récupéré
    assert requetes[0].url.params.get_list("status[]") == ["upcoming", "open"]
    assert requetes[0].url.params["per_page"] == "40"
    assert len(resultats) == 41  # 40 + 1 valide sur la page 2


def test_devpost_reponse_inattendue():
    with pytest.raises(ErreurCollecte):
        CollecteurDevpost().collecter(
            client("devpost.com", lambda r: httpx.Response(200, json={"erreur": 1})), MAINTENANT
        )


# --- MLH --------------------------------------------------------------------


def evenement_mlh(**changements):
    e = {
        "id": "01a1eb17-3f68",
        "slug": "hack-exemple-2027",
        "name": "Hack Exemple 2027",
        "startsAt": "2027-01-08T22:00:00Z",
        "endsAt": "2027-01-10T22:00:00Z",
        "location": "Toronto, Ontario",
        "formatType": "physical",
        "websiteUrl": "https://hackexemple.org",
        "venueAddress": {"city": "Toronto", "state": "Ontario", "country": "CA"},
        "organizationName": None,
    }
    e.update(changements)
    return e


def page_mlh(evenements) -> str:
    donnees = {"component": "SeasonEvents/Index", "props": {"upcomingEvents": evenements, "pastEvents": []}}
    return (
        "<html><body><div id=app></div>"
        f'<script data-page="app" type="application/json">{json.dumps(donnees)}</script></body></html>'
    )


def test_saison_mlh():
    assert saison(datetime(2026, 12, 11, tzinfo=UTC)) == 2027
    assert saison(datetime(2027, 3, 1, tzinfo=UTC)) == 2027
    assert saison(datetime(2027, 8, 1, tzinfo=UTC)) == 2028


def test_conversion_mlh():
    o = mlh(evenement_mlh(), MAINTENANT)
    assert o.cle == "mlh:hack-exemple-2027"
    assert str(o.url) == "https://www.mlh.com/events/hack-exemple-2027"
    assert str(o.url_officielle) == "https://hackexemple.org/"
    assert o.format is Format.PRESENTIEL
    assert (o.lieu.ville, o.lieu.pays, o.lieu.texte) == ("Toronto", "CA", "Toronto, Ontario")
    assert o.date_debut == datetime(2027, 1, 8, 22, tzinfo=UTC)
    assert mlh(evenement_mlh(customFields={"hackathon_focus": ["Hardware", "Hardware", ""]}), MAINTENANT).themes == [
        "Hardware"
    ]


def test_mlh_en_ligne_et_slug_piege():
    assert mlh(evenement_mlh(formatType="digital"), MAINTENANT).format is Format.EN_LIGNE
    with pytest.raises(ValueError):
        mlh(evenement_mlh(slug="../admin"), MAINTENANT)


def test_mlh_page_modifiee():
    with pytest.raises(ErreurCollecte, match="introuvables"):
        extraire_evenements("<html>nouvelle page</html>")
    with pytest.raises(ErreurCollecte):
        extraire_evenements('<script data-page="app">{"props": {}}</script>')


def test_collecte_mlh():
    requetes = []

    def gestionnaire(requete):
        requetes.append(requete)
        return httpx.Response(200, text=page_mlh([evenement_mlh(), evenement_mlh(slug="b", startsAt="x")]))

    resultats = CollecteurMlh().collecter(client("www.mlh.com", gestionnaire), MAINTENANT)
    assert str(requetes[0].url) == "https://www.mlh.com/seasons/2027/events"
    assert [o.id_source for o in resultats] == ["hack-exemple-2027"]


# --- Zindi ------------------------------------------------------------------


def competition_zindi(**changements):
    c = {
        "id": "exemple-ai-challenge",
        "title": "Exemple AI Challenge",
        "start_time": "2026-11-09T13:00:00.000Z",
        "end_time": "2027-02-14T23:59:00.000Z",
        "entries_close_at": None,
        "reward": "$10 000 USD",
        "reward_type": "prize",
        "is_access_restricted": False,
        "secret_code_required": False,
        "is_beginner_friendly": True,
        "organization": None,
        "open": True,
        "kind": "competition",
    }
    c.update(changements)
    return c


def test_conversion_zindi():
    o = zindi(competition_zindi(), MAINTENANT)
    assert o.cle == "zindi:exemple-ai-challenge" and o.type is TypeOpportunite.DATA_SCIENCE
    assert str(o.url) == "https://zindi.world/competitions/exemple-ai-challenge"
    assert o.recompenses == "$10 000 USD" and o.eligibilite == "Adaptée aux débutants"
    assert o.date_fin == datetime(2027, 2, 14, 23, 59, tzinfo=UTC)


def test_zindi_points_et_acces_restreint():
    o = zindi(
        competition_zindi(reward_type="points", is_access_restricted=True, is_beginner_friendly=False,
                          organization={"name": "Org Exemple"}),
        MAINTENANT,
    )
    assert o.recompenses == "Points Zindi uniquement (pas de prix en argent)"
    assert o.eligibilite == "Accès restreint (conditions sur la page Zindi)"
    assert o.organisateur == "Org Exemple"


def test_zindi_identifiant_avec_majuscules_accepte():
    assert zindi(competition_zindi(id="GenAI-for-Good-Challenge"), MAINTENANT).id_source == "GenAI-for-Good-Challenge"


def test_collecte_zindi():
    requetes = []

    def gestionnaire(requete):
        requetes.append(requete)
        return httpx.Response(
            200,
            json={"data": [competition_zindi(), competition_zindi(id="fermee", open=False),
                           competition_zindi(id="Pas Valide!")], "meta": {}},
        )

    resultats = CollecteurZindi().collecter(client("api.zindi.world", gestionnaire), MAINTENANT)
    assert requetes[0].url.params["status"] == "open"
    assert [o.id_source for o in resultats] == ["exemple-ai-challenge"]
