# Hackathon Radar

Radar personnel qui repère les hackathons, CTF, concours d'IA, de data science
et appels à projets, vérifie leur fiabilité et m'alerte des nouveautés.

Gratuit et open source : il tourne chaque jour sur GitHub Actions et publie un
tableau de bord sur GitHub Pages (voir `../PLAN.md` pour le plan complet).

## État d'avancement

| Module | État |
|---|---|
| M1 — Fondations (format des données, stockage, tests) | ✅ Terminé |
| M2 — Premier collecteur (CTFtime) + client web sécurisé | ✅ Terminé |
| M3 — Nettoyage (doublons, expirés, changements) | ✅ Terminé |
| M4 — Automatisation GitHub Actions | ⏳ |
| M5 — Alertes email (+ Telegram optionnel) | ⏳ |

## Installation

Prérequis : [uv](https://docs.astral.sh/uv/) (il installe Python et les dépendances).

```bash
uv sync                  # crée l'environnement et installe les dépendances
uv run pytest            # lance les tests
uv run python -m radar   # lance le radar
```

## Organisation

```
radar/
  modeles.py     # format commun Opportunite (validé par Pydantic)
  stockage.py    # lecture/écriture de data/opportunites.json
  reseau.py      # client web sécurisé (HTTPS, liste blanche, délais)
  collecte.py    # lance les collecteurs et fusionne les résultats
  nettoyage.py   # expiration, purge, doublons (règles déterministes)
  collecteurs/   # une source = un fichier (ctftime.py)
  __main__.py    # point d'entrée en ligne de commande
data/            # données produites par le radar (commitées)
tests/           # tests Pytest
config/          # configuration des sources (à venir)
```

## Choix importants

- **Dates toujours avec fuseau horaire** : une date ambiguë fait rater une échéance.
- **Données dans un JSON trié et déterministe** : l'historique se lit avec `git log`.
- **Écriture atomique** : un arrêt brutal ne corrompt jamais le fichier.
- **Doublons marqués, jamais supprimés** : tous les liens d'origine sont conservés.
- **Expirées purgées après 6 mois** : le fichier reste léger, git garde l'historique.
- **Aucune donnée personnelle ni secret dans ce dépôt** : il est public.

## Licence

MIT — voir [LICENSE](LICENSE).
