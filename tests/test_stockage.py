import json
from datetime import UTC, datetime

import pytest

from radar.modeles import Lieu, Opportunite
from radar.stockage import ErreurStockage, charger, sauvegarder

DATE = datetime(2026, 12, 11, 8, 0, tzinfo=UTC)


def creer(id_source: str, **changements) -> Opportunite:
    donnees = {
        "source": "test",
        "id_source": id_source,
        "titre": f"Opportunité {id_source}",
        "url": f"https://exemple.org/{id_source}",
        "premiere_detection": DATE,
        "derniere_mise_a_jour": DATE,
    }
    donnees.update(changements)
    return Opportunite(**donnees)


def test_fichier_absent_donne_vide(tmp_path):
    assert charger(tmp_path / "absent.json") == {}


def test_aller_retour(tmp_path):
    chemin = tmp_path / "data" / "opps.json"
    originale = creer("1", titre="Hackathon à Douala", lieu=Lieu(pays="Cameroun", ville="Douala"))
    sauvegarder([originale], chemin)

    chargees = charger(chemin)
    assert chargees == {"test:1": originale}
    assert "Hackathon à Douala" in chemin.read_text(encoding="utf-8")  # accents conservés lisiblement


def test_ecriture_deterministe(tmp_path):
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    sauvegarder([creer("2"), creer("1")], a)
    sauvegarder([creer("1"), creer("2")], b)
    assert a.read_bytes() == b.read_bytes()


def test_pas_de_fichier_temporaire_restant(tmp_path):
    sauvegarder([creer("1")], tmp_path / "opps.json")
    assert [p.name for p in tmp_path.iterdir()] == ["opps.json"]


def test_cles_en_double_refusees_a_l_ecriture(tmp_path):
    with pytest.raises(ErreurStockage):
        sauvegarder([creer("1"), creer("1")], tmp_path / "opps.json")


def test_cles_en_double_refusees_a_la_lecture(tmp_path):
    chemin = tmp_path / "opps.json"
    brut = creer("1").model_dump(mode="json")
    chemin.write_text(json.dumps({"version": 1, "opportunites": [brut, brut]}))
    with pytest.raises(ErreurStockage):
        charger(chemin)


def test_mauvaise_version_refusee(tmp_path):
    chemin = tmp_path / "opps.json"
    chemin.write_text(json.dumps({"version": 99, "opportunites": []}))
    with pytest.raises(ErreurStockage):
        charger(chemin)


def test_json_corrompu_refuse(tmp_path):
    chemin = tmp_path / "opps.json"
    chemin.write_text("{pas du json")
    with pytest.raises(ErreurStockage):
        charger(chemin)


def test_fichier_lisible_par_tous(tmp_path):
    chemin = tmp_path / "opps.json"
    sauvegarder([creer("1")], chemin)
    assert chemin.stat().st_mode & 0o777 == 0o644
