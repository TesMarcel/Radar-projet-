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
| M4 — Automatisation GitHub Actions | ✅ Prêt (actif une fois poussé) |
| M5 — Alertes email, Telegram, ntfy (+ WhatsApp optionnel) | ✅ Prêt (à configurer) |
| M6 — Tableau de bord (GitHub Pages, installable) | ✅ Prêt (actif une fois poussé) |
| M7 — Sources Devpost, MLH, Zindi | ✅ Terminé (Kaggle : plus tard, demande un compte) |
| M8 — IA locale (Ollama) | ⏸️ Mise de côté pour l'instant |
| M9 — Anti-fraude (score explicable) | ✅ Terminé |
| M10 — Compatibilité avec mon profil | ✅ Terminé |
| M11 — Classement personnalisé « Pour moi » | ✅ Terminé |

## Installation

Prérequis : [uv](https://docs.astral.sh/uv/) (il installe Python et les dépendances).

```bash
uv sync                  # crée l'environnement et installe les dépendances
uv run pytest            # lance les tests
uv run python -m radar   # lance le radar
```

## Tableau de bord

Site statique (React + TypeScript + Tailwind) dans `site/`, publié sur GitHub Pages :
liste avec recherche et filtres, fiches détaillées, calendrier, opportunités sauvegardées ★
(gardées dans le navigateur uniquement), thème sombre, installable comme application.

```bash
cd site
npm ci            # installe les dépendances (versions exactes)
npm run dev       # site de développement sur http://localhost:5173
npm run verifier  # types + tests
npm run build     # version publiable dans site/dist
```

## Automatisation (GitHub Actions)

| Workflow | Quand | Ce qu'il fait |
|---|---|---|
| `tests.yml` | À chaque envoi de code | Lance tous les tests (moteur Python + site) |
| `pages.yml` | Après chaque radar, ou si le site change | Compile et publie le tableau de bord sur GitHub Pages |
| `radar.yml` | Chaque jour à 05:17 UTC (06:17 au Cameroun), ou à la main | Collecte, nettoie, et commite `data/opportunites.json` s'il a changé |

Lancer le radar à la main : onglet **Actions** du dépôt → **Radar quotidien** → **Run workflow**.

Sécurité : permissions minimales (lecture seule, écriture seulement pour le job du radar),
actions épinglées sur un commit précis, dépendances figées par `uv.lock`.

## Sources

| Source | Contenu | Accès | Requêtes / jour |
|---|---|---|---|
| CTFtime | CTF / cybersécurité | API publique documentée | 1 |
| Devpost | Hackathons (surtout en ligne) | JSON public de leur site | ≤ 10 (40 annonces/page) |
| MLH | Hackathons étudiants | JSON intégré à la page publique | 1 |
| Zindi | Data science / IA (Afrique) | API publique de leur site | 1 |

Pour chaque source : `robots.txt` et conditions vérifiés, données réduites à l'essentiel
(pas de copie des descriptions), lien vers l'annonce d'origine, pause entre deux requêtes.
Devpost ne donne que des jours : ces dates sont marquées « approximatives » et affichées sans heure.

## Anti-fraude

Chaque opportunité active reçoit un **score de confiance sur 100** et un rapport (`radar/antifraude.py`),
calculés par des règles simples et explicables, sans IA :

- ✅ **éléments confirmés** : source modérée (CTFtime, MLH, Zindi), organisateur, site officiel, dates, autre source ;
- ❔ **informations manquantes** : jamais un motif de suspicion à elles seules ;
- ⚠️ **signaux de risque** : frais demandés, lien vers une adresse IP ou raccourci, site non sécurisé,
  dates incohérentes, titre peu informatif…

Statuts : **Vérifié**, **À vérifier**, **Informations insuffisantes**, **Suspect** (plus *Expiré* et *Annulé*,
gérés par le nettoyage). Les sites des organisateurs ne sont pas visités : le rapport l'indique.
Un score élevé est une aide à la décision, **pas une garantie**.

## Profil, compatibilité et classement

Dans l'onglet **Mon profil** du tableau de bord, tu indiques tes compétences, tes domaines préférés,
ton niveau, si tu es étudiant et où tu peux te rendre. **Ce profil reste dans ton navigateur**
(`localStorage`) : il n'est jamais envoyé ni publié dans le dépôt, et il faut le remplir sur chaque appareil.

- **Compatibilité** (`site/src/lib/compatibilite.ts`) : les compétences attendues sont déduites du type et
  des thèmes annoncés par la source. La fiche montre ce que tu maîtrises, ce qui manque, les conditions non
  remplies (présentiel inaccessible, réservé aux étudiants, sur invitation…) et une recommandation.
  C'est une adéquation technique, **pas une probabilité de victoire**.
- **Classement « Pour moi »** (`site/src/lib/classement.ts`) : moyenne pondérée de six critères (fiabilité,
  compétences, domaines, accessibilité, récompenses, échéance) selon **tes** priorités, réglables dans le
  profil. Une opportunité inaccessible ou suspecte n'est jamais en tête, et chaque rang est expliqué.

## Alertes

Un seul récapitulatif par exécution, et **rien du tout s'il n'y a rien de nouveau** :
nouvelles opportunités, modifications importantes (dates, lieu, format, conditions),
échéances qui tombent dans 3 jours.

Voir les messages sans rien envoyer :

```bash
uv run python -m radar --apercu
```

Chaque canal s'active en ajoutant ses secrets dans GitHub
(**Settings → Secrets and variables → Actions**) :

| Canal | Secrets | Remarques |
|---|---|---|
| Email | `RADAR_EMAIL_ADRESSE`, `RADAR_EMAIL_MOT_DE_PASSE` (+ `RADAR_EMAIL_DESTINATAIRE` optionnel) | Gmail avec un **mot de passe d'application**, jamais le vrai mot de passe |
| Telegram | `RADAR_TELEGRAM_JETON`, `RADAR_TELEGRAM_CHAT_ID` | Bot créé avec @BotFather |
| Push (ntfy) | `RADAR_NTFY_SUJET` | Nom long et aléatoire : il fait office de mot de passe |
| WhatsApp | `RADAR_WHATSAPP_TELEPHONE`, `RADAR_WHATSAPP_CLE` + variable `RADAR_WHATSAPP_ACTIF=1` | Optionnel. CallMeBot est un service tiers non open source |

Variable optionnelle : `RADAR_URL_TABLEAU` (lien vers le tableau de bord dans les messages).

Les textes venant des sites sont envoyés en texte brut, et aucune URL contenant
un secret n'est écrite dans les journaux.

## Organisation

```
radar/
  modeles.py     # format commun Opportunite (validé par Pydantic)
  stockage.py    # lecture/écriture de data/opportunites.json
  reseau.py      # client web sécurisé (HTTPS, liste blanche, délais)
  collecte.py    # lance les collecteurs et fusionne les résultats
  nettoyage.py   # expiration, purge, doublons (règles déterministes)
  alertes/       # résumé des nouveautés + canaux (email, Telegram, ntfy, WhatsApp)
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
