"""Client web prudent : toutes les requêtes du radar passent par ici.

Protections :
- HTTPS uniquement, et seulement vers une liste blanche de domaines
  (empêche qu'une donnée piégée fasse appeler une adresse interne : SSRF) ;
- aucune redirection suivie automatiquement ;
- délai minimum entre deux requêtes vers un même site (politesse, robots.txt) ;
- délai d'attente et taille de réponse limités.
"""

import json
import logging
import time
from collections.abc import Callable, Iterable
from typing import Any

import httpx

journal = logging.getLogger(__name__)

# httpx et httpcore écrivent l'URL complète dans leurs journaux, or elle peut
# contenir un secret (jeton Telegram dans le chemin, clé CallMeBot dans les
# paramètres). On les fait taire ici, quel que soit le programme qui nous utilise.
for _bibliotheque in ("httpx", "httpcore"):
    logging.getLogger(_bibliotheque).setLevel(logging.WARNING)

USER_AGENT = "HackathonRadar/0.1 (veille personnelle, 1 requete/jour)"


class ErreurReseau(Exception):
    """Requête refusée ou échouée."""


class ClientWeb:
    def __init__(
        self,
        domaines_autorises: Iterable[str],
        *,
        delai_min: float = 10.0,
        timeout: float = 20.0,
        taille_max: int = 5_000_000,
        transport: httpx.BaseTransport | None = None,
        horloge: Callable[[], float] = time.monotonic,
        dormir: Callable[[float], None] = time.sleep,
    ) -> None:
        self._domaines = tuple(d.lower().strip(".") for d in domaines_autorises)
        if not self._domaines:
            raise ValueError("au moins un domaine autorisé est nécessaire")
        self._delai_min = delai_min
        self._taille_max = taille_max
        self._horloge = horloge
        self._dormir = dormir
        self._derniere_requete: dict[str, float] = {}
        self._client = httpx.Client(
            timeout=timeout,
            follow_redirects=False,
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
            transport=transport,
        )

    def __enter__(self) -> "ClientWeb":
        return self

    def __exit__(self, *_: object) -> None:
        self._client.close()

    def _verifier(self, url: str) -> httpx.URL:
        # Les messages d'erreur ne citent jamais l'URL complète : elle peut
        # contenir un secret (jeton Telegram, clé d'API...).
        try:
            adresse = httpx.URL(url)
        except (httpx.InvalidURL, TypeError):
            raise ErreurReseau("URL invalide") from None
        if adresse.scheme != "https":
            raise ErreurReseau(f"seul HTTPS est autorisé (reçu {adresse.scheme!r})")
        hote = adresse.host.lower()
        if not any(hote == d or hote.endswith("." + d) for d in self._domaines):
            raise ErreurReseau(f"domaine non autorisé : {hote!r}")
        return adresse

    def _patienter(self, hote: str) -> None:
        derniere = self._derniere_requete.get(hote)
        if derniere is not None:
            reste = self._delai_min - (self._horloge() - derniere)
            if reste > 0:
                journal.debug("pause de %.1f s avant %s", reste, hote)
                self._dormir(reste)
        self._derniere_requete[hote] = self._horloge()

    def requete(
        self,
        methode: str,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        json_corps: Any = None,
        entetes: dict[str, str] | None = None,
    ) -> bytes:
        """Envoie une requête et renvoie le contenu de la réponse (2xx uniquement)."""
        adresse = self._verifier(url)
        hote = adresse.host.lower()
        self._patienter(hote)
        journal.info("%s https://%s/…", methode, hote)  # jamais le chemin ni les paramètres
        try:
            with self._client.stream(
                methode, adresse, params=params, json=json_corps, headers=entetes
            ) as reponse:
                if reponse.is_redirect:
                    raise ErreurReseau(f"redirection non suivie ({reponse.status_code})")
                if not reponse.is_success:
                    raise ErreurReseau(f"réponse HTTP {reponse.status_code} de {hote}")
                morceaux, taille = [], 0
                for morceau in reponse.iter_bytes():
                    taille += len(morceau)
                    if taille > self._taille_max:
                        raise ErreurReseau(f"réponse trop volumineuse (> {self._taille_max} octets)")
                    morceaux.append(morceau)
        except httpx.HTTPError as erreur:
            # `from None` : l'exception d'origine pourrait contenir l'URL complète.
            raise ErreurReseau(f"échec de la requête vers {hote} ({type(erreur).__name__})") from None
        return b"".join(morceaux)

    def get_texte(self, url: str, params: dict[str, Any] | None = None) -> str:
        """Récupère une page HTML ou texte (décodée en UTF-8)."""
        contenu = self.requete("GET", url, params=params, entetes={"Accept": "text/html"})
        return contenu.decode("utf-8", errors="replace")

    def get_json(self, url: str, params: dict[str, Any] | None = None) -> Any:
        contenu = self.requete("GET", url, params=params)
        try:
            return json.loads(contenu)
        except (json.JSONDecodeError, UnicodeDecodeError):
            raise ErreurReseau("réponse non JSON") from None
