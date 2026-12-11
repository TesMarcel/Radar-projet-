import json
import logging
from datetime import UTC, datetime, timedelta

import httpx
import pytest

from radar.alertes import resume as r
from radar.alertes.canaux import (
    CanalEmail,
    CanalNtfy,
    CanalTelegram,
    CanalWhatsApp,
    ErreurConfiguration,
    charger_canaux,
    envoyer_partout,
)
from radar.collecte import Bilan
from radar.modeles import Format, Opportunite, Statut

MAINTENANT = datetime(2026, 12, 11, 6, tzinfo=UTC)
JOUR = timedelta(days=1)
JETON = "123456:ABC-def_SECRET"


def creer(ident="1", **changements) -> Opportunite:
    donnees = {
        "source": "a",
        "id_source": ident,
        "titre": f"CTF {ident}",
        "url": f"https://exemple.org/{ident}",
        "format": Format.EN_LIGNE,
        "date_debut": MAINTENANT + 10 * JOUR,
        "date_fin": MAINTENANT + 11 * JOUR,
    }
    donnees.update(changements)
    return Opportunite(**donnees)


def index(*opps):
    return {o.cle: o for o in opps}


def resume_simple() -> r.Resume:
    return r.Resume(nouvelles=[creer("1"), creer("2")])


# --- Construction du résumé -------------------------------------------------


def test_nouvelles_sans_doublons_ni_expirees():
    donnees = index(
        creer("1"),
        creer("2", doublon_de="a:1"),
        creer("3", statut=Statut.EXPIRE),
        creer("4", statut=Statut.ANNULE),
    )
    bilan = Bilan(nouvelles=["a:1", "a:2", "a:3", "a:4"])
    assert [o.cle for o in r.construire(bilan, donnees, MAINTENANT).nouvelles] == ["a:1"]


def test_seules_les_modifications_importantes_comptent():
    donnees = index(creer("1"), creer("2"), creer("3"))
    bilan = Bilan(
        nouvelles=["a:3"],
        champs_modifies={"a:1": ["date_fin", "titre"], "a:2": ["titre"], "a:3": ["date_fin"]},
    )
    resume = r.construire(bilan, donnees, MAINTENANT)
    assert [(o.cle, ch) for o, ch in resume.modifiees] == [("a:1", ["dates"])]


def test_echeance_rappelee_une_seule_fois_a_j_moins_3():
    opp = creer("1", date_limite_inscription=MAINTENANT + 2.5 * JOUR)
    donnees = index(opp)
    rappels = []
    for jour in range(-2, 4):  # le radar tourne une fois par jour
        resume = r.construire(Bilan(), donnees, MAINTENANT + jour * JOUR)
        rappels += [(jour, lib) for _, lib, _ in resume.echeances]
    assert rappels == [(0, "Fin des inscriptions")]


def test_pas_de_rappel_pour_une_nouvelle_deja_annoncee():
    opp = creer("1", date_debut=MAINTENANT + 2.5 * JOUR, date_fin=MAINTENANT + 4 * JOUR)
    resume = r.construire(Bilan(nouvelles=["a:1"]), index(opp), MAINTENANT)
    assert resume.echeances == [] and len(resume.nouvelles) == 1


def test_resume_vide():
    assert r.construire(Bilan(), index(creer("1")), MAINTENANT).vide


# --- Mise en forme ----------------------------------------------------------


def test_titre_accorde():
    assert r.titre(r.Resume(nouvelles=[creer()])) == "Hackathon Radar : 1 nouvelle opportunité"
    resume = r.Resume(nouvelles=[creer("1"), creer("2")], echeances=[(creer("3"), "Début", MAINTENANT)])
    assert r.titre(resume) == "Hackathon Radar : 2 nouvelles opportunités, 1 échéance proche"


def test_texte_long_heure_du_cameroun_et_liens(monkeypatch):
    monkeypatch.delenv("RADAR_FUSEAU", raising=False)
    texte = r.texte_long(r.Resume(nouvelles=[creer("1")]), "https://tableau.exemple")
    assert "🆕 NOUVELLES" in texte
    assert "21/12 07:00" in texte  # 06:00 UTC = 07:00 à Douala
    assert "https://exemple.org/1" in texte
    assert "Tableau de bord : https://tableau.exemple" in texte


def test_dates_approximatives_sans_heure():
    opp = creer("1", date_debut=datetime(2026, 12, 20, tzinfo=UTC),
                date_fin=datetime(2026, 12, 31, 23, 59, tzinfo=UTC), dates_approximatives=True)
    texte = r.texte_long(r.Resume(nouvelles=[opp]))
    assert "20/12 → 31/12" in texte and ":00" not in texte.split("\n")[3]


def test_liste_trop_longue_resumee():
    texte = r.texte_long(r.Resume(nouvelles=[creer(str(i)) for i in range(20)]))
    assert "… et 5 autre(s)" in texte


# --- Canaux -----------------------------------------------------------------


class FauxSMTP:
    instances: list["FauxSMTP"] = []

    def __init__(self, hote, port, **options):
        self.hote, self.port, self.envoyes = hote, port, []
        FauxSMTP.instances.append(self)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def login(self, utilisateur, mot_de_passe):
        self.identifiants = (utilisateur, mot_de_passe)

    def send_message(self, message):
        self.envoyes.append(message)


def test_email():
    FauxSMTP.instances.clear()
    canal = CanalEmail("moi@exemple.org", "motdepasse", "moi@exemple.org", fabrique_smtp=FauxSMTP)
    canal.envoyer(resume_simple())
    smtp = FauxSMTP.instances[0]
    assert (smtp.hote, smtp.port) == ("smtp.gmail.com", 465)
    assert smtp.identifiants == ("moi@exemple.org", "motdepasse")
    message = smtp.envoyes[0]
    assert message["Subject"] == "Hackathon Radar : 2 nouvelles opportunités"
    assert "CTF 1" in message.get_content()


def transport_espion(reponse=None):
    recues = []

    def gestionnaire(requete):
        recues.append(requete)
        return reponse or httpx.Response(200, json={"ok": True})

    return httpx.MockTransport(gestionnaire), recues


def test_telegram_texte_brut():
    transport, recues = transport_espion()
    CanalTelegram(JETON, "42", transport=transport).envoyer(resume_simple())
    assert recues[0].url.path == f"/bot{JETON}/sendMessage"
    corps = json.loads(recues[0].content)
    assert corps["chat_id"] == "42" and "CTF 1" in corps["text"]
    assert "parse_mode" not in corps  # le contenu web n'est jamais interprété


def test_telegram_message_tronque():
    transport, recues = transport_espion()
    gros = r.Resume(nouvelles=[creer(str(i), titre="X" * 290) for i in range(15)])
    CanalTelegram(JETON, "42", transport=transport).envoyer(gros)
    assert len(json.loads(recues[0].content)["text"]) <= 4096


def test_telegram_refus():
    transport, _ = transport_espion(httpx.Response(200, json={"ok": False}))
    with pytest.raises(RuntimeError):
        CanalTelegram(JETON, "42", transport=transport).envoyer(resume_simple())


@pytest.mark.parametrize("jeton,chat", [("pas-un-jeton", "42"), ("1:abc/../x", "42"), (JETON, "abc")])
def test_telegram_configuration_invalide(jeton, chat):
    with pytest.raises(ErreurConfiguration):
        CanalTelegram(jeton, chat)


def test_ntfy():
    transport, recues = transport_espion()
    CanalNtfy("radar-sujet-secret-tres-long", transport=transport).envoyer(resume_simple())
    assert str(recues[0].url) == "https://ntfy.sh"
    corps = json.loads(recues[0].content)
    assert corps["topic"] == "radar-sujet-secret-tres-long"
    assert corps["title"].startswith("Hackathon Radar")
    assert corps["click"] == "https://exemple.org/1"


def test_ntfy_sujet_invalide():
    with pytest.raises(ErreurConfiguration):
        CanalNtfy("../admin")


def test_whatsapp():
    transport, recues = transport_espion(httpx.Response(200, text="Message queued"))
    CanalWhatsApp("+237600000000", "123456", transport=transport).envoyer(resume_simple())
    params = recues[0].url.params
    assert recues[0].url.host == "api.callmebot.com"
    assert params["phone"] == "+237600000000" and params["apikey"] == "123456"


# --- Configuration ----------------------------------------------------------


def test_aucun_canal_par_defaut():
    assert charger_canaux({}) == []


def test_canaux_configures():
    env = {
        "RADAR_EMAIL_ADRESSE": "moi@exemple.org",
        "RADAR_EMAIL_MOT_DE_PASSE": "abcd efgh ijkl mnop",
        "RADAR_TELEGRAM_JETON": JETON,
        "RADAR_TELEGRAM_CHAT_ID": "42",
        "RADAR_NTFY_SUJET": "radar-sujet-secret-tres-long",
        "RADAR_WHATSAPP_TELEPHONE": "+237600000000",
        "RADAR_WHATSAPP_CLE": "123456",
    }
    canaux = charger_canaux(env)
    assert [c.nom for c in canaux] == ["email", "telegram", "ntfy"]  # WhatsApp désactivé par défaut
    assert canaux[0].mot_de_passe == "abcdefghijklmnop"
    assert canaux[0].destinataire == "moi@exemple.org"

    env["RADAR_WHATSAPP_ACTIF"] = "1"
    assert [c.nom for c in charger_canaux(env)][-1] == "whatsapp"


def test_canal_incomplet_ou_invalide_ignore(caplog):
    canaux = charger_canaux(
        {"RADAR_EMAIL_ADRESSE": "moi@exemple.org", "RADAR_TELEGRAM_JETON": "faux", "RADAR_TELEGRAM_CHAT_ID": "1"}
    )
    assert canaux == []
    assert "RADAR_EMAIL_MOT_DE_PASSE" in caplog.text


# --- Envoi ------------------------------------------------------------------


class FauxCanal:
    def __init__(self, nom, erreur=None):
        self.nom, self.erreur, self.recus = nom, erreur, []

    def envoyer(self, resume):
        if self.erreur:
            raise self.erreur
        self.recus.append(resume)


def test_rien_envoye_si_resume_vide():
    canal = FauxCanal("x")
    assert envoyer_partout(r.Resume(), [canal]) == []
    assert canal.recus == []


def test_un_canal_en_panne_n_arrete_pas_les_autres():
    ok = FauxCanal("ok")
    assert envoyer_partout(resume_simple(), [FauxCanal("ko", RuntimeError("x")), ok]) == ["ko"]
    assert len(ok.recus) == 1


def test_aucun_secret_dans_les_journaux(caplog):
    caplog.set_level(logging.DEBUG)
    transport, _ = transport_espion(httpx.Response(401, json={"ok": False}))
    echecs = envoyer_partout(resume_simple(), [CanalTelegram(JETON, "42", transport=transport)])
    assert echecs == ["telegram"]
    assert "401" in caplog.text
    assert "SECRET" not in caplog.text and JETON not in caplog.text


# --- Programme principal ----------------------------------------------------


def test_apercu_sans_envoi(tmp_path, monkeypatch, capsys):
    import radar.__main__ as programme

    class Collecteur:
        nom, domaines, delai_min = "a", ("exemple.org",), 0.0

        def collecter(self, client, maintenant):
            return [creer("1", date_debut=maintenant + 5 * JOUR, date_fin=maintenant + 6 * JOUR)]

    monkeypatch.setattr(programme, "TOUS", [Collecteur()])
    monkeypatch.setattr(programme, "charger_canaux", lambda env: pytest.fail("ne doit rien envoyer"))
    code = programme.main(["--donnees", str(tmp_path / "opps.json"), "--apercu"])
    sortie = capsys.readouterr().out
    assert code == 0
    assert "1 nouvelle opportunité" in sortie and "Version courte" in sortie
