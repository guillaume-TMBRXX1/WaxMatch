"""Connexion depuis l'app installée sur l'écran d'accueil de l'iPhone.

Une app web installée n'ouvre pas la page de Spotify chez elle : iOS l'affiche dans une fenêtre à part,
qui ne partage pas toujours ses cookies avec l'app. Le cookie posé au retour de Spotify peut donc
rester dans cette fenêtre. Pour s'en passer, l'app tire un secret (« appairage ») et le passe à
/auth/login ; le retour de Spotify y rattache la session, et l'app la récupère avec /auth/claim.

Tout reste en mémoire et expire vite : un appairage ne sert qu'une fois, pendant 10 minutes.
"""

import time
from dataclasses import dataclass

PAIRING_TTL = 600  # secondes


@dataclass
class Pairing:
    state: str
    expires_at: float
    session_id: str | None = None


class PairingStore:
    def __init__(self, ttl: float = PAIRING_TTL) -> None:
        self.ttl = ttl
        self._by_pair: dict[str, Pairing] = {}

    def _purge(self) -> None:
        now = time.monotonic()
        for key in [k for k, p in self._by_pair.items() if p.expires_at < now]:
            del self._by_pair[key]

    def start(self, pair: str, state: str) -> None:
        self._purge()
        self._by_pair[pair] = Pairing(state=state, expires_at=time.monotonic() + self.ttl)

    def find_by_state(self, state: str) -> str | None:
        """Appairage qui attend ce `state` OAuth (une seule correspondance possible)."""
        self._purge()
        for pair, p in self._by_pair.items():
            if p.session_id is None and p.state == state:
                return pair
        return None

    def complete(self, pair: str, session_id: str) -> None:
        p = self._by_pair.get(pair)
        if p is not None:
            p.session_id = session_id

    def claim(self, pair: str) -> str | None:
        """Session ouverte pour cet appairage, une seule fois ; None tant que la connexion n'est pas finie."""
        self._purge()
        p = self._by_pair.get(pair)
        if p is None or p.session_id is None:
            return None
        del self._by_pair[pair]
        return p.session_id
