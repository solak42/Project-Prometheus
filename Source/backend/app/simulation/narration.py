"""100% Offline Deterministic Historical Chronicle Narrator for v0.9: Otherworld."""

from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, List, Optional, Tuple

from app.core.config import DAYS_PER_YEAR
from app.models.schemas import (
    ChronicleEntryData,
    ChronicleScopeType,
    ChronicleStyleType,
    CitizenData,
    DungeonData,
    HistoricalDiscoveryRecord,
    ItemInstance,
    ObserverInterventionData,
    PolityData,
    SettlementData,
    WorldEvent,
    WorldMetadata,
)
from app.simulation.bloodlines import FamilyState
from app.simulation.ollama_client import LocalOllamaClient
from app.simulation.rng import SeededRNG
from app.storage.database import utc_now_iso


def _tick_to_year(tick: int) -> int:
    return (max(0, int(tick)) // DAYS_PER_YEAR) + 1


class ChronicleNarrator:
    """
    Deterministic, 100% offline historical narrator.
    Builds an immutable fact sheet from actual recorded simulation state & events,
    hashes it (SHA-256) for verifiability, renders clean prose without any external service,
    and optionally invokes a strictly read-only local Ollama adapter when explicitly enabled.
    """

    def generate_chronicle(
        self,
        world: WorldMetadata,
        current_tick: int,
        scope: ChronicleScopeType,
        style: ChronicleStyleType,
        start_tick: Optional[int],
        end_tick: Optional[int],
        subject_id: Optional[str],
        use_ollama: bool,
        living_citizens: List[CitizenData],
        deceased_citizens: List[CitizenData],
        citizen_by_id: Dict[str, CitizenData],
        families: Dict[str, FamilyState],
        settlements: Dict[str, SettlementData],
        polities: Dict[str, PolityData],
        items: Dict[str, ItemInstance],
        discoveries: List[HistoricalDiscoveryRecord],
        dungeon: Optional[DungeonData],
        events: List[WorldEvent],
        interventions: List[ObserverInterventionData],
        ollama_client: Optional[LocalOllamaClient] = None,
        existing_count: int = 0,
    ) -> ChronicleEntryData:
        eff_end = max(0, int(end_tick if end_tick is not None else current_tick))
        if scope == "recent_decade":
            eff_start = max(0, eff_end - (10 * DAYS_PER_YEAR))
        else:
            eff_start = max(0, int(start_tick if start_tick is not None else 0))
        if eff_start > eff_end:
            eff_start, eff_end = eff_end, eff_start

        fact_sheet, title, subject_name, contains_interventions = self._build_fact_sheet(
            world=world,
            scope=scope,
            start_tick=eff_start,
            end_tick=eff_end,
            subject_id=subject_id,
            living_citizens=living_citizens,
            deceased_citizens=deceased_citizens,
            citizen_by_id=citizen_by_id,
            families=families,
            settlements=settlements,
            polities=polities,
            items=items,
            discoveries=discoveries,
            dungeon=dungeon,
            events=events,
            interventions=interventions,
        )

        fact_json = json.dumps(fact_sheet, sort_keys=True, ensure_ascii=False)
        fact_hash = hashlib.sha256(fact_json.encode("utf-8")).hexdigest()[:16]

        det_text = self._render_deterministic_prose(
            seed=world.seed,
            fact_hash=fact_hash,
            scope=scope,
            style=style,
            title=title,
            facts=fact_sheet,
        )

        narrative_text = det_text
        narrator_mode = "deterministic"
        model_name: Optional[str] = None
        if use_ollama and ollama_client is not None and ollama_client.enabled:
            narrative_text, narrator_mode, model_name = ollama_client.narrate_from_fact_sheet(
                title=title,
                style=style,
                fact_sheet_json=fact_json,
                deterministic_fallback=det_text,
            )

        entry_id = f"chr-{eff_end}-{existing_count + 1:04d}-{fact_hash[:6]}"
        return ChronicleEntryData(
            id=entry_id,
            world_id=world.id,
            scope=scope,
            style=style,
            narrator_mode=narrator_mode,  # type: ignore[arg-type]
            model_name=model_name,
            title=title,
            start_tick=eff_start,
            end_tick=eff_end,
            subject_id=subject_id,
            subject_name=subject_name,
            source_fact_hash=fact_hash,
            deterministic_text=det_text,
            narrative_text=narrative_text,
            contains_interventions=contains_interventions,
            created_at=utc_now_iso(),
        )

    def _build_fact_sheet(
        self,
        world: WorldMetadata,
        scope: ChronicleScopeType,
        start_tick: int,
        end_tick: int,
        subject_id: Optional[str],
        living_citizens: List[CitizenData],
        deceased_citizens: List[CitizenData],
        citizen_by_id: Dict[str, CitizenData],
        families: Dict[str, FamilyState],
        settlements: Dict[str, SettlementData],
        polities: Dict[str, PolityData],
        items: Dict[str, ItemInstance],
        discoveries: List[HistoricalDiscoveryRecord],
        dungeon: Optional[DungeonData],
        events: List[WorldEvent],
        interventions: List[ObserverInterventionData],
    ) -> Tuple[Dict[str, Any], str, Optional[str], bool]:
        all_citizens = living_citizens + deceased_citizens
        start_year = _tick_to_year(start_tick)
        end_year = _tick_to_year(end_tick)

        scoped_events = [
            e for e in events if start_tick <= e.tick <= end_tick
        ]
        organic_events = [
            {"tick": e.tick, "year": _tick_to_year(e.tick), "category": e.category, "message": e.message}
            for e in scoped_events
            if e.source_kind != "intervention" and e.category not in ("AUTOSAVE", "SNAPSHOT")
        ][:12]
        scoped_interventions = [
            {
                "tick": iv.tick,
                "year": _tick_to_year(iv.tick),
                "type": iv.intervention_type,
                "summary": iv.effect_summary,
            }
            for iv in interventions
            if start_tick <= iv.tick <= end_tick
        ]

        if scope == "citizen":
            c = citizen_by_id.get(subject_id or "")
            if c is None:
                raise ValueError(f"Citizen '{subject_id}' not found for biographical chronicle.")
            fam_surname = families[c.family_id].surname if (c.family_id and c.family_id in families) else None
            home_name = (
                settlements[c.home_settlement_id].name
                if (c.home_settlement_id and c.home_settlement_id in settlements)
                else "Nomadic"
            )
            owned_notable = [
                f"{it.name} ({it.rarity})"
                for it in items.values()
                if it.owner_id == c.id and it.rarity != "common"
            ][:5]
            c_intvs = [
                {"tick": iv.tick, "year": _tick_to_year(iv.tick), "type": iv.intervention_type, "summary": iv.effect_summary}
                for iv in interventions
                if iv.target_id == c.id
            ]
            children_count = sum(1 for x in all_citizens if x.mother_id == c.id or x.father_id == c.id)
            contains_intv = bool(c.observer_influenced or c_intvs)
            title = f"Biographical Chronicle: {c.name}"
            facts: Dict[str, Any] = {
                "world_name": world.name,
                "world_theme": world.world_theme,
                "scope": scope,
                "years": f"Year {start_year} to Year {end_year}",
                "citizen": {
                    "id": c.id,
                    "name": c.name,
                    "species": c.species_id,
                    "origin_kind": c.origin_kind,
                    "life_status": c.life_status,
                    "age_years": round(c.age_days / DAYS_PER_YEAR, 1),
                    "generation": c.progression.generation,
                    "level": c.level,
                    "class_designation": c.class_designation,
                    "occupation": c.occupation,
                    "home": home_name,
                    "family_surname": fam_surname,
                    "children_count": children_count,
                    "titles": list(c.progression.titles)[:8],
                    "unique_skills": list(c.progression.unique_skills)[:5],
                    "known_spells_count": len(c.known_spells),
                    "quests_completed": c.quests_completed,
                    "monsters_defeated": c.monsters_defeated,
                    "cause_of_death": c.cause_of_death,
                    "observer_influenced": c.observer_influenced,
                    "notable_items": owned_notable,
                    "milestones": [
                        {"tick": m.tick, "year": _tick_to_year(m.tick), "message": m.message}
                        for m in c.milestones[-10:]
                    ],
                },
                "interventions": c_intvs,
            }
            return facts, title, c.name, contains_intv

        if scope == "bloodline":
            fam = families.get(subject_id or "")
            if fam is None:
                raise ValueError(f"Family '{subject_id}' not found for bloodline chronicle.")
            members = [c for c in all_citizens if c.family_id == fam.id]
            living_m = [c for c in members if c.life_status == "alive"]
            dead_m = [c for c in members if c.life_status == "deceased"]
            max_gen = max((c.progression.generation for c in members), default=1)
            notable_m = sorted(
                members,
                key=lambda c: (c.level, len(c.progression.titles), c.quests_completed, c.id),
                reverse=True,
            )[:5]
            any_inf = any(c.observer_influenced for c in members)
            title = f"Bloodline Annals: House {fam.surname}"
            facts = {
                "world_name": world.name,
                "world_theme": world.world_theme,
                "scope": scope,
                "years": f"Year {_tick_to_year(fam.founded_tick)} to Year {end_year}",
                "bloodline": {
                    "family_id": fam.id,
                    "surname": fam.surname,
                    "founded_tick": fam.founded_tick,
                    "living_count": len(living_m),
                    "deceased_count": len(dead_m),
                    "max_generation": max_gen,
                    "treasury_copper": fam.treasury_copper,
                    "otherworlder_members": sum(1 for c in members if c.origin_kind != "native"),
                    "observer_influenced_members": sum(1 for c in members if c.observer_influenced),
                    "notable_members": [
                        {
                            "name": m.name,
                            "species": m.species_id,
                            "generation": m.progression.generation,
                            "level": m.level,
                            "class": m.class_designation,
                            "status": m.life_status,
                            "titles": list(m.progression.titles)[:3],
                        }
                        for m in notable_m
                    ],
                },
                "interventions": [
                    {
                        "tick": iv.tick,
                        "year": _tick_to_year(iv.tick),
                        "type": iv.intervention_type,
                        "summary": iv.effect_summary,
                    }
                    for iv in interventions
                    if any(m.id == iv.target_id for m in members)
                ],
            }
            return facts, title, f"House {fam.surname}", any_inf

        if scope == "settlement":
            sett = settlements.get(subject_id or "")
            if sett is None:
                raise ValueError(f"Settlement '{subject_id}' not found for settlement chronicle.")
            residents = [c for c in living_citizens if c.home_settlement_id == sett.id]
            leader = citizen_by_id.get(sett.leader_id or "")
            s_intvs = [
                {"tick": iv.tick, "year": _tick_to_year(iv.tick), "type": iv.intervention_type, "summary": iv.effect_summary}
                for iv in interventions
                if iv.target_id == sett.id
            ]
            title = f"Civic Record: {sett.name}"
            facts = {
                "world_name": world.name,
                "world_theme": world.world_theme,
                "scope": scope,
                "years": f"Year {_tick_to_year(sett.founded_tick)} to Year {end_year}",
                "settlement": {
                    "id": sett.id,
                    "name": sett.name,
                    "tier": sett.tier,
                    "status": sett.status,
                    "founded_year": _tick_to_year(sett.founded_tick),
                    "residents": len(residents),
                    "leader_name": leader.name if leader else None,
                    "treasury_copper": sett.treasury_copper,
                    "tech_count": len(sett.discovered_tech_ids),
                    "known_spells_count": len(sett.spell_archive),
                    "reserves": {
                        "food": sett.reserves.food,
                        "water": sett.reserves.water,
                        "timber": sett.reserves.timber,
                        "stone": sett.reserves.stone,
                    },
                },
                "organic_events": [e for e in organic_events if sett.name in e["message"]][:8],
                "interventions": s_intvs,
            }
            return facts, title, sett.name, bool(s_intvs)

        # Default: "era" or "recent_decade"
        active_setts = [s for s in settlements.values() if s.status != "abandoned"]
        ruin_setts = [s for s in settlements.values() if s.status == "abandoned"]
        largest_setts = sorted(active_setts, key=lambda s: (-s.resident_count, s.id))[:4]
        notable_souls = sorted(
            all_citizens,
            key=lambda c: (c.level, len(c.unique_skills_earned), len(c.progression.titles), c.quests_completed, c.id),
            reverse=True,
        )[:5]
        ow_all = [c for c in all_citizens if c.origin_kind != "native"]
        awakened_mages = sum(1 for c in living_citizens if c.magical_awakened)
        high_artifacts = [
            {"name": it.name, "rarity": it.rarity, "owner_id": it.owner_id}
            for it in items.values()
            if it.rarity in ("legendary", "mythic", "divine")
        ][:5]
        scoped_disc = [
            {"name": d.name, "kind": d.kind, "year": _tick_to_year(d.tick)}
            for d in discoveries
            if start_tick <= d.tick <= end_tick
        ][:8]
        lab_summary = None
        if dungeon is not None and dungeon.discovered:
            defeated_g = [f.guardian_name for f in dungeon.floors if f.guardian_defeated]
            lab_summary = {
                "name": dungeon.name,
                "deepest_floor_reached": dungeon.deepest_floor_reached,
                "deepest_floor_cleared": dungeon.deepest_floor_cleared,
                "total_expeditions": dungeon.total_expeditions,
                "guardians_defeated": defeated_g,
            }

        scope_label = "Decade Survey" if scope == "recent_decade" else "Era Chronicle"
        title = f"{world.name} — {scope_label} (Year {start_year}–{end_year})"
        facts = {
            "world_name": world.name,
            "world_theme": world.world_theme,
            "scope": scope,
            "start_year": start_year,
            "end_year": end_year,
            "living_citizens": len(living_citizens),
            "deceased_citizens": len(deceased_citizens),
            "families": len(families),
            "active_settlements": len(active_setts),
            "ruins": len(ruin_setts),
            "polities": len(polities),
            "awakened_mages": awakened_mages,
            "otherworlders_total": len(ow_all),
            "otherworlders_living": sum(1 for c in living_citizens if c.origin_kind != "native"),
            "largest_settlements": [
                {"name": s.name, "tier": s.tier, "residents": s.resident_count}
                for s in largest_setts
            ],
            "notable_souls": [
                {
                    "name": c.name,
                    "species": c.species_id,
                    "level": c.level,
                    "class": c.class_designation,
                    "origin": c.origin_kind,
                    "status": c.life_status,
                }
                for c in notable_souls
            ],
            "discoveries": scoped_disc,
            "high_artifacts": high_artifacts,
            "labyrinth": lab_summary,
            "organic_events": organic_events[:8],
            "interventions": scoped_interventions,
        }
        return facts, title, world.name, bool(scoped_interventions)

    def _render_deterministic_prose(
        self,
        seed: str,
        fact_hash: str,
        scope: ChronicleScopeType,
        style: ChronicleStyleType,
        title: str,
        facts: Dict[str, Any],
    ) -> str:
        rng = SeededRNG(seed, f"chronicle_narrator_{scope}_{fact_hash}")
        lines: List[str] = []

        if style == "archival_telemetry":
            lines.append(f"[ARCHIVE BRIEFING] {title} | Fact Digest: {fact_hash}")
        elif style == "biographical_dossier":
            lines.append(f"[PROMETHEUS DOSSIER] {title}")
        else:
            openings = [
                f"From the Observatory Archives of {facts.get('world_name', 'Prometheus')}:",
                f"Recorded in the Annals of {facts.get('world_name', 'Prometheus')}:",
                f"Preserved by the Prometheus Telemetry Chronicle:",
            ]
            lines.append(rng.choice(openings))

        # Body by scope
        if scope == "citizen":
            c = facts["citizen"]
            origin_phrase = {
                "native": "a native-born soul",
                "summoned": "a Summoned Otherworlder drawn across the Veil",
                "reincarnated": "a Reincarnated soul bearing fragmented memories",
                "transmigrated": "a Transmigrated traveler who crossed the Veil",
            }.get(c["origin_kind"], "an inhabitant")
            status_phrase = (
                f"currently living at age {c['age_years']} years"
                if c["life_status"] == "alive"
                else f"who passed at age {c['age_years']} years ({c.get('cause_of_death') or 'natural causes'})"
            )
            lines.append(
                f"[ORGANIC HISTORY] {c['name']} ({c['species'].title()}, Gen {c['generation']}) is recorded as {origin_phrase}, "
                f"{status_phrase}. Attaining Level {c['level']} as a {c['class_designation']} ({c['occupation']}), "
                f"their primary hearth was {c['home']}"
                + (f" of House {c['family_surname']}." if c.get("family_surname") else ".")
            )
            ach_bits: List[str] = []
            if c["titles"]:
                ach_bits.append(f"earned titles including {', '.join(c['titles'][:4])}")
            if c["unique_skills"]:
                ach_bits.append(f"awakened unique abilities ({', '.join(c['unique_skills'][:3])})")
            if c["quests_completed"] > 0 or c["monsters_defeated"] > 0:
                ach_bits.append(
                    f"completed {c['quests_completed']} quests and overcame {c['monsters_defeated']} foes"
                )
            if c["known_spells_count"] > 0:
                ach_bits.append(f"mastered {c['known_spells_count']} recorded spells")
            if c["children_count"] > 0:
                ach_bits.append(f"left {c['children_count']} direct children")
            if ach_bits:
                lines.append("Recorded deeds: " + "; ".join(ach_bits) + ".")
            if c["milestones"]:
                top_m = "; ".join(f"Y{m['year']} {m['message']}" for m in c["milestones"][-4:])
                lines.append(f"Key life milestones: {top_m}.")

        elif scope == "bloodline":
            b = facts["bloodline"]
            lines.append(
                f"[ORGANIC HISTORY] House {b['surname']} was established in Year {_tick_to_year(b['founded_tick'])} "
                f"and spans {b['max_generation']} generation(s), counting {b['living_count']} living and "
                f"{b['deceased_count']} departed kin with {b['treasury_copper']} copper in household treasury."
            )
            if b["otherworlder_members"] > 0:
                lines.append(
                    f"The lineage carries {b['otherworlder_members']} soul(s) originating beyond the Veil."
                )
            if b["notable_members"]:
                m_str = ", ".join(
                    f"{m['name']} (Gen {m['generation']}, Lv.{m['level']} {m['class']}, {m['status']})"
                    for m in b["notable_members"][:4]
                )
                lines.append(f"Prominent bloodline figures: {m_str}.")

        elif scope == "settlement":
            s = facts["settlement"]
            leader_str = f" under the stewardship of {s['leader_name']}" if s.get("leader_name") else ""
            lines.append(
                f"[ORGANIC HISTORY] {s['name']}, a {s['tier']} ({s['status']}) founded in Year {s['founded_year']}, "
                f"shelters {s['residents']} living residents{leader_str}. Civic stores hold "
                f"{s['reserves']['food']} food, {s['reserves']['water']} water, and {s['treasury_copper']} copper, "
                f"with {s['tech_count']} preserved technologies and {s['known_spells_count']} recorded spells."
            )
            if facts.get("organic_events"):
                ev_str = "; ".join(f"Y{e['year']}: {e['message']}" for e in facts["organic_events"][:4])
                lines.append(f"Notable local annals: {ev_str}.")

        else:
            theme_desc = (
                "High Fantasy–Isekai realm"
                if facts.get("world_theme") == "high_fantasy_isekai"
                else "Natural Civilization world"
            )
            lines.append(
                f"[ORGANIC HISTORY] Between Year {facts['start_year']} and Year {facts['end_year']}, "
                f"the {theme_desc} of {facts['world_name']} sustained {facts['living_citizens']} living souls "
                f"({facts['deceased_citizens']} recorded in memorial archives) across {facts['families']} lineages, "
                f"{facts['active_settlements']} active settlements ({facts['ruins']} ruins), and {facts['polities']} polities."
            )
            if facts["largest_settlements"]:
                s_str = ", ".join(
                    f"{s['name']} ({s['tier']}, {s['residents']} souls)"
                    for s in facts["largest_settlements"]
                )
                lines.append(f"Principal population centers: {s_str}.")
            if facts.get("world_theme") == "high_fantasy_isekai":
                arc_parts = [f"{facts['awakened_mages']} living awakened mages"]
                if facts["otherworlders_total"] > 0:
                    arc_parts.append(
                        f"{facts['otherworlders_total']} recorded Otherworlders ({facts['otherworlders_living']} living)"
                    )
                if facts.get("labyrinth"):
                    lab = facts["labyrinth"]
                    g_note = (
                        f"; guardians felled: {', '.join(lab['guardians_defeated'])}"
                        if lab["guardians_defeated"]
                        else ""
                    )
                    arc_parts.append(
                        f"{lab['name']} explored to Floor {lab['deepest_floor_reached']} "
                        f"({lab['total_expeditions']} expeditions{g_note})"
                    )
                lines.append("Arcana & Frontier status: " + "; ".join(arc_parts) + ".")
            if facts["notable_souls"]:
                n_str = ", ".join(
                    f"{n['name']} (Lv.{n['level']} {n['class']})"
                    for n in facts["notable_souls"][:4]
                )
                lines.append(f"Notable figures of the record: {n_str}.")
            if facts["discoveries"]:
                d_str = ", ".join(f"{d['name']} (Y{d['year']})" for d in facts["discoveries"][:5])
                lines.append(f"Recorded discoveries in period: {d_str}.")
            if facts.get("organic_events"):
                tp = [
                    e
                    for e in facts["organic_events"]
                    if e.get("category") in ("CONFLICT", "DIPLOMACY", "ROAD", "POLITY", "SETTLEMENT", "DISASTER")
                ][:5]
                if tp:
                    tp_str = "; ".join(f"Y{e['year']} [{e['category']}] {e['message']}" for e in tp)
                    lines.append(f"Major turning points & consequences: {tp_str}.")

        # Explicit separation of Observer Interventions
        intvs = facts.get("interventions") or []
        if intvs:
            iv_lines = "; ".join(f"Y{iv.get('year', '?')}: {iv['summary']}" for iv in intvs[:5])
            lines.append(
                f"[OBSERVER INTERVENTIONS — SEPARATE FROM ORGANIC HISTORY] "
                f"{len(intvs)} audited intervention(s) occurred in this scope: {iv_lines}."
            )
        else:
            lines.append(
                "[INTEGRITY STAMP] Pure organic record — zero Observer Interventions recorded in this scope."
            )

        return "\n\n".join(lines)
