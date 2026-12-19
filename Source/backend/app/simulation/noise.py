"""Pure-Python deterministic 2D gradient noise and fractal Brownian motion."""

from __future__ import annotations

import math
from typing import Tuple

from app.simulation.rng import SeededRNG

# 8 unit-length 2D gradient directions for isotropic organic terrain
_GRADIENTS: Tuple[Tuple[float, float], ...] = (
    (1.0, 0.0),
    (-1.0, 0.0),
    (0.0, 1.0),
    (0.0, -1.0),
    (0.7071067811865476, 0.7071067811865476),
    (-0.7071067811865476, 0.7071067811865476),
    (0.7071067811865476, -0.7071067811865476),
    (-0.7071067811865476, -0.7071067811865476),
)


def _fade(t: float) -> float:
    """Quintic smoothstep curve: 6t^5 - 15t^4 + 10t^3."""
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def _lerp(a: float, b: float, t: float) -> float:
    return a + t * (b - a)


class Noise2D:
    """Deterministic 2D Perlin-style gradient noise seeded via SeededRNG."""

    def __init__(self, rng: SeededRNG) -> None:
        base = list(range(256))
        rng.shuffle(base)
        self._perm = base + base

    def noise(self, x: float, y: float) -> float:
        """Evaluate smooth 2D gradient noise approximately in [-1.0, 1.0]."""
        xi = math.floor(x)
        yi = math.floor(y)

        xf = x - xi
        yf = y - yi

        x0 = xi & 255
        y0 = yi & 255
        x1 = (x0 + 1) & 255
        y1 = (y0 + 1) & 255

        p = self._perm
        aa = p[p[x0] + y0] & 7
        ab = p[p[x0] + y1] & 7
        ba = p[p[x1] + y0] & 7
        bb = p[p[x1] + y1] & 7

        g_aa = _GRADIENTS[aa]
        g_ab = _GRADIENTS[ab]
        g_ba = _GRADIENTS[ba]
        g_bb = _GRADIENTS[bb]

        n_aa = g_aa[0] * xf + g_aa[1] * yf
        n_ba = g_ba[0] * (xf - 1.0) + g_ba[1] * yf
        n_ab = g_ab[0] * xf + g_ab[1] * (yf - 1.0)
        n_bb = g_bb[0] * (xf - 1.0) + g_bb[1] * (yf - 1.0)

        u = _fade(xf)
        v = _fade(yf)

        nx0 = _lerp(n_aa, n_ba, u)
        nx1 = _lerp(n_ab, n_bb, u)
        return _lerp(nx0, nx1, v)

    def fbm(
        self,
        x: float,
        y: float,
        octaves: int = 4,
        persistence: float = 0.5,
        lacunarity: float = 2.0,
    ) -> float:
        """Evaluate multi-octave fractal Brownian motion normalized to roughly [-1, 1]."""
        total = 0.0
        amplitude = 1.0
        frequency = 1.0
        max_amplitude = 0.0

        for _ in range(octaves):
            total += self.noise(x * frequency, y * frequency) * amplitude
            max_amplitude += amplitude
            amplitude *= persistence
            frequency *= lacunarity

        return total / max_amplitude if max_amplitude > 0.0 else 0.0
