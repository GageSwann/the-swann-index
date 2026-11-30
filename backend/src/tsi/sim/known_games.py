"""Playoff games already scheduled or played, for playing out an official bracket (#157, #213).

Both brackets (sim/bracket.py, sim/fcs_playoff.py) apply them the same way: a finished game
keeps its winner in every simulated season, a scheduled one is played at its real site.
Team values are whatever indexes the caller's bracket uses.
"""

from dataclasses import dataclass

import numpy as np

Pair = tuple[int, int]  # two teams, lower index first


@dataclass(frozen=True)
class KnownGames:
    winners: dict[Pair, int]  # finished games: pair -> the winner
    sites: dict[Pair, tuple[int, bool]]  # scheduled or finished: pair -> (home, neutral)


def apply_known(
    host: np.ndarray, guest: np.ndarray, neutral: np.ndarray, known: KnownGames
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """The real site of scheduled pairings, and the winner of finished ones (-1: not
    decided). Looked up once per distinct pairing, not per simulated season."""
    lo, hi = np.minimum(host, guest), np.maximum(host, guest)
    pairs, inverse = np.unique(np.stack([lo, hi], axis=1), axis=0, return_inverse=True)
    inverse = inverse.reshape(-1)
    keys = [(int(a), int(b)) for a, b in pairs]
    site_home = np.array([known.sites.get(k, (-1, False))[0] for k in keys])[inverse]
    site_neutral = np.array([known.sites.get(k, (-1, False))[1] for k in keys])[inverse]
    decided = np.array([known.winners.get(k, -1) for k in keys])[inverse]
    scheduled = site_home >= 0
    new_host = np.where(scheduled, site_home, host)
    new_guest = np.where(scheduled & (site_home == guest), host, guest)
    return new_host, new_guest, np.where(scheduled, site_neutral, neutral), decided
