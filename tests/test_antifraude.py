from datetime import UTC, datetime, timedelta

from radar.antifraude import SCORE_DE_DEPART, evaluer, verifier_tout
from radar.collecte import Bilan, lancer
from radar.modeles import Opportunite, Statut, TypeSignal
from radar.stockage import charger

MAINTENANT = datetime(2026, 12, 11, 12, tzinfo=UTC)
JOUR = timedelta(days=1)


def creer(source="ctftime", ident="1", **changements) -> Opportunite:
    donnees = {
        "source": source,
        "id_source": ident,
        "titre": "Exemple CTF 2026",
        "url": f"https://exemple.org/{source}/{ident}",
        "url_officielle": "https://exemple-ctf.org",
        "organisateur": "Équipe Exemple",
        "date_debut": MAINTENANT + 10 * JOUR,
        "date_fin": MAINTENANT + 11 * JOUR,
    }
    donnees.update(changements)
    return Opportunite(**donnees)


def analyser(opp, *autres):
    toutes = {o.cle: o for o in (opp, *autres)}
    return evaluer(opp, toutes, MAINTENANT)


def codes(verification, type_=None):
    return [s.code for s in verification.signaux if type_ is None or s.type is type_]


def test_score_explicable_somme_des_signaux():
    verification, _ = analyser(creer())
    assert verification.score == SCORE_DE_DEPART + sum(s.points for s in verification.signaux)
    assert all(s.message for s in verification.signaux)


def test_source_moderee_complete_est_verifiee():
    verification, statut = analyser(creer())
    assert statut is Statut.VERIFIE
    assert codes(verification, TypeSignal.RISQUE) == []
    assert verification.score >= 75


def test_devpost_seul_reste_a_verifier():
    # Devpost : chacun peut créer un hackathon, la source ne garantit rien.
    _, statut = analyser(creer("devpost"))
    assert statut is Statut.A_VERIFIER


def test_inconnue_n_est_jamais_suspecte_pour_ce_seul_motif():
    # Cahier des charges : « ne jamais déclarer frauduleux parce qu'inconnu ou mal documenté ».
    pauvre = creer("ctftime", organisateur=None, url_officielle=None, date_debut=None, date_fin=None)
    verification, statut = analyser(pauvre)
    assert statut is Statut.INFORMATIONS_INSUFFISANTES
    assert codes(verification, TypeSignal.RISQUE) == []
    assert set(codes(verification, TypeSignal.MANQUE)) == {"organisateur_absent", "site_absent", "dates_absentes"}


def test_frais_et_lien_ip_rendent_suspecte():
    verification, statut = analyser(
        creer("devpost", organisateur=None, url_officielle="http://203.0.113.7/inscription",
              frais_participation="50 USD à payer par Western Union")
    )
    assert statut is Statut.SUSPECT
    assert {"frais", "site_ip", "site_http"} <= set(codes(verification, TypeSignal.RISQUE))


def test_frais_seuls_ne_suffisent_pas_a_condamner():
    _, statut = analyser(creer("mlh", frais_participation="10 € de frais de repas"))
    assert statut is Statut.A_VERIFIER  # à vérifier, pas suspect


def test_plateforme_hebergeante_non_penalisee_sans_site():
    v, statut = analyser(creer("zindi", url_officielle=None))
    assert "site_absent" not in codes(v) and "page_hebergee" in codes(v, TypeSignal.CONFIRME)
    assert statut is Statut.VERIFIE  # Zindi modère, organisateur connu, aucun risque


def test_signaux_de_liens():
    v, _ = analyser(creer(url_officielle="https://bit.ly/abc"))
    assert "raccourcisseur" in codes(v)
    v, _ = analyser(creer(url_officielle="https://super-prix.xyz"))
    assert "extension" in codes(v)


def test_incoherences_de_dates():
    v, _ = analyser(creer(date_limite_inscription=MAINTENANT + 20 * JOUR))
    assert "inscription_apres_fin" in codes(v)
    v, _ = analyser(creer(date_fin=MAINTENANT + 500 * JOUR))
    assert "duree" in codes(v)
    v, _ = analyser(creer(date_debut=MAINTENANT + 800 * JOUR, date_fin=MAINTENANT + 801 * JOUR))
    assert "tres_loin" in codes(v)


def test_titre_peu_informatif():
    assert "titre" in codes(analyser(creer(titre="evensonarisnord"))[0])
    assert "titre" not in codes(analyser(creer(titre="hackathon2026"))[0])
    assert "titre" not in codes(analyser(creer(titre="BSides Algiers"))[0])


def test_verification_croisee_confirme():
    principale = creer("devpost", "1", titre="Hack Exemple")
    copie = creer("mlh", "2", titre="Hack Exemple", doublon_de="devpost:1")
    verification, statut = analyser(principale, copie)
    assert "multi_sources" in codes(verification, TypeSignal.CONFIRME)
    assert statut is Statut.VERIFIE  # recoupée par une source modérée
    assert len(verification.sources_consultees) == 2


def test_score_borne_entre_0_et_100():
    pire = creer("inconnue", titre="evensonarisnord", organisateur=None, url_officielle="http://10.0.0.1",
                 frais_participation="oui", date_limite_inscription=MAINTENANT + 500 * JOUR,
                 date_fin=MAINTENANT + 400 * JOUR)
    assert analyser(pire)[0].score == 0


def test_expirees_et_annulees_ignorees():
    donnees = {o.cle: o for o in (creer(ident="1", statut=Statut.EXPIRE), creer(ident="2", statut=Statut.ANNULE))}
    resultat = verifier_tout(donnees, MAINTENANT, Bilan())
    assert all(o.verification is None for o in resultat.values())


def test_date_de_verification_stable_si_rien_ne_change():
    donnees = {"ctftime:1": creer()}
    une = verifier_tout(donnees, MAINTENANT, Bilan())
    deux = verifier_tout(une, MAINTENANT + JOUR, Bilan())
    assert deux["ctftime:1"].verification.date == MAINTENANT  # pas réécrite chaque jour


def test_nouvelle_suspecte_signalee_dans_le_bilan():
    bilan = Bilan()
    douteuse = creer("devpost", organisateur=None, url_officielle="http://203.0.113.7", frais_participation="oui")
    verifier_tout({douteuse.cle: douteuse}, MAINTENANT, bilan)
    assert bilan.suspectes == ["devpost:1"]


class FauxCollecteur:
    nom = "ctftime"
    domaines = ("exemple.org",)
    delai_min = 0.0

    def collecter(self, client, maintenant):
        return [creer()]


def test_rapport_enregistre_et_fichier_stable(tmp_path):
    chemin = tmp_path / "opps.json"
    lancer([FauxCollecteur()], chemin, MAINTENANT)
    opp = charger(chemin)["ctftime:1"]
    assert opp.statut is Statut.VERIFIE and opp.verification.version_regles == 1
    avant = chemin.read_bytes()
    lancer([FauxCollecteur()], chemin, MAINTENANT + JOUR)
    assert chemin.read_bytes() == avant
