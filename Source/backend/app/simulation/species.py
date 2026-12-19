"""Data-driven, extensible species registry for Project Prometheus v0.3."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional

from app.core.config import SPECIES_REGISTRY_PATH
from app.models.schemas import SpeciesConfig, WorldThemeType
from app.simulation.rng import SeededRNG


class SpeciesRegistry:
    """Loads, validates, and queries intelligent species definitions from JSON config."""

    def __init__(self, registry_path: Path = SPECIES_REGISTRY_PATH) -> None:
        self.registry_path = Path(registry_path)
        self._species: Dict[str, SpeciesConfig] = {}
        self._order: List[str] = []
        self._load()

    def _load(self) -> None:
        raw = json.loads(self.registry_path.read_text(encoding="utf-8"))
        entries = raw.get("species", [])
        if not entries:
            raise ValueError(f"Species registry at {self.registry_path} contains no species.")
        self._species.clear()
        self._order.clear()
        for entry in entries:
            cfg = SpeciesConfig(**entry)
            if cfg.id in self._species:
                raise ValueError(f"Duplicate species id in registry: {cfg.id}")
            self._species[cfg.id] = cfg
            self._order.append(cfg.id)

    def list_all(
        self, theme: Optional[WorldThemeType] = None, include_aquatic: bool = False
    ) -> List[SpeciesConfig]:
        if theme == "natural_civilization":
            return [self._species["human"]] if "human" in self._species else [self._species[self._order[0]]]
        return [
            self._species[sid]
            for sid in self._order
            if include_aquatic or not self._species[sid].optional_aquatic
        ]

    def ids(
        self, theme: Optional[WorldThemeType] = None, include_aquatic: bool = False
    ) -> List[str]:
        return [s.id for s in self.list_all(theme=theme, include_aquatic=include_aquatic)]

    def get(self, species_id: str) -> SpeciesConfig:
        if species_id not in self._species:
            raise KeyError(f"Unknown species id: '{species_id}'")
        return self._species[species_id]

    def generate_name(self, species_id: str, rng: SeededRNG) -> str:
        cfg = self.get(species_id)
        prefix = rng.choice(cfg.name_prefixes)
        suffix = rng.choice(cfg.name_suffixes)
        if rng.random() < 0.35 and cfg.name_middles:
            mid = rng.choice(cfg.name_middles)
            candidate = f"{prefix}{mid}{suffix}"
        else:
            candidate = f"{prefix}{suffix}"
        return candidate[0].upper() + candidate[1:]


_DEFAULT_REGISTRY: Optional[SpeciesRegistry] = None


def get_default_species_registry() -> SpeciesRegistry:
    global _DEFAULT_REGISTRY
    if _DEFAULT_REGISTRY is None:
        _DEFAULT_REGISTRY = SpeciesRegistry()
    return _DEFAULT_REGISTRY
