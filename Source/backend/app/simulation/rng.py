"""Deterministic seeded PRNG with SHA-256 domain-separated streams and fast SplitMix64 (v0.4)."""

from __future__ import annotations

import hashlib
import random
from typing import Sequence, TypeVar

T = TypeVar("T")

_MASK64 = (1 << 64) - 1
_INV_2_53 = 1.0 / float(1 << 53)


def normalize_seed(seed: str) -> str:
    """Normalize a user-provided seed into a canonical non-empty string."""
    cleaned = seed.strip()
    if not cleaned:
        raise ValueError("Seed must not be empty.")
    return cleaned


def derive_int_seed(master_seed: str, stream_name: str) -> int:
    """Derive a platform-independent 64-bit integer seed via SHA-256."""
    payload = f"{master_seed}::{stream_name}".encode("utf-8")
    digest = hashlib.sha256(payload).digest()
    return int.from_bytes(digest[:8], byteorder="big", signed=False)


class FastRNG:
    """
    Lightweight 64-bit SplitMix64 deterministic PRNG for hot simulation loops.
    Avoids Python's 624-word Mersenne Twister allocation while remaining 100% deterministic
    and platform-independent across save/load restarts.
    """

    __slots__ = ("_state",)

    def __init__(self, seed_int: int) -> None:
        self._state = seed_int & _MASK64

    @classmethod
    def from_stream(cls, master_seed: str, stream_name: str) -> "FastRNG":
        return cls(derive_int_seed(master_seed, stream_name))

    @classmethod
    def mix(cls, base_seed_int: int, a: int, b: int = 0) -> "FastRNG":
        """Ultra-fast deterministic sub-stream derivation without per-call SHA-256."""
        z = (base_seed_int ^ ((a * 0x9E3779B97F4A7C15) & _MASK64) ^ ((b * 0xBF58476D1CE4E5B9) & _MASK64)) & _MASK64
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & _MASK64
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & _MASK64
        return cls((z ^ (z >> 31)) & _MASK64)

    def next_u64(self) -> int:
        self._state = (self._state + 0x9E3779B97F4A7C15) & _MASK64
        z = self._state
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & _MASK64
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & _MASK64
        return (z ^ (z >> 31)) & _MASK64

    def random(self) -> float:
        return (self.next_u64() >> 11) * _INV_2_53

    def uniform(self, a: float, b: float) -> float:
        return a + (b - a) * self.random()

    def randint(self, a: int, b: int) -> int:
        span = b - a + 1
        return a + (self.next_u64() % span)

    def choice(self, seq: Sequence[T]) -> T:
        return seq[self.next_u64() % len(seq)]


class SeededRNG:
    """Deterministic pseudo-random generator backed by isolated named streams (preserved for v0.1-v0.3)."""

    def __init__(self, master_seed: str, stream_name: str = "root") -> None:
        self.master_seed = normalize_seed(master_seed)
        self.stream_name = stream_name
        self._seed_int = derive_int_seed(self.master_seed, stream_name)
        self._rng = random.Random(self._seed_int)

    def derive(self, stream_name: str) -> "SeededRNG":
        return SeededRNG(self.master_seed, stream_name=stream_name)

    def random(self) -> float:
        return self._rng.random()

    def uniform(self, a: float, b: float) -> float:
        return self._rng.uniform(a, b)

    def randint(self, a: int, b: int) -> int:
        return self._rng.randint(a, b)

    def shuffle(self, items: list[T]) -> None:
        self._rng.shuffle(items)

    def choice(self, seq: Sequence[T]) -> T:
        return self._rng.choice(seq)
