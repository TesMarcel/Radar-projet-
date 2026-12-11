from datetime import UTC, datetime, timedelta

from radar.collecte import Bilan, lancer
from radar.modeles import Opportunite, Statut
from radar.nettoyage import (
    est_expiree,
    marquer_doublons,
    mettre_a_jour_expiration,
    nettoyer,
    normaliser_titre,
    purger,
)
from radar.stockage import charger

MAINTENANT = datetime(2026, 12, 11, 12, tzinfo=UTC)
JOUR = timedelta(days=1)


def creer(source="a", ident="1", **changements) -> Opportunite:
    donnees = {
        "source": source,
        "id_source": ident,
        "titre": f"Événement {source}{ident}",
        "url": f"https://exemple.org/{source}/{ident}",
        "premiere_detection": MAINTENANT - 10 * JOUR,
        "derniere_mise_a_jour": MAINTENANT - 10 * JOUR,
    }
    donnees.update(changements)
    return Opportunite(**donnees)


def index(*opps):
    return {o.cle: o for o in opps}


# --- Expiration -------------------------------------------------------------


def test_expiree_selon_date_de_fin():
    assert est_expiree(creer(date_debut=MAINTENANT - 3 * JOUR, date_fin=MAINTENANT - JOUR), MAINTENANT)
    assert not est_expiree(creer(date_debut=MAINTENANT - 3 * JOUR, date_fin=MAINTENANT + JOUR), MAINTENANT)


def test_sans_date_de_fin_expire_7_jours_apres_le_debut():
    assert not est_expiree(creer(date_debut=MAINTENANT - 6 * JOUR), MAINTENANT)
    assert est_expiree(creer(date_debut=MAINTENANT - 8 * JOUR), MAINTENANT)


def test_sans_aucune_date_jamais_expiree():
    assert not est_expiree(creer(), MAINTENANT)


def test_statut_passe_a_expire_puis_redevient_actif():
    bilan = Bilan()
    passee = creer(date_debut=MAINTENANT - 3 * JOUR, date_fin=MAINTENANT - JOUR)
    resultat = mettre_a_jour_expiration(index(passee), MAINTENANT, bilan)
    assert resultat["a:1"].statut is Statut.EXPIRE
    assert bilan.expirees == ["a:1"]

    repoussee = resultat["a:1"].model_copy(update={"date_fin": MAINTENANT + 5 * JOUR})
    bilan = Bilan()
    resultat = mettre_a_jour_expiration(index(repoussee), MAINTENANT, bilan)
    assert resultat["a:1"].statut is Statut.A_VERIFIER
    assert bilan.reactivees == ["a:1"]


def test_annulee_jamais_modifiee():
    annulee = creer(statut=Statut.ANNULE, date_fin=MAINTENANT - JOUR)
    resultat = mettre_a_jour_expiration(index(annulee), MAINTENANT, Bilan())
    assert resultat["a:1"].statut is Statut.ANNULE


def test_purge_des_expirees_depuis_plus_de_6_mois():
    vieille = creer(ident="1", statut=Statut.EXPIRE, date_fin=MAINTENANT - 200 * JOUR)
    recente = creer(ident="2", statut=Statut.EXPIRE, date_fin=MAINTENANT - 30 * JOUR)
    active = creer(ident="3", date_fin=MAINTENANT - 200 * JOUR)  # pas encore marquée
    bilan = Bilan()
    resultat = purger(index(vieille, recente, active), MAINTENANT, bilan)
    assert set(resultat) == {"a:2", "a:3"}
    assert bilan.supprimees == ["a:1"]


# --- Doublons ---------------------------------------------------------------


def test_normalisation_du_titre():
    assert normaliser_titre("  Hackathon IA — Édition 2027 ! ") == "hackathon ia edition 2027"


def test_meme_titre_meme_jour_est_un_doublon():
    debut = datetime(2027, 1, 10, 9, tzinfo=UTC)
    principale = creer("a", "1", titre="Hackathon IA 2027", date_debut=debut)
    copie = creer(
        "b", "7", titre="hackathon ia  2027 !", date_debut=debut + timedelta(hours=2),
        premiere_detection=MAINTENANT,
    )
    bilan = Bilan()
    resultat = marquer_doublons(index(principale, copie), bilan)
    assert resultat["a:1"].doublon_de is None
    assert resultat["b:7"].doublon_de == "a:1"  # la plus ancienne reste principale
    assert bilan.doublons == ["b:7"]


def test_meme_site_officiel_meme_jour_est_un_doublon():
    debut = datetime(2027, 1, 10, tzinfo=UTC)
    a = creer("a", "1", titre="Titre A", date_debut=debut, url_officielle="https://www.ctf.org/2027/")
    b = creer("b", "2", titre="Autre titre", date_debut=debut, url_officielle="https://ctf.org/2027",
              premiere_detection=MAINTENANT)
    assert marquer_doublons(index(a, b), Bilan())["b:2"].doublon_de == "a:1"


def test_editions_annuelles_ne_sont_pas_des_doublons():
    a = creer("a", "1", titre="Super CTF", date_debut=datetime(2026, 5, 1, tzinfo=UTC))
    b = creer("a", "2", titre="Super CTF", date_debut=datetime(2027, 5, 1, tzinfo=UTC))
    resultat = marquer_doublons(index(a, b), Bilan())
    assert resultat["a:1"].doublon_de is None and resultat["a:2"].doublon_de is None


def test_doublon_transitif_rattache_a_une_seule_principale():
    debut = datetime(2027, 1, 10, tzinfo=UTC)
    a = creer("a", "1", titre="Titre X", date_debut=debut, premiere_detection=MAINTENANT - 3 * JOUR)
    b = creer("b", "1", titre="Titre X", date_debut=debut, url_officielle="https://x.org",
              premiere_detection=MAINTENANT - 2 * JOUR)
    c = creer("c", "1", titre="Titre Y", date_debut=debut, url_officielle="https://x.org",
              premiere_detection=MAINTENANT - JOUR)
    resultat = marquer_doublons(index(a, b, c), Bilan())
    assert [resultat[k].doublon_de for k in ("a:1", "b:1", "c:1")] == [None, "a:1", "a:1"]


def test_doublon_libere_si_l_evenement_change():
    debut = datetime(2027, 1, 10, tzinfo=UTC)
    ancienne_copie = creer("b", "2", titre="Autre", date_debut=debut, doublon_de="a:1")
    resultat = marquer_doublons(index(creer("a", "1", date_debut=debut), ancienne_copie), Bilan())
    assert resultat["b:2"].doublon_de is None


def test_nettoyage_stable():
    debut = datetime(2027, 1, 10, tzinfo=UTC)
    donnees = index(creer("a", "1", titre="T", date_debut=debut), creer("b", "1", titre="T", date_debut=debut))
    une_fois = nettoyer(donnees, MAINTENANT, Bilan())
    bilan = Bilan()
    assert nettoyer(une_fois, MAINTENANT, bilan) == une_fois
    assert bilan == Bilan()


# --- Intégration avec la collecte -------------------------------------------


class FauxCollecteur:
    nom = "a"
    domaines = ("exemple.org",)
    delai_min = 0.0

    def __init__(self, opps):
        self.opps = opps

    def collecter(self, client, maintenant):
        return self.opps


def test_champs_modifies_et_expiration_dans_le_bilan(tmp_path):
    chemin = tmp_path / "opps.json"
    debut = MAINTENANT + 5 * JOUR
    lancer([FauxCollecteur([creer(date_debut=debut, date_fin=debut + JOUR)])], chemin, MAINTENANT)

    nouvelle_fin = debut + 2 * JOUR
    bilan = lancer([FauxCollecteur([creer(date_debut=debut, date_fin=nouvelle_fin)])], chemin, MAINTENANT)
    assert bilan.champs_modifies == {"a:1": ["date_fin"]}

    plus_tard = nouvelle_fin + JOUR
    bilan = lancer([FauxCollecteur([])], chemin, plus_tard)
    assert bilan.expirees == ["a:1"]
    assert charger(chemin)["a:1"].statut is Statut.EXPIRE
