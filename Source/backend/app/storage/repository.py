"""SQLite repository for worlds, tiles, citizens, bloodlines, progression, economy, arcana & legends (v0.8)."""

from __future__ import annotations

import json
import uuid
from typing import Dict, Iterable, List, Optional, Set, Tuple

from app.core.config import (
    DEFAULT_AUTOSAVE_INTERVAL,
    DEFAULT_NEW_WORLD_THEME,
    MAX_STORED_COMBAT_RECORDS,
    MAX_STORED_MARKET_TRANSACTIONS,
    MAX_STORED_NOTIFICATIONS,
)
from app.models.schemas import (
    ArmyData,
    GoalData,
    RivalryData,
    ActiveSpellBuff,
    AdventurerPartyData,
    BuildingData,
    CaravanData,
    ChronicleEntryData,
    CitizenAptitudes,
    CitizenAttributes,
    CitizenData,
    CitizenMemoryEntry,
    CitizenNeeds,
    CitizenPersonalEvent,
    CitizenProgression,
    CitizenSpellEntry,
    CitizenTraits,
    CitizenTransactionEntry,
    ClassHistoryEntry,
    ClimateHistoryPoint,
    ClimateTelemetry,
    CombatRecordData,
    DiplomaticRelationData,
    DungeonData,
    DungeonFloorData,
    DungeonRoomData,
    ExpeditionRecordData,
    FactionConflictData,
    FarmPlotData,
    GuildData,
    GuildMemberView,
    HallOfLegendsEntryData,
    HistoricalDiscoveryRecord,
    ItemInstance,
    ItemProvenanceEntry,
    LeadershipHistoryEntry,
    MagitechDeviceData,
    MarketTransactionData,
    MonsterEntityData,
    NotificationCategoryType,
    ObserverInterventionData,
    PolityData,
    PopulationHistoryPoint,
    QuestData,
    RENEWABLE_RESOURCE_TYPES,
    ResearchProjectData,
    RoadSegmentData,
    SanctuaryWardData,
    SeasonType,
    SettlementData,
    SettlementHistoryEntry,
    SettlementKnowledgeEntry,
    SettlementManagement,
    SettlementReserves,
    SettlementTechRecord,
    SkillEntry,
    SystemNotification,
    TileData,
    TitleRecord,
    TradeRouteData,
    UnclaimedEstateData,
    UniqueSkillRecord,
    WildlifeEntityData,
    WorldDisasterData,
    WorldEvent,
    WorldMetadata,
    WorldSummary,
    WorldThemeType,
)
from app.simulation.bloodlines import FamilyState, MentorshipState, RelationshipState
from app.simulation.progression import ProgressionSystem, RANK_INDEX
from app.simulation.world_gen import GeneratedWorld
from app.storage.database import Database, utc_now_iso


_CITIZEN_UPSERT_SQL = """
INSERT OR REPLACE INTO citizens (
    world_id, id, name, species_id, biological_sex, age_days, life_stage,
    x, y, health, max_health, mana, max_mana, stamina, max_stamina,
    level, experience, experience_to_next, class_designation, occupation,
    life_status, cause_of_death, death_tick, current_action, decision_reason,
    family_id, mother_id, father_id, partner_id,
    pregnancy_ticks_remaining, pregnancy_partner_id, reproduction_cooldown,
    visited_sectors_count,
    home_settlement_id, home_x, home_y, nomadic_preference, guild_id,
    copper_balance, equipped_json, inheritance_settled,
    lifetime_earnings, lifetime_spent, last_salve_tick, recent_transactions_json,
    magical_awakened, awakening_tick, primary_discipline, awakening_reason,
    mana_fatigue, spells_cast_count, healing_acts_count, harvests_count,
    tech_breakthroughs_count, spell_cooldowns_json, active_buffs_json,
    adventurer_rank, adventurer_reputation, adventurer_retired, party_id,
    injury_severity, injury_ticks, combat_victories, combat_retreats,
    monsters_defeated, quests_completed, dungeons_explored,
    origin_kind, otherworld_background_id, otherworld_arrival_tick,
    otherworld_memories_json, otherworld_trait_id, observer_influenced,
    attributes_json, aptitudes_json, traits_json, needs_json, inventory_json,
    memory_json, recent_positions_json, stuck_ticks, progression_json,
    class_history_json, milestones_json, recent_events_json
) VALUES (
    ?, ?, ?, ?, ?, ?, ?,
    ?, ?, ?, ?, ?, ?, ?, ?,
    ?, ?, ?, ?, ?,
    ?, ?, ?, ?, ?,
    ?, ?, ?, ?,
    ?, ?, ?,
    ?,
    ?, ?, ?, ?, ?,
    ?, ?, ?,
    ?, ?, ?, ?,
    ?, ?, ?, ?,
    ?, ?, ?, ?,
    ?, ?, ?,
    ?, ?, ?, ?,
    ?, ?, ?, ?,
    ?, ?, ?,
    ?, ?, ?,
    ?, ?, ?,
    ?, ?, ?, ?, ?,
    ?, ?, ?, ?,
    ?, ?, ?
);
"""


class WorldRepository:
    """Transactional persistence interface backed by local SQLite with dirty-only incremental saves."""

    def __init__(self, db: Database) -> None:
        self._db = db

    @staticmethod
    def _row_to_metadata(row) -> WorldMetadata:
        summary_data = json.loads(row["summary_json"])
        keys = row.keys()
        return WorldMetadata(
            id=row["id"],
            name=row["name"],
            seed=row["seed"],
            width=row["width"],
            height=row["height"],
            current_tick=row["current_tick"],
            world_hash=row["world_hash"],
            simulation_hash=row["simulation_hash"] if "simulation_hash" in keys else "",
            world_theme=row["world_theme"] if "world_theme" in keys else "natural_civilization",
            awakened=bool(row["awakened"]) if "awakened" in keys else False,
            awakening_tick=row["awakening_tick"] if "awakening_tick" in keys else None,
            ecosystems_initialized=(
                bool(row["ecosystems_initialized"]) if "ecosystems_initialized" in keys else False
            ),
            labyrinth_discovered=(
                bool(row["labyrinth_discovered"]) if "labyrinth_discovered" in keys else False
            ),
            labyrinth_x=row["labyrinth_x"] if "labyrinth_x" in keys else None,
            labyrinth_y=row["labyrinth_y"] if "labyrinth_y" in keys else None,
            otherworld_enabled=(
                bool(row["otherworld_enabled"]) if "otherworld_enabled" in keys else False
            ),
            observer_mode=(
                row["observer_mode"]
                if ("observer_mode" in keys and row["observer_mode"])
                else "observe_only"
            ),
            intervention_count=(
                int(row["intervention_count"])
                if ("intervention_count" in keys and row["intervention_count"] is not None)
                else 0
            ),
            summary=WorldSummary(**summary_data),
            autosave_interval=(
                row["autosave_interval"] if "autosave_interval" in keys else DEFAULT_AUTOSAVE_INTERVAL
            ),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    @staticmethod
    def _row_to_citizen(
        row,
        skills_by_cid: Optional[Dict[str, List[SkillEntry]]] = None,
        titles_by_cid: Optional[Dict[str, List[TitleRecord]]] = None,
        spells_by_cid: Optional[Dict[str, List[CitizenSpellEntry]]] = None,
        unique_by_cid: Optional[Dict[str, List[UniqueSkillRecord]]] = None,
    ) -> CitizenData:
        keys = row.keys()
        cid = row["id"]
        class_hist_raw = json.loads(row["class_history_json"]) if "class_history_json" in keys else []
        milestones_raw = json.loads(row["milestones_json"]) if "milestones_json" in keys else []
        return CitizenData(
            id=cid,
            world_id=row["world_id"],
            name=row["name"],
            species_id=row["species_id"],
            biological_sex=row["biological_sex"],
            age_days=row["age_days"],
            life_stage=row["life_stage"] if "life_stage" in keys and row["life_stage"] else "adulthood",
            x=row["x"],
            y=row["y"],
            health=row["health"],
            max_health=row["max_health"],
            mana=row["mana"],
            max_mana=row["max_mana"],
            stamina=row["stamina"],
            max_stamina=row["max_stamina"],
            level=row["level"],
            experience=row["experience"],
            experience_to_next=row["experience_to_next"],
            class_designation=row["class_designation"],
            occupation=row["occupation"],
            life_status=row["life_status"],
            cause_of_death=row["cause_of_death"],
            death_tick=row["death_tick"],
            current_action=row["current_action"],
            decision_reason=row["decision_reason"],
            family_id=row["family_id"] if "family_id" in keys else None,
            mother_id=row["mother_id"] if "mother_id" in keys else None,
            father_id=row["father_id"] if "father_id" in keys else None,
            partner_id=row["partner_id"] if "partner_id" in keys else None,
            pregnancy_ticks_remaining=(
                row["pregnancy_ticks_remaining"] if "pregnancy_ticks_remaining" in keys else 0
            ),
            pregnancy_partner_id=(
                row["pregnancy_partner_id"] if "pregnancy_partner_id" in keys else None
            ),
            reproduction_cooldown=(
                row["reproduction_cooldown"] if "reproduction_cooldown" in keys else 0
            ),
            visited_sectors_count=(
                row["visited_sectors_count"] if "visited_sectors_count" in keys else 1
            ),
            home_settlement_id=row["home_settlement_id"] if "home_settlement_id" in keys else None,
            home_x=row["home_x"] if "home_x" in keys else None,
            home_y=row["home_y"] if "home_y" in keys else None,
            nomadic_preference=(
                float(row["nomadic_preference"])
                if "nomadic_preference" in keys and row["nomadic_preference"] is not None
                else 0.35
            ),
            guild_id=row["guild_id"] if "guild_id" in keys else None,
            copper_balance=int(row["copper_balance"]) if "copper_balance" in keys and row["copper_balance"] is not None else 0,
            equipped_items=(
                {
                    "tool": None,
                    "clothing": None,
                    "boots": None,
                    "accessory": None,
                    "weapon": None,
                    "shield": None,
                    "armor": None,
                    **json.loads(row["equipped_json"]),
                }
                if "equipped_json" in keys and row["equipped_json"]
                else {
                    "tool": None,
                    "clothing": None,
                    "boots": None,
                    "accessory": None,
                    "weapon": None,
                    "shield": None,
                    "armor": None,
                }
            ),
            inheritance_settled=bool(row["inheritance_settled"]) if "inheritance_settled" in keys else False,
            lifetime_earnings=int(row["lifetime_earnings"]) if "lifetime_earnings" in keys and row["lifetime_earnings"] is not None else 0,
            lifetime_spent=int(row["lifetime_spent"]) if "lifetime_spent" in keys and row["lifetime_spent"] is not None else 0,
            last_salve_tick=int(row["last_salve_tick"]) if "last_salve_tick" in keys and row["last_salve_tick"] is not None else -100,
            recent_transactions=(
                [CitizenTransactionEntry(**tx) for tx in json.loads(row["recent_transactions_json"])]
                if "recent_transactions_json" in keys and row["recent_transactions_json"]
                else []
            ),
            magical_awakened=bool(row["magical_awakened"]) if "magical_awakened" in keys else False,
            awakening_tick=row["awakening_tick"] if "awakening_tick" in keys else None,
            primary_discipline=row["primary_discipline"] if "primary_discipline" in keys else None,
            awakening_reason=row["awakening_reason"] if "awakening_reason" in keys else None,
            mana_fatigue=float(row["mana_fatigue"]) if "mana_fatigue" in keys and row["mana_fatigue"] is not None else 0.0,
            spells_cast_count=int(row["spells_cast_count"]) if "spells_cast_count" in keys and row["spells_cast_count"] is not None else 0,
            healing_acts_count=int(row["healing_acts_count"]) if "healing_acts_count" in keys and row["healing_acts_count"] is not None else 0,
            harvests_count=int(row["harvests_count"]) if "harvests_count" in keys and row["harvests_count"] is not None else 0,
            tech_breakthroughs_count=int(row["tech_breakthroughs_count"]) if "tech_breakthroughs_count" in keys and row["tech_breakthroughs_count"] is not None else 0,
            spell_cooldowns=(
                json.loads(row["spell_cooldowns_json"])
                if "spell_cooldowns_json" in keys and row["spell_cooldowns_json"]
                else {}
            ),
            active_buffs=(
                [ActiveSpellBuff(**b) for b in json.loads(row["active_buffs_json"])]
                if "active_buffs_json" in keys and row["active_buffs_json"]
                else []
            ),
            known_spells=spells_by_cid.get(cid, []) if spells_by_cid is not None else [],
            unique_skills_earned=unique_by_cid.get(cid, []) if unique_by_cid is not None else [],
            adventurer_rank=row["adventurer_rank"] if "adventurer_rank" in keys else None,
            adventurer_reputation=(
                float(row["adventurer_reputation"])
                if "adventurer_reputation" in keys and row["adventurer_reputation"] is not None
                else 0.0
            ),
            adventurer_retired=bool(row["adventurer_retired"]) if "adventurer_retired" in keys else False,
            party_id=row["party_id"] if "party_id" in keys else None,
            injury_severity=(
                float(row["injury_severity"])
                if "injury_severity" in keys and row["injury_severity"] is not None
                else 0.0
            ),
            injury_ticks=int(row["injury_ticks"]) if "injury_ticks" in keys and row["injury_ticks"] is not None else 0,
            combat_victories=int(row["combat_victories"]) if "combat_victories" in keys and row["combat_victories"] is not None else 0,
            combat_retreats=int(row["combat_retreats"]) if "combat_retreats" in keys and row["combat_retreats"] is not None else 0,
            monsters_defeated=int(row["monsters_defeated"]) if "monsters_defeated" in keys and row["monsters_defeated"] is not None else 0,
            quests_completed=int(row["quests_completed"]) if "quests_completed" in keys and row["quests_completed"] is not None else 0,
            dungeons_explored=int(row["dungeons_explored"]) if "dungeons_explored" in keys and row["dungeons_explored"] is not None else 0,
            origin_kind=(
                row["origin_kind"]
                if ("origin_kind" in keys and row["origin_kind"])
                else "native"
            ),
            otherworld_background_id=(
                row["otherworld_background_id"] if "otherworld_background_id" in keys else None
            ),
            otherworld_arrival_tick=(
                row["otherworld_arrival_tick"] if "otherworld_arrival_tick" in keys else None
            ),
            otherworld_memories=(
                json.loads(row["otherworld_memories_json"])
                if ("otherworld_memories_json" in keys and row["otherworld_memories_json"])
                else []
            ),
            otherworld_trait_id=(
                row["otherworld_trait_id"] if "otherworld_trait_id" in keys else None
            ),
            observer_influenced=(
                bool(row["observer_influenced"]) if "observer_influenced" in keys else False
            ),
            attributes=CitizenAttributes(**json.loads(row["attributes_json"])),
            aptitudes=CitizenAptitudes(**json.loads(row["aptitudes_json"])),
            traits=CitizenTraits(**json.loads(row["traits_json"])),
            needs=CitizenNeeds(**json.loads(row["needs_json"])),
            inventory=json.loads(row["inventory_json"]),
            memory=[CitizenMemoryEntry(**m) for m in json.loads(row["memory_json"])],
            recent_positions=json.loads(row["recent_positions_json"]),
            stuck_ticks=row["stuck_ticks"],
            progression=CitizenProgression(**json.loads(row["progression_json"])),
            skills=skills_by_cid.get(cid, []) if skills_by_cid is not None else [],
            titles_earned=titles_by_cid.get(cid, []) if titles_by_cid is not None else [],
            class_history=[ClassHistoryEntry(**ch) for ch in class_hist_raw],
            milestones=[CitizenPersonalEvent(**ms) for ms in milestones_raw],
            recent_events=[CitizenPersonalEvent(**e) for e in json.loads(row["recent_events_json"])],
        )

    @staticmethod
    def _citizen_to_tuple(world_id: str, c: CitizenData) -> tuple:
        return (
            world_id,
            c.id,
            c.name,
            c.species_id,
            c.biological_sex,
            c.age_days,
            c.life_stage,
            c.x,
            c.y,
            c.health,
            c.max_health,
            c.mana,
            c.max_mana,
            c.stamina,
            c.max_stamina,
            c.level,
            c.experience,
            c.experience_to_next,
            c.class_designation,
            c.occupation,
            c.life_status,
            c.cause_of_death,
            c.death_tick,
            c.current_action,
            c.decision_reason,
            c.family_id,
            c.mother_id,
            c.father_id,
            c.partner_id,
            c.pregnancy_ticks_remaining,
            c.pregnancy_partner_id,
            c.reproduction_cooldown,
            c.visited_sectors_count,
            c.home_settlement_id,
            c.home_x,
            c.home_y,
            c.nomadic_preference,
            c.guild_id,
            c.copper_balance,
            json.dumps(c.equipped_items),
            1 if c.inheritance_settled else 0,
            c.lifetime_earnings,
            c.lifetime_spent,
            c.last_salve_tick,
            json.dumps([tx.model_dump() for tx in c.recent_transactions]),
            1 if c.magical_awakened else 0,
            c.awakening_tick,
            c.primary_discipline,
            c.awakening_reason,
            c.mana_fatigue,
            c.spells_cast_count,
            c.healing_acts_count,
            c.harvests_count,
            c.tech_breakthroughs_count,
            json.dumps(c.spell_cooldowns),
            json.dumps([b.model_dump() for b in c.active_buffs]),
            c.adventurer_rank,
            c.adventurer_reputation,
            1 if c.adventurer_retired else 0,
            c.party_id,
            c.injury_severity,
            c.injury_ticks,
            c.combat_victories,
            c.combat_retreats,
            c.monsters_defeated,
            c.quests_completed,
            c.dungeons_explored,
            c.origin_kind,
            c.otherworld_background_id,
            c.otherworld_arrival_tick,
            json.dumps(c.otherworld_memories),
            c.otherworld_trait_id,
            1 if c.observer_influenced else 0,
            c.attributes.model_dump_json(),
            c.aptitudes.model_dump_json(),
            c.traits.model_dump_json(),
            c.needs.model_dump_json(),
            json.dumps(c.inventory),
            json.dumps([m.model_dump() for m in c.memory]),
            json.dumps(c.recent_positions),
            c.stuck_ticks,
            c.progression.model_dump_json(),
            json.dumps([ch.model_dump() for ch in c.class_history]),
            json.dumps([ms.model_dump() for ms in c.milestones]),
            json.dumps([e.model_dump() for e in c.recent_events]),
        )

    @staticmethod
    def _upsert_citizen_children_tables(
        conn, world_id: str, citizens: Iterable[CitizenData]
    ) -> None:
        skill_rows = []
        title_rows = []
        spell_rows = []
        uniq_rows = []
        for c in citizens:
            for s in c.skills:
                hist_rank = s.historical_highest_rank or s.rank
                skill_rows.append((world_id, c.id, s.skill_id, s.xp, s.rank, hist_rank, s.acquired_tick))
            for t in c.titles_earned:
                title_rows.append((world_id, c.id, t.title_id, t.name, t.reason, t.earned_tick))
            for sp in c.known_spells:
                spell_rows.append(
                    (
                        world_id,
                        c.id,
                        sp.spell_id,
                        sp.name,
                        sp.discipline,
                        sp.complexity_tier,
                        sp.mastery_xp,
                        sp.mastery_rank,
                        sp.times_cast,
                        sp.learned_tick,
                        sp.source,
                    )
                )
            for u in c.unique_skills_earned:
                uniq_rows.append(
                    (
                        world_id,
                        c.id,
                        u.skill_id,
                        u.name,
                        u.category,
                        u.bonus_key,
                        u.bonus_value,
                        u.earned_tick,
                        u.reason,
                    )
                )
        if skill_rows:
            conn.executemany(
                """
                INSERT OR REPLACE INTO citizen_skills (
                    world_id, citizen_id, skill_id, xp, rank, historical_highest_rank, acquired_tick
                ) VALUES (?, ?, ?, ?, ?, ?, ?);
                """,
                skill_rows,
            )
        if title_rows:
            conn.executemany(
                """
                INSERT OR REPLACE INTO citizen_titles (
                    world_id, citizen_id, title_id, title_name, reason, earned_tick
                ) VALUES (?, ?, ?, ?, ?, ?);
                """,
                title_rows,
            )
        if spell_rows:
            conn.executemany(
                """
                INSERT OR REPLACE INTO citizen_spells (
                    world_id, citizen_id, spell_id, name, discipline, complexity_tier,
                    mastery_xp, mastery_rank, times_cast, learned_tick, source
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                spell_rows,
            )
        if uniq_rows:
            conn.executemany(
                """
                INSERT OR REPLACE INTO citizen_unique_skills (
                    world_id, citizen_id, skill_id, name, category,
                    bonus_key, bonus_value, earned_tick, reason
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                uniq_rows,
            )

    def create_world(
        self,
        name: str,
        generated: GeneratedWorld,
        autosave_interval: int = DEFAULT_AUTOSAVE_INTERVAL,
        world_theme: WorldThemeType = DEFAULT_NEW_WORLD_THEME,
        simulation_hash: str = "",
        otherworld_enabled: Optional[bool] = None,
    ) -> Tuple[WorldMetadata, List[WorldEvent]]:
        world_id = str(uuid.uuid4())
        now = utc_now_iso()
        summary_json = generated.summary.model_dump_json()
        eff_otherworld = (
            False
            if world_theme != "high_fantasy_isekai"
            else (True if otherworld_enabled is None else bool(otherworld_enabled))
        )

        with self._db.lock:
            conn = self._db.connect()
            try:
                with conn:
                    conn.execute(
                        """
                        INSERT INTO worlds (
                            id, name, seed, width, height, current_tick,
                            world_hash, simulation_hash, world_theme, awakened, awakening_tick,
                            otherworld_enabled, observer_mode, intervention_count,
                            summary_json, autosave_interval, last_autosave_tick,
                            created_at, updated_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                        """,
                        (
                            world_id,
                            name.strip(),
                            generated.seed,
                            generated.width,
                            generated.height,
                            0,
                            generated.world_hash,
                            simulation_hash,
                            world_theme,
                            0,
                            None,
                            1 if eff_otherworld else 0,
                            "observe_only",
                            0,
                            summary_json,
                            autosave_interval,
                            0,
                            now,
                            now,
                        ),
                    )
                    conn.executemany(
                        """
                        INSERT INTO tiles (
                            world_id, x, y, biome, elevation, moisture, temperature,
                            base_moisture, base_temperature, aridity, fertility,
                            seasonal_condition, mana_concentration, mana_reserve, max_mana_reserve,
                            water_kind, freshwater_amount, max_freshwater_amount,
                            resource_type, resource_amount, max_resource_amount
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                        """,
                        [
                            (
                                world_id,
                                t.x,
                                t.y,
                                t.biome,
                                t.elevation,
                                t.moisture,
                                t.temperature,
                                t.base_moisture if t.base_moisture is not None else t.moisture,
                                t.base_temperature if t.base_temperature is not None else t.temperature,
                                t.aridity,
                                t.fertility,
                                t.seasonal_condition,
                                t.mana_concentration,
                                t.mana_reserve if t.mana_reserve is not None else round(20.0 + t.mana_concentration * 80.0, 1),
                                t.max_mana_reserve if t.max_mana_reserve is not None else round(20.0 + t.mana_concentration * 80.0, 1),
                                t.water_kind,
                                t.freshwater_amount,
                                t.max_freshwater_amount,
                                t.resource_type,
                                t.resource_amount,
                                t.max_resource_amount if t.max_resource_amount is not None else t.resource_amount,
                            )
                            for t in generated.tiles
                        ],
                    )
                    theme_label = (
                        "High Fantasy-Isekai"
                        if world_theme == "high_fantasy_isekai"
                        else "Natural Civilization"
                    )
                    conn.execute(
                        """
                        INSERT INTO world_events (world_id, tick, category, message, created_at)
                        VALUES (?, ?, ?, ?, ?);
                        """,
                        (
                            world_id,
                            0,
                            "GENESIS",
                            (
                                f"Planetary substrate initialized ({generated.width}x{generated.height}, "
                                f"{theme_label}) with seed '{generated.seed}' [hash:{generated.world_hash[:12]}]."
                            ),
                            now,
                        ),
                    )
            finally:
                conn.close()

        metadata = WorldMetadata(
            id=world_id,
            name=name.strip(),
            seed=generated.seed,
            width=generated.width,
            height=generated.height,
            current_tick=0,
            world_hash=generated.world_hash,
            simulation_hash=simulation_hash,
            world_theme=world_theme,
            awakened=False,
            awakening_tick=None,
            otherworld_enabled=eff_otherworld,
            observer_mode="observe_only",
            intervention_count=0,
            summary=generated.summary,
            autosave_interval=autosave_interval,
            created_at=now,
            updated_at=now,
        )
        events = self.get_events(world_id)
        return metadata, events

    def list_worlds(self) -> List[WorldMetadata]:
        with self._db.lock:
            conn = self._db.connect()
            try:
                rows = conn.execute(
                    "SELECT * FROM worlds ORDER BY updated_at DESC, created_at DESC;"
                ).fetchall()
                return [self._row_to_metadata(r) for r in rows]
            finally:
                conn.close()

    def get_world(
        self, world_id: str
    ) -> Optional[Tuple[WorldMetadata, List[TileData], List[WorldEvent]]]:
        with self._db.lock:
            conn = self._db.connect()
            try:
                world_row = conn.execute(
                    "SELECT * FROM worlds WHERE id = ?;", (world_id,)
                ).fetchone()
                if world_row is None:
                    return None

                tile_rows = conn.execute(
                    """
                    SELECT x, y, biome, elevation, moisture, temperature,
                           base_moisture, base_temperature, aridity, fertility,
                           seasonal_condition, mana_concentration, mana_reserve, max_mana_reserve,
                           water_kind, freshwater_amount, max_freshwater_amount,
                           resource_type, resource_amount, max_resource_amount
                    FROM tiles
                    WHERE world_id = ?
                    ORDER BY y ASC, x ASC;
                    """,
                    (world_id,),
                ).fetchall()

                event_rows = conn.execute(
                    """
                    SELECT id, world_id, tick, category, message, created_at
                    FROM world_events
                    WHERE world_id = ?
                    ORDER BY id DESC
                    LIMIT 80;
                    """,
                    (world_id,),
                ).fetchall()

                metadata = self._row_to_metadata(world_row)
                tiles = [
                    TileData(
                        x=r["x"],
                        y=r["y"],
                        biome=r["biome"],
                        elevation=r["elevation"],
                        moisture=r["moisture"],
                        temperature=r["temperature"],
                        base_moisture=r["base_moisture"] if r["base_moisture"] is not None else r["moisture"],
                        base_temperature=(
                            r["base_temperature"] if r["base_temperature"] is not None else r["temperature"]
                        ),
                        aridity=r["aridity"] if r["aridity"] is not None else 0.0,
                        fertility=r["fertility"] if r["fertility"] is not None else 0.5,
                        seasonal_condition=r["seasonal_condition"] or "temperate",
                        mana_concentration=r["mana_concentration"] if r["mana_concentration"] is not None else 0.0,
                        mana_reserve=r["mana_reserve"] if "mana_reserve" in r.keys() and r["mana_reserve"] is not None else None,
                        max_mana_reserve=r["max_mana_reserve"] if "max_mana_reserve" in r.keys() and r["max_mana_reserve"] is not None else None,
                        water_kind=r["water_kind"] or "land",
                        freshwater_amount=r["freshwater_amount"] if r["freshwater_amount"] is not None else 0,
                        max_freshwater_amount=(
                            r["max_freshwater_amount"] if r["max_freshwater_amount"] is not None else 0
                        ),
                        resource_type=r["resource_type"],
                        resource_amount=r["resource_amount"],
                        max_resource_amount=(
                            r["max_resource_amount"]
                            if r["max_resource_amount"] is not None
                            else r["resource_amount"]
                        ),
                        resource_renewable=r["resource_type"] in RENEWABLE_RESOURCE_TYPES,
                    )
                    for r in tile_rows
                ]
                events = [
                    WorldEvent(
                        id=r["id"],
                        world_id=r["world_id"],
                        tick=r["tick"],
                        category=r["category"],
                        message=r["message"],
                        created_at=r["created_at"],
                    )
                    for r in event_rows
                ]
                return metadata, tiles, events
            finally:
                conn.close()

    def get_citizens(
        self, world_id: str, progression: Optional[ProgressionSystem] = None
    ) -> List[CitizenData]:
        prog = progression or ProgressionSystem()
        with self._db.lock:
            conn = self._db.connect()
            try:
                skill_rows = conn.execute(
                    """
                    SELECT citizen_id, skill_id, xp, rank, historical_highest_rank, acquired_tick
                    FROM citizen_skills
                    WHERE world_id = ?
                    ORDER BY citizen_id ASC, skill_id ASC;
                    """,
                    (world_id,),
                ).fetchall()
                skills_by_cid: Dict[str, List[SkillEntry]] = {}
                for sr in skill_rows:
                    sdef = prog.skills.get(sr["skill_id"])
                    rank_val, rank_label, next_xp = prog.rank_for_xp(sr["xp"])
                    hist_raw = sr["historical_highest_rank"] or sr["rank"] or rank_val
                    hist_rank = (
                        hist_raw
                        if RANK_INDEX.get(hist_raw, 0) >= RANK_INDEX.get(rank_val, 0)
                        else rank_val
                    )
                    skills_by_cid.setdefault(sr["citizen_id"], []).append(
                        SkillEntry(
                            skill_id=sr["skill_id"],
                            name=sdef.name if sdef else sr["skill_id"],
                            xp=sr["xp"],
                            rank=rank_val,
                            historical_highest_rank=hist_rank,
                            rank_label=rank_label,
                            next_rank_xp=next_xp,
                            acquired_tick=sr["acquired_tick"],
                        )
                    )

                title_rows = conn.execute(
                    """
                    SELECT citizen_id, title_id, title_name, reason, earned_tick
                    FROM citizen_titles
                    WHERE world_id = ?
                    ORDER BY earned_tick ASC, title_id ASC;
                    """,
                    (world_id,),
                ).fetchall()
                titles_by_cid: Dict[str, List[TitleRecord]] = {}
                for tr in title_rows:
                    titles_by_cid.setdefault(tr["citizen_id"], []).append(
                        TitleRecord(
                            title_id=tr["title_id"],
                            name=tr["title_name"],
                            reason=tr["reason"],
                            earned_tick=tr["earned_tick"],
                        )
                    )

                spell_rows = conn.execute(
                    """
                    SELECT citizen_id, spell_id, name, discipline, complexity_tier,
                           mastery_xp, mastery_rank, times_cast, learned_tick, source
                    FROM citizen_spells
                    WHERE world_id = ?
                    ORDER BY learned_tick ASC, spell_id ASC;
                    """,
                    (world_id,),
                ).fetchall()
                spells_by_cid: Dict[str, List[CitizenSpellEntry]] = {}
                for spr in spell_rows:
                    spells_by_cid.setdefault(spr["citizen_id"], []).append(
                        CitizenSpellEntry(
                            spell_id=spr["spell_id"],
                            name=spr["name"],
                            discipline=spr["discipline"],
                            complexity_tier=spr["complexity_tier"],
                            mastery_xp=spr["mastery_xp"],
                            mastery_rank=spr["mastery_rank"],
                            times_cast=spr["times_cast"],
                            learned_tick=spr["learned_tick"],
                            source=spr["source"],
                        )
                    )

                uniq_rows = conn.execute(
                    """
                    SELECT citizen_id, skill_id, name, category, bonus_key, bonus_value, earned_tick, reason
                    FROM citizen_unique_skills
                    WHERE world_id = ?
                    ORDER BY earned_tick ASC, skill_id ASC;
                    """,
                    (world_id,),
                ).fetchall()
                unique_by_cid: Dict[str, List[UniqueSkillRecord]] = {}
                for ur in uniq_rows:
                    unique_by_cid.setdefault(ur["citizen_id"], []).append(
                        UniqueSkillRecord(
                            skill_id=ur["skill_id"],
                            name=ur["name"],
                            category=ur["category"],
                            bonus_key=ur["bonus_key"],
                            bonus_value=ur["bonus_value"],
                            earned_tick=ur["earned_tick"],
                            reason=ur["reason"],
                        )
                    )

                rows = conn.execute(
                    "SELECT * FROM citizens WHERE world_id = ? ORDER BY id ASC;",
                    (world_id,),
                ).fetchall()
                return [
                    self._row_to_citizen(r, skills_by_cid, titles_by_cid, spells_by_cid, unique_by_cid)
                    for r in rows
                ]
            finally:
                conn.close()

    def get_bloodlines_state(
        self, world_id: str
    ) -> Tuple[List[RelationshipState], List[FamilyState], List[MentorshipState]]:
        with self._db.lock:
            conn = self._db.connect()
            try:
                rel_rows = conn.execute(
                    "SELECT * FROM relationships WHERE world_id = ?;", (world_id,)
                ).fetchall()
                rels = [
                    RelationshipState(
                        citizen_a_id=r["citizen_a_id"],
                        citizen_b_id=r["citizen_b_id"],
                        familiarity=r["familiarity"],
                        trust=r["trust"],
                        friendship=r["friendship"],
                        respect=r["respect"],
                        affection=r["affection"],
                        rivalry=r["rivalry"],
                        family_bond=r["family_bond"],
                        last_interaction_tick=r["last_interaction_tick"],
                    )
                    for r in rel_rows
                ]
                fam_rows = conn.execute(
                    "SELECT * FROM families WHERE world_id = ? ORDER BY founded_tick ASC, id ASC;",
                    (world_id,),
                ).fetchall()
                fams = [
                    FamilyState(
                        id=r["id"],
                        surname=r["surname"],
                        species_id=r["species_id"],
                        founded_tick=r["founded_tick"],
                        founder_a_id=r["founder_a_id"],
                        founder_b_id=r["founder_b_id"],
                        treasury_copper=int(r["treasury_copper"]) if "treasury_copper" in r.keys() and r["treasury_copper"] is not None else 0,
                        household_reserves=json.loads(r["household_reserves_json"]) if "household_reserves_json" in r.keys() and r["household_reserves_json"] else {},
                    )
                    for r in fam_rows
                ]
                men_rows = conn.execute(
                    "SELECT * FROM mentorships WHERE world_id = ?;", (world_id,)
                ).fetchall()
                mens = [
                    MentorshipState(
                        mentor_id=r["mentor_id"],
                        student_id=r["student_id"],
                        skill_id=r["skill_id"],
                        sessions_count=r["sessions_count"],
                        started_tick=r["started_tick"],
                        last_session_tick=r["last_session_tick"],
                    )
                    for r in men_rows
                ]
                return rels, fams, mens
            finally:
                conn.close()

    def mark_world_awakened(self, world_id: str, awakening_tick: int) -> None:
        now = utc_now_iso()
        with self._db.lock:
            conn = self._db.connect()
            try:
                with conn:
                    conn.execute(
                        """
                        UPDATE worlds
                        SET awakened = 1, awakening_tick = COALESCE(awakening_tick, ?), updated_at = ?
                        WHERE id = ?;
                        """,
                        (awakening_tick, now, world_id),
                    )
            finally:
                conn.close()

    def persist_awakening(
        self,
        world_id: str,
        world_theme: WorldThemeType,
        awakening_tick: int,
        simulation_hash: str,
        citizens: List[CitizenData],
        tiles: List[TileData],
        events_to_log: List[Tuple[str, str]],
    ) -> Tuple[WorldMetadata, List[WorldEvent]]:
        now = utc_now_iso()
        with self._db.lock:
            conn = self._db.connect()
            try:
                with conn:
                    conn.execute(
                        """
                        UPDATE worlds
                        SET world_theme = ?, awakened = 1, awakening_tick = ?,
                            simulation_hash = ?, updated_at = ?
                        WHERE id = ?;
                        """,
                        (world_theme, awakening_tick, simulation_hash, now, world_id),
                    )
                    conn.executemany(
                        _CITIZEN_UPSERT_SQL,
                        [self._citizen_to_tuple(world_id, c) for c in citizens],
                    )
                    self._upsert_citizen_children_tables(conn, world_id, citizens)
                    conn.executemany(
                        """
                        UPDATE tiles
                        SET mana_concentration = ?, water_kind = ?,
                            freshwater_amount = ?, max_freshwater_amount = ?
                        WHERE world_id = ? AND x = ? AND y = ?;
                        """,
                        [
                            (
                                t.mana_concentration,
                                t.water_kind,
                                t.freshwater_amount,
                                t.max_freshwater_amount,
                                world_id,
                                t.x,
                                t.y,
                            )
                            for t in tiles
                        ],
                    )
                    for cat, msg in events_to_log:
                        conn.execute(
                            """
                            INSERT INTO world_events (world_id, tick, category, message, created_at)
                            VALUES (?, ?, ?, ?, ?);
                            """,
                            (world_id, awakening_tick, cat, msg, now),
                        )
                row = conn.execute("SELECT * FROM worlds WHERE id = ?;", (world_id,)).fetchone()
                metadata = self._row_to_metadata(row)
            finally:
                conn.close()
        return metadata, self.get_events(world_id)

    def backfill_v3_tile_fields(
        self, world_id: str, tiles: List[TileData], simulation_hash: str
    ) -> None:
        with self._db.lock:
            conn = self._db.connect()
            try:
                with conn:
                    conn.executemany(
                        """
                        UPDATE tiles
                        SET mana_concentration = ?, water_kind = ?,
                            freshwater_amount = ?, max_freshwater_amount = ?
                        WHERE world_id = ? AND x = ? AND y = ?;
                        """,
                        [
                            (
                                t.mana_concentration,
                                t.water_kind,
                                t.freshwater_amount,
                                t.max_freshwater_amount,
                                world_id,
                                t.x,
                                t.y,
                            )
                            for t in tiles
                        ],
                    )
                    conn.execute(
                        "UPDATE worlds SET simulation_hash = ? WHERE id = ?;",
                        (simulation_hash, world_id),
                    )
            finally:
                conn.close()

    def get_events(self, world_id: str, limit: int = 80) -> List[WorldEvent]:
        with self._db.lock:
            conn = self._db.connect()
            try:
                rows = conn.execute(
                    """
                    SELECT id, world_id, tick, category, message, source_kind, created_at
                    FROM world_events
                    WHERE world_id = ?
                    ORDER BY id DESC
                    LIMIT ?;
                    """,
                    (world_id, limit),
                ).fetchall()
                return [
                    WorldEvent(
                        id=r["id"],
                        world_id=r["world_id"],
                        tick=r["tick"],
                        category=r["category"],
                        message=r["message"],
                        source_kind=(
                            r["source_kind"]
                            if ("source_kind" in r.keys() and r["source_kind"])
                            else "organic"
                        ),
                        created_at=r["created_at"],
                    )
                    for r in rows
                ]
            finally:
                conn.close()

    def get_notifications(
        self,
        world_id: str,
        limit: int = 120,
        category: Optional[str] = None,
        search: Optional[str] = None,
    ) -> List[SystemNotification]:
        with self._db.lock:
            conn = self._db.connect()
            try:
                clauses = ["world_id = ?"]
                params: List[object] = [world_id]
                if category:
                    clauses.append("category = ?")
                    params.append(category)
                if search and search.strip():
                    like = f"%{search.strip()}%"
                    clauses.append("(title LIKE ? OR message LIKE ?)")
                    params.extend([like, like])
                params.append(limit)
                sql = (
                    "SELECT id, world_id, tick, category, title, message, citizen_id, created_at "
                    f"FROM notifications WHERE {' AND '.join(clauses)} "
                    "ORDER BY id DESC LIMIT ?;"
                )
                rows = conn.execute(sql, tuple(params)).fetchall()
                return [
                    SystemNotification(
                        id=r["id"],
                        world_id=r["world_id"],
                        tick=r["tick"],
                        category=r["category"],
                        title=r["title"],
                        message=r["message"],
                        citizen_id=r["citizen_id"],
                        created_at=r["created_at"],
                    )
                    for r in rows
                ]
            finally:
                conn.close()

    def add_notifications_with_ticks(
        self,
        world_id: str,
        entries: List[Tuple[int, NotificationCategoryType, str, str, Optional[str]]],
    ) -> List[SystemNotification]:
        if not entries:
            return []
        now = utc_now_iso()
        inserted: List[SystemNotification] = []
        with self._db.lock:
            conn = self._db.connect()
            try:
                with conn:
                    for tick, cat, title, msg, cid in entries[-MAX_STORED_NOTIFICATIONS:]:
                        cur = conn.execute(
                            """
                            INSERT INTO notifications (
                                world_id, tick, category, title, message, citizen_id, created_at
                            ) VALUES (?, ?, ?, ?, ?, ?, ?);
                            """,
                            (world_id, tick, cat, title, msg, cid, now),
                        )
                        inserted.append(
                            SystemNotification(
                                id=cur.lastrowid,
                                world_id=world_id,
                                tick=tick,
                                category=cat,
                                title=title,
                                message=msg,
                                citizen_id=cid,
                                created_at=now,
                            )
                        )
                    conn.execute(
                        """
                        DELETE FROM notifications
                        WHERE world_id = ? AND id NOT IN (
                            SELECT id FROM notifications
                            WHERE world_id = ?
                            ORDER BY id DESC
                            LIMIT ?
                        );
                        """,
                        (world_id, world_id, MAX_STORED_NOTIFICATIONS),
                    )
            finally:
                conn.close()
        return inserted

    def add_notifications_bulk(
        self,
        world_id: str,
        tick: int,
        entries: List[Tuple[NotificationCategoryType, str, str, Optional[str]]],
    ) -> List[SystemNotification]:
        return self.add_notifications_with_ticks(
            world_id, [(tick, cat, title, msg, cid) for cat, title, msg, cid in entries]
        )

    def get_population_history(self, world_id: str, limit: int = 120) -> List[PopulationHistoryPoint]:
        with self._db.lock:
            conn = self._db.connect()
            try:
                rows = conn.execute(
                    """
                    SELECT tick, year, living, deceased, births, families, max_generation, average_level
                    FROM population_history
                    WHERE world_id = ?
                    ORDER BY tick DESC
                    LIMIT ?;
                    """,
                    (world_id, limit),
                ).fetchall()
                return [
                    PopulationHistoryPoint(
                        tick=r["tick"],
                        year=r["year"],
                        living=r["living"],
                        deceased=r["deceased"],
                        births=r["births"],
                        families=r["families"],
                        max_generation=r["max_generation"],
                        average_level=r["average_level"],
                    )
                    for r in reversed(rows)
                ]
            finally:
                conn.close()

    def record_population_history(
        self, world_id: str, point: PopulationHistoryPoint
    ) -> List[PopulationHistoryPoint]:
        with self._db.lock:
            conn = self._db.connect()
            try:
                with conn:
                    conn.execute(
                        """
                        INSERT INTO population_history (
                            world_id, tick, year, living, deceased, births,
                            families, max_generation, average_level
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                        """,
                        (
                            world_id,
                            point.tick,
                            point.year,
                            point.living,
                            point.deceased,
                            point.births,
                            point.families,
                            point.max_generation,
                            point.average_level,
                        ),
                    )
            finally:
                conn.close()
        return self.get_population_history(world_id)

    def get_climate_history(self, world_id: str, limit: int = 80) -> List[ClimateHistoryPoint]:
        with self._db.lock:
            conn = self._db.connect()
            try:
                rows = conn.execute(
                    """
                    SELECT id, world_id, tick, year, north_season, south_season,
                           mean_temperature, north_temperature, equator_temperature,
                           south_temperature, mean_moisture, mean_aridity, mean_fertility,
                           renewable_total, nonrenewable_total, created_at
                    FROM climate_history
                    WHERE world_id = ?
                    ORDER BY tick DESC
                    LIMIT ?;
                    """,
                    (world_id, limit),
                ).fetchall()
                return [
                    ClimateHistoryPoint(
                        id=r["id"],
                        world_id=r["world_id"],
                        tick=r["tick"],
                        year=r["year"],
                        north_season=r["north_season"],
                        south_season=r["south_season"],
                        mean_temperature=r["mean_temperature"],
                        north_temperature=r["north_temperature"],
                        equator_temperature=r["equator_temperature"],
                        south_temperature=r["south_temperature"],
                        mean_moisture=r["mean_moisture"],
                        mean_aridity=r["mean_aridity"],
                        mean_fertility=r["mean_fertility"],
                        renewable_total=r["renewable_total"],
                        nonrenewable_total=r["nonrenewable_total"],
                        created_at=r["created_at"],
                    )
                    for r in reversed(rows)
                ]
            finally:
                conn.close()

    def record_climate_history(
        self,
        world_id: str,
        tick: int,
        year: int,
        north_season: SeasonType,
        south_season: SeasonType,
        telemetry: ClimateTelemetry,
    ) -> List[ClimateHistoryPoint]:
        now = utc_now_iso()
        with self._db.lock:
            conn = self._db.connect()
            try:
                with conn:
                    conn.execute(
                        """
                        INSERT INTO climate_history (
                            world_id, tick, year, north_season, south_season,
                            mean_temperature, north_temperature, equator_temperature,
                            south_temperature, mean_moisture, mean_aridity, mean_fertility,
                            renewable_total, nonrenewable_total, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                        """,
                        (
                            world_id,
                            tick,
                            year,
                            north_season,
                            south_season,
                            telemetry.mean_temperature,
                            telemetry.north_temperature,
                            telemetry.equator_temperature,
                            telemetry.south_temperature,
                            telemetry.mean_moisture,
                            telemetry.mean_aridity,
                            telemetry.mean_fertility,
                            telemetry.renewable_total,
                            telemetry.nonrenewable_total,
                            now,
                        ),
                    )
            finally:
                conn.close()
        return self.get_climate_history(world_id)

    def update_autosave_interval(self, world_id: str, interval: int) -> Optional[WorldMetadata]:
        now = utc_now_iso()
        with self._db.lock:
            conn = self._db.connect()
            try:
                with conn:
                    cur = conn.execute(
                        "UPDATE worlds SET autosave_interval = ?, updated_at = ? WHERE id = ?;",
                        (interval, now, world_id),
                    )
                    if cur.rowcount == 0:
                        return None
                row = conn.execute("SELECT * FROM worlds WHERE id = ?;", (world_id,)).fetchone()
                return self._row_to_metadata(row) if row is not None else None
            finally:
                conn.close()

    def get_civic_state(
        self, world_id: str
    ) -> Tuple[List[SettlementData], List[BuildingData], List[FarmPlotData], List[PolityData], List[GuildData]]:
        with self._db.lock:
            conn = self._db.connect()
            try:
                s_rows = conn.execute(
                    "SELECT * FROM settlements WHERE world_id = ? ORDER BY founded_tick ASC, id ASC;",
                    (world_id,),
                ).fetchall()
                settlements = [
                    SettlementData(
                        id=r["id"],
                        world_id=r["world_id"],
                        name=r["name"],
                        tier=r["tier"],
                        status=r["status"],
                        is_capital=bool(r["is_capital"]),
                        x=r["x"],
                        y=r["y"],
                        founded_tick=r["founded_tick"],
                        abandoned_tick=r["abandoned_tick"],
                        zero_pop_ticks=r["zero_pop_ticks"],
                        founder_ids=json.loads(r["founder_ids_json"]),
                        polity_id=r["polity_id"],
                        polity_name=r["polity_name"],
                        governance_type=r["governance_type"],
                        leader_id=r["leader_id"],
                        leader_name=r["leader_name"],
                        council_ids=json.loads(r["council_ids_json"]),
                        legitimacy=r["legitimacy"],
                        reserves=SettlementReserves(**json.loads(r["reserves_json"])),
                        housing_capacity=r["housing_capacity"],
                        total_harvested=r["total_harvested"],
                        total_spoiled=r["total_spoiled"],
                        shortage_ticks=r["shortage_ticks"],
                        treasury_copper=int(r["treasury_copper"]) if "treasury_copper" in r.keys() and r["treasury_copper"] is not None else 0,
                        currency_issuing=bool(r["currency_issuing"]) if "currency_issuing" in r.keys() else False,
                        currency_accepted=bool(r["currency_accepted"]) if "currency_accepted" in r.keys() else False,
                        currency_name=r["currency_name"] if "currency_name" in r.keys() else None,
                        minted_this_season=int(r["minted_this_season"]) if "minted_this_season" in r.keys() and r["minted_this_season"] is not None else 0,
                        market_prices=json.loads(r["market_prices_json"]) if "market_prices_json" in r.keys() and r["market_prices_json"] else {},
                        trade_partner_ids=json.loads(r["trade_partner_ids_json"]) if "trade_partner_ids_json" in r.keys() and r["trade_partner_ids_json"] else [],
                        production_counts=json.loads(r["production_counts_json"]) if "production_counts_json" in r.keys() and r["production_counts_json"] else {},
                        mana_crystal_charge=float(r["mana_crystal_charge"]) if "mana_crystal_charge" in r.keys() and r["mana_crystal_charge"] is not None else 0.0,
                        mana_crystal_capacity=float(r["mana_crystal_capacity"]) if "mana_crystal_capacity" in r.keys() and r["mana_crystal_capacity"] is not None else 200.0,
                        spell_archive=json.loads(r["spell_archive_json"]) if "spell_archive_json" in r.keys() and r["spell_archive_json"] else [],
                        discovered_tech_ids=json.loads(r["discovered_tech_ids_json"]) if "discovered_tech_ids_json" in r.keys() and r["discovered_tech_ids_json"] else [],
                        active_rime_until_tick=int(r["active_rime_until_tick"]) if "active_rime_until_tick" in r.keys() and r["active_rime_until_tick"] is not None else 0,
                        active_kiln_until_tick=int(r["active_kiln_until_tick"]) if "active_kiln_until_tick" in r.keys() and r["active_kiln_until_tick"] is not None else 0,
                        active_irrigation_until_tick=int(r["active_irrigation_until_tick"]) if "active_irrigation_until_tick" in r.keys() and r["active_irrigation_until_tick"] is not None else 0,
                        leadership_history=[
                            LeadershipHistoryEntry(**e) for e in json.loads(r["leadership_history_json"])
                        ],
                        knowledge_archive=[
                            SettlementKnowledgeEntry(**k) for k in json.loads(r["knowledge_archive_json"])
                        ],
                        recent_history=[
                            SettlementHistoryEntry(**h) for h in json.loads(r["recent_history_json"])
                        ],
                        management=SettlementManagement(**json.loads(r["management_json"] or "{}")),
                    )
                    for r in s_rows
                ]

                b_rows = conn.execute(
                    "SELECT * FROM buildings WHERE world_id = ? ORDER BY id ASC;", (world_id,)
                ).fetchall()
                buildings = [
                    BuildingData(
                        id=r["id"],
                        settlement_id=r["settlement_id"],
                        building_type=r["building_type"],
                        name=r["name"],
                        x=r["x"],
                        y=r["y"],
                        status=r["status"],
                        work_progress=r["work_progress"],
                        work_required=r["work_required"],
                        condition=r["condition"],
                        built_tick=r["built_tick"],
                        owner_citizen_id=r["owner_citizen_id"] if "owner_citizen_id" in r.keys() else None,
                        player_ordered=bool(r["player_ordered"]),
                        materials_paid=json.loads(r["materials_paid_json"]) if r["materials_paid_json"] else None,
                    )
                    for r in b_rows
                ]

                f_rows = conn.execute(
                    "SELECT * FROM farm_plots WHERE world_id = ? ORDER BY id ASC;", (world_id,)
                ).fetchall()
                farms = [
                    FarmPlotData(
                        id=r["id"],
                        settlement_id=r["settlement_id"],
                        x=r["x"],
                        y=r["y"],
                        crop_state=r["crop_state"],
                        growth_progress=r["growth_progress"],
                        watered_level=r["watered_level"],
                        tended_ticks=r["tended_ticks"],
                        last_harvest_yield=r["last_harvest_yield"],
                        total_harvested=r["total_harvested"],
                    )
                    for r in f_rows
                ]

                p_rows = conn.execute(
                    "SELECT * FROM polities WHERE world_id = ? ORDER BY founded_tick ASC, id ASC;",
                    (world_id,),
                ).fetchall()
                polities = [
                    PolityData(
                        id=r["id"],
                        world_id=r["world_id"],
                        name=r["name"],
                        polity_type=r["polity_type"],
                        capital_settlement_id=r["capital_settlement_id"],
                        leader_id=r["leader_id"],
                        leader_name=r["leader_name"],
                        founded_tick=r["founded_tick"],
                        status=r["status"],
                        color=r["color"],
                        member_settlement_ids=json.loads(r["member_settlement_ids_json"]),
                        total_population=r["total_population"],
                    )
                    for r in p_rows
                ]

                g_rows = conn.execute(
                    "SELECT * FROM guilds WHERE world_id = ? ORDER BY founded_tick ASC, id ASC;",
                    (world_id,),
                ).fetchall()
                guilds = [
                    GuildData(
                        id=r["id"],
                        world_id=r["world_id"],
                        name=r["name"],
                        guild_type=r["guild_type"],
                        guild_type_name=r["guild_type_name"],
                        purpose=r["purpose"],
                        home_settlement_id=r["home_settlement_id"],
                        home_settlement_name=r["home_settlement_name"],
                        leader_id=r["leader_id"],
                        leader_name=r["leader_name"],
                        founded_tick=r["founded_tick"],
                        guild_rank=r["guild_rank"],
                        reputation=r["reputation"],
                        treasury_copper=int(r["treasury_copper"]) if "treasury_copper" in r.keys() and r["treasury_copper"] is not None else 0,
                        shared_reserves=json.loads(r["shared_reserves_json"]) if "shared_reserves_json" in r.keys() and r["shared_reserves_json"] else {},
                        member_count=r["member_count"],
                        members=[GuildMemberView(**m) for m in json.loads(r["members_json"])],
                        activity_log=[SettlementHistoryEntry(**a) for a in json.loads(r["activity_log_json"])],
                    )
                    for r in g_rows
                ]
                return settlements, buildings, farms, polities, guilds
            finally:
                conn.close()

    def get_economy_state(
        self, world_id: str
    ) -> Tuple[
        List[ItemInstance],
        List[TradeRouteData],
        List[CaravanData],
        List[MarketTransactionData],
        List[UnclaimedEstateData],
    ]:
        with self._db.lock:
            conn = self._db.connect()
            try:
                it_rows = conn.execute(
                    "SELECT * FROM items WHERE world_id = ? ORDER BY created_tick DESC, id ASC;", (world_id,)
                ).fetchall()
                items = [
                    ItemInstance(
                        id=r["id"],
                        world_id=r["world_id"],
                        template_id=r["template_id"],
                        name=r["name"],
                        category=r["category"],
                        equip_slot=r["equip_slot"],
                        icon=r["icon"],
                        materials=json.loads(r["materials_json"]),
                        creator_id=r["creator_id"],
                        creator_name=r["creator_name"],
                        created_settlement_id=r["created_settlement_id"],
                        created_settlement_name=r["created_settlement_name"],
                        created_tick=r["created_tick"],
                        quality=r["quality"],
                        original_quality=r["original_quality"],
                        rarity=r["rarity"],
                        durability=r["durability"],
                        max_durability=r["max_durability"],
                        repairs_count=r["repairs_count"],
                        owner_type=r["owner_type"],
                        owner_id=r["owner_id"],
                        location_x=r["location_x"],
                        location_y=r["location_y"],
                        value_copper=r["value_copper"],
                        functional_bonuses=json.loads(r["functional_bonuses_json"]),
                        reserved_combat_stats=json.loads(r["reserved_combat_stats_json"]),
                        enchantment_id=r["enchantment_id"] if "enchantment_id" in r.keys() else None,
                        enchantment_name=r["enchantment_name"] if "enchantment_name" in r.keys() else None,
                        enchantment_bonuses=json.loads(r["enchantment_bonuses_json"]) if "enchantment_bonuses_json" in r.keys() and r["enchantment_bonuses_json"] else {},
                        cultural_significance=r["cultural_significance"] if "cultural_significance" in r.keys() and r["cultural_significance"] else "ordinary",
                        generations_held=int(r["generations_held"]) if "generations_held" in r.keys() and r["generations_held"] is not None else 1,
                        artifact_title=r["artifact_title"],
                        is_heirloom=bool(r["is_heirloom"]),
                        provenance=[ItemProvenanceEntry(**p) for p in json.loads(r["provenance_json"])],
                    )
                    for r in it_rows
                ]

                rt_rows = conn.execute(
                    "SELECT * FROM trade_routes WHERE world_id = ? ORDER BY trips_completed DESC, id ASC;",
                    (world_id,),
                ).fetchall()
                routes = [
                    TradeRouteData(
                        id=r["id"],
                        world_id=r["world_id"],
                        settlement_a_id=r["settlement_a_id"],
                        settlement_a_name=r["settlement_a_name"],
                        settlement_b_id=r["settlement_b_id"],
                        settlement_b_name=r["settlement_b_name"],
                        ax=r["ax"],
                        ay=r["ay"],
                        bx=r["bx"],
                        by=r["by"],
                        distance=r["distance"],
                        trips_completed=r["trips_completed"],
                        total_goods_moved=r["total_goods_moved"],
                        total_copper_volume=r["total_copper_volume"],
                        primary_goods=json.loads(r["primary_goods_json"]),
                        agreement_active=bool(r["agreement_active"]),
                        established_tick=r["established_tick"],
                        last_trip_tick=r["last_trip_tick"],
                    )
                    for r in rt_rows
                ]

                cv_rows = conn.execute(
                    "SELECT * FROM caravans WHERE world_id = ? ORDER BY departed_tick DESC, id ASC;",
                    (world_id,),
                ).fetchall()
                caravans = [
                    CaravanData(
                        id=r["id"],
                        world_id=r["world_id"],
                        merchant_id=r["merchant_id"],
                        merchant_name=r["merchant_name"],
                        origin_settlement_id=r["origin_settlement_id"],
                        origin_name=r["origin_name"],
                        destination_settlement_id=r["destination_settlement_id"],
                        destination_name=r["destination_name"],
                        x=r["x"],
                        y=r["y"],
                        dest_x=r["dest_x"],
                        dest_y=r["dest_y"],
                        status=r["status"],
                        cargo=json.loads(r["cargo_json"]),
                        purse_copper=r["purse_copper"],
                        departed_tick=r["departed_tick"],
                        expected_profit_copper=r["expected_profit_copper"],
                    )
                    for r in cv_rows
                ]

                tx_rows = conn.execute(
                    "SELECT * FROM market_transactions WHERE world_id = ? ORDER BY id DESC LIMIT ?;",
                    (world_id, MAX_STORED_MARKET_TRANSACTIONS),
                ).fetchall()
                txs = [
                    MarketTransactionData(
                        id=r["id"],
                        world_id=r["world_id"],
                        tick=r["tick"],
                        settlement_id=r["settlement_id"],
                        settlement_name=r["settlement_name"],
                        kind=r["kind"],
                        actor_id=r["actor_id"],
                        actor_name=r["actor_name"],
                        commodity_or_item=r["commodity_or_item"],
                        quantity=r["quantity"],
                        copper_amount=r["copper_amount"],
                        summary=r["summary"],
                    )
                    for r in tx_rows
                ]

                ue_rows = conn.execute(
                    "SELECT * FROM unclaimed_estates WHERE world_id = ? ORDER BY death_tick DESC, id ASC;",
                    (world_id,),
                ).fetchall()
                estates = [
                    UnclaimedEstateData(
                        id=r["id"],
                        world_id=r["world_id"],
                        deceased_citizen_id=r["deceased_citizen_id"],
                        deceased_name=r["deceased_name"],
                        death_tick=r["death_tick"],
                        copper_balance=r["copper_balance"],
                        item_ids=json.loads(r["item_ids_json"]),
                        materials=json.loads(r["materials_json"])
                        if ("materials_json" in r.keys() and r["materials_json"])
                        else {},
                        x=r["x"],
                        y=r["y"],
                        status=r["status"],
                    )
                    for r in ue_rows
                ]
                return items, routes, caravans, txs, estates
            finally:
                conn.close()

    def get_arcana_state(
        self, world_id: str
    ) -> Tuple[
        Dict[str, List[SettlementTechRecord]],
        List[ResearchProjectData],
        List[MagitechDeviceData],
        List[HistoricalDiscoveryRecord],
    ]:
        with self._db.lock:
            conn = self._db.connect()
            try:
                st_rows = conn.execute(
                    "SELECT * FROM settlement_technologies WHERE world_id = ? ORDER BY discovered_tick ASC, tech_id ASC;",
                    (world_id,),
                ).fetchall()
                techs_by_sid: Dict[str, List[SettlementTechRecord]] = {}
                for r in st_rows:
                    techs_by_sid.setdefault(r["settlement_id"], []).append(
                        SettlementTechRecord(
                            tech_id=r["tech_id"],
                            name=r["name"],
                            track=r["track"],
                            discovered_tick=r["discovered_tick"],
                            discovered_by_id=r["discovered_by_id"],
                            discovered_by_name=r["discovered_by_name"],
                            source=r["source"],
                        )
                    )

                rp_rows = conn.execute(
                    "SELECT * FROM research_projects WHERE world_id = ? ORDER BY started_tick DESC, id ASC;",
                    (world_id,),
                ).fetchall()
                projects = [
                    ResearchProjectData(
                        id=r["id"],
                        world_id=r["world_id"],
                        settlement_id=r["settlement_id"],
                        settlement_name=r["settlement_name"],
                        target_kind=r["target_kind"],
                        target_id=r["target_id"],
                        target_name=r["target_name"],
                        track=r["track"],
                        progress=r["progress"],
                        required_progress=r["required_progress"],
                        lead_citizen_id=r["lead_citizen_id"],
                        lead_citizen_name=r["lead_citizen_name"],
                        contributors_count=r["contributors_count"],
                        started_tick=r["started_tick"],
                        completed_tick=r["completed_tick"],
                        status=r["status"],
                    )
                    for r in rp_rows
                ]

                md_rows = conn.execute(
                    "SELECT * FROM magitech_devices WHERE world_id = ? ORDER BY installed_tick ASC, id ASC;",
                    (world_id,),
                ).fetchall()
                devices = [
                    MagitechDeviceData(
                        id=r["id"],
                        world_id=r["world_id"],
                        settlement_id=r["settlement_id"],
                        settlement_name=r["settlement_name"],
                        device_type=r["device_type"],
                        name=r["name"],
                        status=r["status"],
                        mana_upkeep_season=r["mana_upkeep_season"],
                        installed_tick=r["installed_tick"],
                        cycles_operated=r["cycles_operated"],
                        last_powered_tick=r["last_powered_tick"],
                    )
                    for r in md_rows
                ]

                hd_rows = conn.execute(
                    "SELECT * FROM historical_discoveries WHERE world_id = ? ORDER BY tick ASC, id ASC;",
                    (world_id,),
                ).fetchall()
                discoveries = [
                    HistoricalDiscoveryRecord(
                        id=r["id"],
                        world_id=r["world_id"],
                        kind=r["kind"],
                        ref_id=r["ref_id"],
                        name=r["name"],
                        discoverer_id=r["discoverer_id"],
                        discoverer_name=r["discoverer_name"],
                        settlement_id=r["settlement_id"],
                        settlement_name=r["settlement_name"],
                        tick=r["tick"],
                        currently_preserved=bool(r["currently_preserved"]),
                        details=r["details"],
                    )
                    for r in hd_rows
                ]
                return techs_by_sid, projects, devices, discoveries
            finally:
                conn.close()

    def update_world_ecosystems_state(
        self,
        world_id: str,
        ecosystems_initialized: bool,
        labyrinth_discovered: bool = False,
        labyrinth_x: Optional[int] = None,
        labyrinth_y: Optional[int] = None,
    ) -> None:
        now = utc_now_iso()
        with self._db.lock:
            conn = self._db.connect()
            try:
                with conn:
                    conn.execute(
                        """
                        UPDATE worlds
                        SET ecosystems_initialized = ?, labyrinth_discovered = ?,
                            labyrinth_x = ?, labyrinth_y = ?, updated_at = ?
                        WHERE id = ?;
                        """,
                        (
                            1 if ecosystems_initialized else 0,
                            1 if labyrinth_discovered else 0,
                            labyrinth_x,
                            labyrinth_y,
                            now,
                            world_id,
                        ),
                    )
            finally:
                conn.close()

    def get_legends_state(
        self, world_id: str
    ) -> Tuple[
        List[WildlifeEntityData],
        List[MonsterEntityData],
        List[AdventurerPartyData],
        List[QuestData],
        Optional[DungeonData],
        List[ExpeditionRecordData],
        List[CombatRecordData],
        List[DiplomaticRelationData],
        List[WorldDisasterData],
    ]:
        with self._db.lock:
            conn = self._db.connect()
            try:
                wl_rows = conn.execute(
                    "SELECT * FROM wildlife_entities WHERE world_id = ? ORDER BY id ASC;",
                    (world_id,),
                ).fetchall()
                wildlife = [
                    WildlifeEntityData(
                        id=r["id"],
                        world_id=r["world_id"],
                        species_id=r["species_id"],
                        name=r["name"],
                        diet=r["diet"],
                        x=r["x"],
                        y=r["y"],
                        home_x=r["home_x"],
                        home_y=r["home_y"],
                        group_size=r["group_size"],
                        max_group_size=r["max_group_size"],
                        health=r["health"],
                        max_health=r["max_health"],
                        level=r["level"],
                        threat_rank=r["threat_rank"],
                        hunger=r["hunger"],
                        age_days=r["age_days"],
                        status=r["status"],
                        last_repro_tick=r["last_repro_tick"],
                        color=r["color"],
                    )
                    for r in wl_rows
                ]

                mon_rows = conn.execute(
                    "SELECT * FROM monsters WHERE world_id = ? ORDER BY id ASC;",
                    (world_id,),
                ).fetchall()
                monsters = [
                    MonsterEntityData(
                        id=r["id"],
                        world_id=r["world_id"],
                        species_id=r["species_id"],
                        name=r["name"],
                        category=r["category"],
                        threat_rank=r["threat_rank"],
                        level=r["level"],
                        x=r["x"],
                        y=r["y"],
                        home_x=r["home_x"],
                        home_y=r["home_y"],
                        health=r["health"],
                        max_health=r["max_health"],
                        mana=r["mana"],
                        max_mana=r["max_mana"],
                        attack=r["attack"],
                        defense=r["defense"],
                        magic_power=r["magic_power"],
                        agility=r["agility"],
                        elemental_affinity=r["elemental_affinity"],
                        abilities=json.loads(r["abilities_json"]) if r["abilities_json"] else [],
                        territory_radius=r["territory_radius"],
                        aggression=r["aggression"],
                        status=r["status"],
                        is_unique_guardian=bool(r["is_unique_guardian"]),
                        dungeon_id=r["dungeon_id"],
                        floor_number=r["floor_number"],
                        age_days=r["age_days"],
                        kills_count=r["kills_count"],
                        defeated_tick=r["defeated_tick"],
                        defeated_by_names=json.loads(r["defeated_by_json"]) if r["defeated_by_json"] else [],
                        color=r["color"],
                    )
                    for r in mon_rows
                ]

                party_rows = conn.execute(
                    "SELECT * FROM adventurer_parties WHERE world_id = ? ORDER BY formed_tick ASC, id ASC;",
                    (world_id,),
                ).fetchall()
                parties = [
                    AdventurerPartyData(
                        id=r["id"],
                        world_id=r["world_id"],
                        name=r["name"],
                        guild_id=r["guild_id"],
                        guild_name=r["guild_name"],
                        leader_id=r["leader_id"],
                        leader_name=r["leader_name"],
                        member_ids=json.loads(r["member_ids_json"]) if r["member_ids_json"] else [],
                        member_names=json.loads(r["member_names_json"]) if r["member_names_json"] else [],
                        x=r["x"],
                        y=r["y"],
                        home_settlement_id=r["home_settlement_id"],
                        target_x=r["target_x"],
                        target_y=r["target_y"],
                        active_quest_id=r["active_quest_id"],
                        dungeon_id=r["dungeon_id"],
                        current_floor=r["current_floor"],
                        status=r["status"],
                        provisions_food=r["provisions_food"],
                        provisions_water=r["provisions_water"],
                        provisions_salve=r["provisions_salve"],
                        loot_copper=r["loot_copper"],
                        loot_materials=json.loads(r["loot_materials_json"]) if r["loot_materials_json"] else {},
                        party_rank=r["party_rank"],
                        formed_tick=r["formed_tick"],
                        expeditions_completed=r["expeditions_completed"],
                        retreat_reason=r["retreat_reason"],
                    )
                    for r in party_rows
                ]

                q_rows = conn.execute(
                    "SELECT * FROM quests WHERE world_id = ? ORDER BY created_tick DESC, id ASC;",
                    (world_id,),
                ).fetchall()
                quests = [
                    QuestData(
                        id=r["id"],
                        world_id=r["world_id"],
                        quest_type=r["quest_type"],
                        title=r["title"],
                        description=r["description"],
                        rank=r["rank"],
                        issuer_type=r["issuer_type"],
                        issuer_id=r["issuer_id"],
                        issuer_name=r["issuer_name"],
                        guild_id=r["guild_id"],
                        target_x=r["target_x"],
                        target_y=r["target_y"],
                        target_entity_id=r["target_entity_id"],
                        target_resource=r["target_resource"],
                        target_amount=r["target_amount"],
                        target_floor=r["target_floor"],
                        escrow_copper=r["escrow_copper"],
                        escrow_item_ids=json.loads(r["escrow_item_ids_json"]) if r["escrow_item_ids_json"] else [],
                        status=r["status"],
                        assigned_party_id=r["assigned_party_id"],
                        assigned_citizen_ids=json.loads(r["assigned_citizen_ids_json"]) if r["assigned_citizen_ids_json"] else [],
                        created_tick=r["created_tick"],
                        expires_tick=r["expires_tick"],
                        completed_tick=r["completed_tick"],
                        outcome_summary=r["outcome_summary"],
                    )
                    for r in q_rows
                ]

                d_row = conn.execute(
                    "SELECT * FROM dungeons WHERE world_id = ? ORDER BY id ASC LIMIT 1;",
                    (world_id,),
                ).fetchone()
                dungeon: Optional[DungeonData] = None
                if d_row is not None:
                    f_rows = conn.execute(
                        "SELECT * FROM dungeon_floors WHERE world_id = ? AND dungeon_id = ? ORDER BY floor_number ASC;",
                        (world_id, d_row["id"]),
                    ).fetchall()
                    floors = [
                        DungeonFloorData(
                            dungeon_id=fr["dungeon_id"],
                            floor_number=fr["floor_number"],
                            name=fr["name"],
                            theme_elements=json.loads(fr["theme_elements_json"]) if fr["theme_elements_json"] else [],
                            threat_rank=fr["threat_rank"],
                            environmental_effect=fr["environmental_effect"],
                            rooms=[DungeonRoomData(**rm) for rm in json.loads(fr["rooms_json"])] if fr["rooms_json"] else [],
                            explored_rooms=fr["explored_rooms"],
                            total_rooms=fr["total_rooms"],
                            exploration_pct=fr["exploration_pct"],
                            guardian_id=fr["guardian_id"],
                            guardian_name=fr["guardian_name"],
                            guardian_rank=fr["guardian_rank"],
                            guardian_defeated=bool(fr["guardian_defeated"]),
                            guardian_defeated_tick=fr["guardian_defeated_tick"],
                            guardian_victors=json.loads(fr["guardian_victors_json"]) if fr["guardian_victors_json"] else [],
                            minor_creatures_remaining=fr["minor_creatures_remaining"],
                            last_visited_tick=fr["last_visited_tick"],
                            unlocked=bool(fr["unlocked"]),
                        )
                        for fr in f_rows
                    ]
                    dungeon = DungeonData(
                        id=d_row["id"],
                        world_id=d_row["world_id"],
                        name=d_row["name"],
                        x=d_row["x"],
                        y=d_row["y"],
                        discovered=bool(d_row["discovered"]),
                        discovered_tick=d_row["discovered_tick"],
                        discovered_by_id=d_row["discovered_by_id"],
                        discovered_by_name=d_row["discovered_by_name"],
                        deepest_floor_reached=d_row["deepest_floor_reached"],
                        deepest_floor_cleared=d_row["deepest_floor_cleared"],
                        total_expeditions=d_row["total_expeditions"],
                        total_casualties=d_row["total_casualties"],
                        floors=floors,
                    )

                exp_rows = conn.execute(
                    "SELECT * FROM expeditions WHERE world_id = ? ORDER BY started_tick DESC, id ASC LIMIT 120;",
                    (world_id,),
                ).fetchall()
                expeditions = [
                    ExpeditionRecordData(
                        id=r["id"],
                        world_id=r["world_id"],
                        dungeon_id=r["dungeon_id"],
                        dungeon_name=r["dungeon_name"],
                        party_id=r["party_id"],
                        party_name=r["party_name"],
                        leader_name=r["leader_name"],
                        member_names=json.loads(r["member_names_json"]) if r["member_names_json"] else [],
                        floor_number=r["floor_number"],
                        floor_name=r["floor_name"],
                        started_tick=r["started_tick"],
                        ended_tick=r["ended_tick"],
                        outcome=r["outcome"],
                        rooms_mapped=r["rooms_mapped"],
                        casualties=r["casualties"],
                        loot_summary=r["loot_summary"],
                        notes=r["notes"],
                    )
                    for r in exp_rows
                ]

                c_rows = conn.execute(
                    "SELECT * FROM combat_records WHERE world_id = ? ORDER BY tick DESC, id ASC LIMIT ?;",
                    (world_id, MAX_STORED_COMBAT_RECORDS),
                ).fetchall()
                combat_records = [
                    CombatRecordData(
                        id=r["id"],
                        world_id=r["world_id"],
                        tick=r["tick"],
                        x=r["x"],
                        y=r["y"],
                        location_label=r["location_label"],
                        encounter_kind=r["encounter_kind"],
                        attacker_ids=json.loads(r["attacker_ids_json"]) if r["attacker_ids_json"] else [],
                        attacker_names=json.loads(r["attacker_names_json"]) if r["attacker_names_json"] else [],
                        defender_id=r["defender_id"],
                        defender_name=r["defender_name"],
                        defender_rank=r["defender_rank"],
                        rounds=r["rounds"],
                        outcome=r["outcome"],
                        damage_dealt=r["damage_dealt"],
                        damage_taken=r["damage_taken"],
                        casualties=json.loads(r["casualties_json"]) if r["casualties_json"] else [],
                        notable_spells=json.loads(r["notable_spells_json"]) if r["notable_spells_json"] else [],
                        notable_items=json.loads(r["notable_items_json"]) if r["notable_items_json"] else [],
                        loot_summary=r["loot_summary"],
                        summary=r["summary"],
                    )
                    for r in c_rows
                ]

                dip_rows = conn.execute(
                    "SELECT * FROM diplomatic_relations WHERE world_id = ? ORDER BY id ASC;",
                    (world_id,),
                ).fetchall()
                diplomacy = [
                    DiplomaticRelationData(
                        id=r["id"],
                        world_id=r["world_id"],
                        polity_a_id=r["polity_a_id"],
                        polity_a_name=r["polity_a_name"],
                        polity_b_id=r["polity_b_id"],
                        polity_b_name=r["polity_b_name"],
                        state=r["state"],
                        trust=r["trust"],
                        border_friction=r["border_friction"],
                        trade_volume=r["trade_volume"],
                        last_change_tick=r["last_change_tick"],
                        notes=r["notes"],
                    )
                    for r in dip_rows
                ]

                dis_rows = conn.execute(
                    "SELECT * FROM world_disasters WHERE world_id = ? ORDER BY started_tick DESC, id ASC;",
                    (world_id,),
                ).fetchall()
                disasters = [
                    WorldDisasterData(
                        id=r["id"],
                        world_id=r["world_id"],
                        disaster_type=r["disaster_type"],
                        name=r["name"],
                        x=r["x"],
                        y=r["y"],
                        radius=r["radius"],
                        severity=r["severity"],
                        started_tick=r["started_tick"],
                        duration_ticks=r["duration_ticks"],
                        ends_tick=r["ends_tick"],
                        status=r["status"],
                        trigger_reason=r["trigger_reason"],
                        impact_summary=r["impact_summary"],
                    )
                    for r in dis_rows
                ]
                return (
                    wildlife,
                    monsters,
                    parties,
                    quests,
                    dungeon,
                    expeditions,
                    combat_records,
                    diplomacy,
                    disasters,
                )
            finally:
                conn.close()

    def save_world_progress(
        self,
        world_id: str,
        current_tick: int,
        tiles: Optional[List[TileData]] = None,
        citizens: Optional[List[CitizenData]] = None,
        families: Optional[List[FamilyState]] = None,
        relationships: Optional[List[RelationshipState]] = None,
        mentorships: Optional[List[MentorshipState]] = None,
        settlements: Optional[List[SettlementData]] = None,
        buildings: Optional[List[BuildingData]] = None,
        farms: Optional[List[FarmPlotData]] = None,
        deleted_farm_ids: Optional[List[str]] = None,
        polities: Optional[List[PolityData]] = None,
        guilds: Optional[List[GuildData]] = None,
        items: Optional[List[ItemInstance]] = None,
        deleted_item_ids: Optional[List[str]] = None,
        trade_routes: Optional[List[TradeRouteData]] = None,
        caravans: Optional[List[CaravanData]] = None,
        market_transactions: Optional[List[MarketTransactionData]] = None,
        unclaimed_estates: Optional[List[UnclaimedEstateData]] = None,
        settlement_tech_records: Optional[Dict[str, List[SettlementTechRecord]]] = None,
        research_projects: Optional[List[ResearchProjectData]] = None,
        magitech_devices: Optional[List[MagitechDeviceData]] = None,
        historical_discoveries: Optional[List[HistoricalDiscoveryRecord]] = None,
        wildlife: Optional[List[WildlifeEntityData]] = None,
        deleted_wildlife_ids: Optional[List[str]] = None,
        monsters: Optional[List[MonsterEntityData]] = None,
        deleted_monster_ids: Optional[List[str]] = None,
        parties: Optional[List[AdventurerPartyData]] = None,
        deleted_party_ids: Optional[List[str]] = None,
        quests: Optional[List[QuestData]] = None,
        deleted_quest_ids: Optional[List[str]] = None,
        dungeon: Optional[DungeonData] = None,
        expeditions: Optional[List[ExpeditionRecordData]] = None,
        combat_records: Optional[List[CombatRecordData]] = None,
        diplomacy: Optional[List[DiplomaticRelationData]] = None,
        disasters: Optional[List[WorldDisasterData]] = None,
        deleted_disaster_ids: Optional[List[str]] = None,
        ecosystems_initialized: Optional[bool] = None,
        labyrinth_discovered: Optional[bool] = None,
        labyrinth_x: Optional[int] = None,
        labyrinth_y: Optional[int] = None,
        summary: Optional[WorldSummary] = None,
        simulation_hash: Optional[str] = None,
        log_event: bool = True,
        event_category: str = "SNAPSHOT",
        event_message: Optional[str] = None,
    ) -> Optional[Tuple[WorldMetadata, List[WorldEvent]]]:
        """
        Persist world progress transactionally. Pass subsets (dirty tiles/citizens/families/relationships/mentorships)
        for fast incremental autosaves, or full lists for manual snapshots.
        """
        now = utc_now_iso()
        with self._db.lock:
            conn = self._db.connect()
            try:
                with conn:
                    if summary is not None and simulation_hash is not None:
                        cur = conn.execute(
                            """
                            UPDATE worlds
                            SET current_tick = ?, last_autosave_tick = ?,
                                summary_json = ?, simulation_hash = ?, updated_at = ?
                            WHERE id = ?;
                            """,
                            (
                                current_tick,
                                current_tick,
                                summary.model_dump_json(),
                                simulation_hash,
                                now,
                                world_id,
                            ),
                        )
                    elif summary is not None:
                        cur = conn.execute(
                            """
                            UPDATE worlds
                            SET current_tick = ?, last_autosave_tick = ?,
                                summary_json = ?, updated_at = ?
                            WHERE id = ?;
                            """,
                            (current_tick, current_tick, summary.model_dump_json(), now, world_id),
                        )
                    else:
                        cur = conn.execute(
                            """
                            UPDATE worlds
                            SET current_tick = ?, last_autosave_tick = ?, updated_at = ?
                            WHERE id = ?;
                            """,
                            (current_tick, current_tick, now, world_id),
                        )
                    if cur.rowcount == 0:
                        return None

                    if tiles:
                        conn.executemany(
                            """
                            UPDATE tiles
                            SET moisture = ?, temperature = ?, aridity = ?,
                                fertility = ?, seasonal_condition = ?,
                                mana_reserve = ?, max_mana_reserve = ?,
                                freshwater_amount = ?, resource_amount = ?
                            WHERE world_id = ? AND x = ? AND y = ?;
                            """,
                            [
                                (
                                    t.moisture,
                                    t.temperature,
                                    t.aridity,
                                    t.fertility,
                                    t.seasonal_condition,
                                    t.mana_reserve if t.mana_reserve is not None else round(20.0 + t.mana_concentration * 80.0, 1),
                                    t.max_mana_reserve if t.max_mana_reserve is not None else round(20.0 + t.mana_concentration * 80.0, 1),
                                    t.freshwater_amount,
                                    t.resource_amount,
                                    world_id,
                                    t.x,
                                    t.y,
                                )
                                for t in tiles
                            ],
                        )

                    if citizens:
                        conn.executemany(
                            _CITIZEN_UPSERT_SQL,
                            [self._citizen_to_tuple(world_id, c) for c in citizens],
                        )
                        self._upsert_citizen_children_tables(conn, world_id, citizens)

                    if families:
                        conn.executemany(
                            """
                            INSERT OR REPLACE INTO families (
                                world_id, id, surname, species_id, founded_tick,
                                founder_a_id, founder_b_id, treasury_copper, household_reserves_json
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                            """,
                            [
                                (
                                    world_id,
                                    f.id,
                                    f.surname,
                                    f.species_id,
                                    f.founded_tick,
                                    f.founder_a_id,
                                    f.founder_b_id,
                                    f.treasury_copper,
                                    json.dumps(f.household_reserves),
                                )
                                for f in families
                            ],
                        )

                    if relationships:
                        conn.executemany(
                            """
                            INSERT OR REPLACE INTO relationships (
                                world_id, citizen_a_id, citizen_b_id,
                                familiarity, trust, friendship, respect, affection, rivalry,
                                family_bond, last_interaction_tick
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                            """,
                            [
                                (
                                    world_id,
                                    r.citizen_a_id,
                                    r.citizen_b_id,
                                    r.familiarity,
                                    r.trust,
                                    r.friendship,
                                    r.respect,
                                    r.affection,
                                    r.rivalry,
                                    r.family_bond,
                                    r.last_interaction_tick,
                                )
                                for r in relationships
                            ],
                        )

                    if mentorships:
                        conn.executemany(
                            """
                            INSERT OR REPLACE INTO mentorships (
                                world_id, mentor_id, student_id, skill_id,
                                sessions_count, started_tick, last_session_tick
                            ) VALUES (?, ?, ?, ?, ?, ?, ?);
                            """,
                            [
                                (
                                    world_id,
                                    m.mentor_id,
                                    m.student_id,
                                    m.skill_id,
                                    m.sessions_count,
                                    m.started_tick,
                                    m.last_session_tick,
                                )
                                for m in mentorships
                            ],
                        )

                    if settlements:
                        conn.executemany(
                            """
                            INSERT OR REPLACE INTO settlements (
                                world_id, id, name, tier, status, is_capital, x, y,
                                founded_tick, abandoned_tick, zero_pop_ticks, founder_ids_json,
                                polity_id, polity_name, governance_type, leader_id, leader_name,
                                council_ids_json, legitimacy, reserves_json, housing_capacity,
                                total_harvested, total_spoiled, shortage_ticks,
                                treasury_copper, currency_issuing, currency_accepted, currency_name,
                                minted_this_season, market_prices_json, trade_partner_ids_json,
                                production_counts_json,
                                mana_crystal_charge, mana_crystal_capacity, spell_archive_json,
                                discovered_tech_ids_json, active_rime_until_tick,
                                active_kiln_until_tick, active_irrigation_until_tick,
                                leadership_history_json, knowledge_archive_json, recent_history_json,
                                management_json
                            ) VALUES (
                                ?, ?, ?, ?, ?, ?, ?, ?,
                                ?, ?, ?, ?,
                                ?, ?, ?, ?, ?,
                                ?, ?, ?, ?,
                                ?, ?, ?,
                                ?, ?, ?, ?,
                                ?, ?, ?,
                                ?,
                                ?, ?, ?,
                                ?, ?,
                                ?, ?,
                                ?, ?, ?,
                                ?
                            );
                            """,
                            [
                                (
                                    world_id,
                                    s.id,
                                    s.name,
                                    s.tier,
                                    s.status,
                                    1 if s.is_capital else 0,
                                    s.x,
                                    s.y,
                                    s.founded_tick,
                                    s.abandoned_tick,
                                    s.zero_pop_ticks,
                                    json.dumps(s.founder_ids),
                                    s.polity_id,
                                    s.polity_name,
                                    s.governance_type,
                                    s.leader_id,
                                    s.leader_name,
                                    json.dumps(s.council_ids),
                                    s.legitimacy,
                                    s.reserves.model_dump_json(),
                                    s.housing_capacity,
                                    s.total_harvested,
                                    s.total_spoiled,
                                    s.shortage_ticks,
                                    s.treasury_copper,
                                    1 if s.currency_issuing else 0,
                                    1 if s.currency_accepted else 0,
                                    s.currency_name,
                                    s.minted_this_season,
                                    json.dumps(s.market_prices),
                                    json.dumps(s.trade_partner_ids),
                                    json.dumps(s.production_counts),
                                    s.mana_crystal_charge,
                                    s.mana_crystal_capacity,
                                    json.dumps(s.spell_archive),
                                    json.dumps(s.discovered_tech_ids),
                                    s.active_rime_until_tick,
                                    s.active_kiln_until_tick,
                                    s.active_irrigation_until_tick,
                                    json.dumps([e.model_dump() for e in s.leadership_history]),
                                    json.dumps([k.model_dump() for k in s.knowledge_archive]),
                                    json.dumps([h.model_dump() for h in s.recent_history]),
                                    s.management.model_dump_json(),
                                )
                                for s in settlements
                            ],
                        )

                    if buildings:
                        conn.executemany(
                            """
                            INSERT OR REPLACE INTO buildings (
                                world_id, id, settlement_id, building_type, name, x, y,
                                status, work_progress, work_required, condition, built_tick,
                                owner_citizen_id, player_ordered, materials_paid_json
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                            """,
                            [
                                (
                                    world_id,
                                    b.id,
                                    b.settlement_id,
                                    b.building_type,
                                    b.name,
                                    b.x,
                                    b.y,
                                    b.status,
                                    b.work_progress,
                                    b.work_required,
                                    b.condition,
                                    b.built_tick,
                                    b.owner_citizen_id,
                                    1 if b.player_ordered else 0,
                                    json.dumps(b.materials_paid) if b.materials_paid is not None else None,
                                )
                                for b in buildings
                            ],
                        )

                    if deleted_farm_ids:
                        conn.executemany(
                            "DELETE FROM farm_plots WHERE world_id = ? AND id = ?;",
                            [(world_id, fid) for fid in deleted_farm_ids],
                        )

                    if farms:
                        conn.executemany(
                            """
                            INSERT OR REPLACE INTO farm_plots (
                                world_id, id, settlement_id, x, y, crop_state,
                                growth_progress, watered_level, tended_ticks,
                                last_harvest_yield, total_harvested
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                            """,
                            [
                                (
                                    world_id,
                                    f.id,
                                    f.settlement_id,
                                    f.x,
                                    f.y,
                                    f.crop_state,
                                    f.growth_progress,
                                    f.watered_level,
                                    f.tended_ticks,
                                    f.last_harvest_yield,
                                    f.total_harvested,
                                )
                                for f in farms
                            ],
                        )

                    if polities:
                        conn.executemany(
                            """
                            INSERT OR REPLACE INTO polities (
                                world_id, id, name, polity_type, capital_settlement_id,
                                leader_id, leader_name, founded_tick, status, color,
                                member_settlement_ids_json, total_population
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                            """,
                            [
                                (
                                    world_id,
                                    p.id,
                                    p.name,
                                    p.polity_type,
                                    p.capital_settlement_id,
                                    p.leader_id,
                                    p.leader_name,
                                    p.founded_tick,
                                    p.status,
                                    p.color,
                                    json.dumps(p.member_settlement_ids),
                                    p.total_population,
                                )
                                for p in polities
                            ],
                        )

                    if guilds:
                        conn.executemany(
                            """
                            INSERT OR REPLACE INTO guilds (
                                world_id, id, name, guild_type, guild_type_name, purpose,
                                home_settlement_id, home_settlement_name, leader_id, leader_name,
                                founded_tick, guild_rank, reputation, treasury_copper,
                                shared_reserves_json, member_count,
                                members_json, activity_log_json
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                            """,
                            [
                                (
                                    world_id,
                                    g.id,
                                    g.name,
                                    g.guild_type,
                                    g.guild_type_name,
                                    g.purpose,
                                    g.home_settlement_id,
                                    g.home_settlement_name,
                                    g.leader_id,
                                    g.leader_name,
                                    g.founded_tick,
                                    g.guild_rank,
                                    g.reputation,
                                    g.treasury_copper,
                                    json.dumps(g.shared_reserves),
                                    g.member_count,
                                    json.dumps([m.model_dump() for m in g.members]),
                                    json.dumps([a.model_dump() for a in g.activity_log]),
                                )
                                for g in guilds
                            ],
                        )

                    if deleted_item_ids:
                        conn.executemany(
                            "DELETE FROM items WHERE world_id = ? AND id = ?;",
                            [(world_id, iid) for iid in deleted_item_ids],
                        )

                    if items:
                        conn.executemany(
                            """
                            INSERT OR REPLACE INTO items (
                                world_id, id, template_id, name, category, equip_slot, icon,
                                materials_json, creator_id, creator_name, created_settlement_id,
                                created_settlement_name, created_tick, quality, original_quality,
                                rarity, durability, max_durability, repairs_count,
                                owner_type, owner_id, location_x, location_y, value_copper,
                                functional_bonuses_json, reserved_combat_stats_json,
                                enchantment_id, enchantment_name, enchantment_bonuses_json,
                                cultural_significance, generations_held,
                                artifact_title, is_heirloom, provenance_json
                            ) VALUES (
                                ?, ?, ?, ?, ?, ?, ?,
                                ?, ?, ?, ?,
                                ?, ?, ?, ?,
                                ?, ?, ?, ?,
                                ?, ?, ?, ?, ?,
                                ?, ?,
                                ?, ?, ?,
                                ?, ?,
                                ?, ?, ?
                            );
                            """,
                            [
                                (
                                    world_id,
                                    it.id,
                                    it.template_id,
                                    it.name,
                                    it.category,
                                    it.equip_slot,
                                    it.icon,
                                    json.dumps(it.materials),
                                    it.creator_id,
                                    it.creator_name,
                                    it.created_settlement_id,
                                    it.created_settlement_name,
                                    it.created_tick,
                                    it.quality,
                                    it.original_quality,
                                    it.rarity,
                                    it.durability,
                                    it.max_durability,
                                    it.repairs_count,
                                    it.owner_type,
                                    it.owner_id,
                                    it.location_x,
                                    it.location_y,
                                    it.value_copper,
                                    json.dumps(it.functional_bonuses),
                                    json.dumps(it.reserved_combat_stats),
                                    it.enchantment_id,
                                    it.enchantment_name,
                                    json.dumps(it.enchantment_bonuses),
                                    it.cultural_significance,
                                    it.generations_held,
                                    it.artifact_title,
                                    1 if it.is_heirloom else 0,
                                    json.dumps([p.model_dump() for p in it.provenance]),
                                )
                                for it in items
                            ],
                        )

                    if trade_routes:
                        conn.executemany(
                            """
                            INSERT OR REPLACE INTO trade_routes (
                                world_id, id, settlement_a_id, settlement_a_name,
                                settlement_b_id, settlement_b_name, ax, ay, bx, by,
                                distance, trips_completed, total_goods_moved, total_copper_volume,
                                primary_goods_json, agreement_active, established_tick, last_trip_tick
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                            """,
                            [
                                (
                                    world_id,
                                    r.id,
                                    r.settlement_a_id,
                                    r.settlement_a_name,
                                    r.settlement_b_id,
                                    r.settlement_b_name,
                                    r.ax,
                                    r.ay,
                                    r.bx,
                                    r.by,
                                    r.distance,
                                    r.trips_completed,
                                    r.total_goods_moved,
                                    r.total_copper_volume,
                                    json.dumps(r.primary_goods),
                                    1 if r.agreement_active else 0,
                                    r.established_tick,
                                    r.last_trip_tick,
                                )
                                for r in trade_routes
                            ],
                        )

                    if caravans:
                        conn.executemany(
                            """
                            INSERT OR REPLACE INTO caravans (
                                world_id, id, merchant_id, merchant_name,
                                origin_settlement_id, origin_name,
                                destination_settlement_id, destination_name,
                                x, y, dest_x, dest_y, status, cargo_json,
                                purse_copper, departed_tick, expected_profit_copper
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                            """,
                            [
                                (
                                    world_id,
                                    cv.id,
                                    cv.merchant_id,
                                    cv.merchant_name,
                                    cv.origin_settlement_id,
                                    cv.origin_name,
                                    cv.destination_settlement_id,
                                    cv.destination_name,
                                    cv.x,
                                    cv.y,
                                    cv.dest_x,
                                    cv.dest_y,
                                    cv.status,
                                    json.dumps(cv.cargo),
                                    cv.purse_copper,
                                    cv.departed_tick,
                                    cv.expected_profit_copper,
                                )
                                for cv in caravans
                            ],
                        )

                    if market_transactions:
                        conn.executemany(
                            """
                            INSERT INTO market_transactions (
                                world_id, tick, settlement_id, settlement_name, kind,
                                actor_id, actor_name, commodity_or_item, quantity,
                                copper_amount, summary
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                            """,
                            [
                                (
                                    world_id,
                                    tx.tick,
                                    tx.settlement_id,
                                    tx.settlement_name,
                                    tx.kind,
                                    tx.actor_id,
                                    tx.actor_name,
                                    tx.commodity_or_item,
                                    tx.quantity,
                                    tx.copper_amount,
                                    tx.summary,
                                )
                                for tx in market_transactions[-MAX_STORED_MARKET_TRANSACTIONS:]
                            ],
                        )
                        conn.execute(
                            """
                            DELETE FROM market_transactions
                            WHERE world_id = ? AND id NOT IN (
                                SELECT id FROM market_transactions
                                WHERE world_id = ?
                                ORDER BY id DESC
                                LIMIT ?
                            );
                            """,
                            (world_id, world_id, MAX_STORED_MARKET_TRANSACTIONS),
                        )

                    if unclaimed_estates:
                        conn.executemany(
                            """
                            INSERT OR REPLACE INTO unclaimed_estates (
                                world_id, id, deceased_citizen_id, deceased_name, death_tick,
                                copper_balance, item_ids_json, materials_json, x, y, status
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                            """,
                            [
                                (
                                    world_id,
                                    ue.id,
                                    ue.deceased_citizen_id,
                                    ue.deceased_name,
                                    ue.death_tick,
                                    ue.copper_balance,
                                    json.dumps(ue.item_ids),
                                    json.dumps(ue.materials),
                                    ue.x,
                                    ue.y,
                                    ue.status,
                                )
                                for ue in unclaimed_estates
                            ],
                        )

                    if settlement_tech_records:
                        st_rows = []
                        for sid, recs in settlement_tech_records.items():
                            for rec in recs:
                                st_rows.append(
                                    (
                                        world_id,
                                        sid,
                                        rec.tech_id,
                                        rec.name,
                                        rec.track,
                                        rec.discovered_tick,
                                        rec.discovered_by_id,
                                        rec.discovered_by_name,
                                        rec.source,
                                    )
                                )
                        if st_rows:
                            conn.executemany(
                                """
                                INSERT OR REPLACE INTO settlement_technologies (
                                    world_id, settlement_id, tech_id, name, track,
                                    discovered_tick, discovered_by_id, discovered_by_name, source
                                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                                """,
                                st_rows,
                            )

                    if research_projects:
                        conn.executemany(
                            """
                            INSERT OR REPLACE INTO research_projects (
                                world_id, id, settlement_id, settlement_name, target_kind,
                                target_id, target_name, track, progress, required_progress,
                                lead_citizen_id, lead_citizen_name, contributors_count,
                                started_tick, completed_tick, status
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                            """,
                            [
                                (
                                    world_id,
                                    rp.id,
                                    rp.settlement_id,
                                    rp.settlement_name,
                                    rp.target_kind,
                                    rp.target_id,
                                    rp.target_name,
                                    rp.track,
                                    rp.progress,
                                    rp.required_progress,
                                    rp.lead_citizen_id,
                                    rp.lead_citizen_name,
                                    rp.contributors_count,
                                    rp.started_tick,
                                    rp.completed_tick,
                                    rp.status,
                                )
                                for rp in research_projects
                            ],
                        )

                    if magitech_devices:
                        conn.executemany(
                            """
                            INSERT OR REPLACE INTO magitech_devices (
                                world_id, id, settlement_id, settlement_name, device_type,
                                name, status, mana_upkeep_season, installed_tick,
                                cycles_operated, last_powered_tick
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                            """,
                            [
                                (
                                    world_id,
                                    md.id,
                                    md.settlement_id,
                                    md.settlement_name,
                                    md.device_type,
                                    md.name,
                                    md.status,
                                    md.mana_upkeep_season,
                                    md.installed_tick,
                                    md.cycles_operated,
                                    md.last_powered_tick,
                                )
                                for md in magitech_devices
                            ],
                        )

                    if historical_discoveries:
                        conn.executemany(
                            """
                            INSERT OR REPLACE INTO historical_discoveries (
                                world_id, id, kind, ref_id, name, discoverer_id,
                                discoverer_name, settlement_id, settlement_name,
                                tick, currently_preserved, details
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                            """,
                            [
                                (
                                    world_id,
                                    hd.id,
                                    hd.kind,
                                    hd.ref_id,
                                    hd.name,
                                    hd.discoverer_id,
                                    hd.discoverer_name,
                                    hd.settlement_id,
                                    hd.settlement_name,
                                    hd.tick,
                                    1 if hd.currently_preserved else 0,
                                    hd.details,
                                )
                                for hd in historical_discoveries
                            ],
                        )

                    if ecosystems_initialized is not None:
                        conn.execute(
                            """
                            UPDATE worlds
                            SET ecosystems_initialized = ?,
                                labyrinth_discovered = COALESCE(?, labyrinth_discovered),
                                labyrinth_x = COALESCE(?, labyrinth_x),
                                labyrinth_y = COALESCE(?, labyrinth_y)
                            WHERE id = ?;
                            """,
                            (
                                1 if ecosystems_initialized else 0,
                                (1 if labyrinth_discovered else 0) if labyrinth_discovered is not None else None,
                                labyrinth_x,
                                labyrinth_y,
                                world_id,
                            ),
                        )

                    if deleted_wildlife_ids:
                        conn.executemany(
                            "DELETE FROM wildlife_entities WHERE world_id = ? AND id = ?;",
                            [(world_id, wid) for wid in deleted_wildlife_ids],
                        )

                    if wildlife:
                        conn.executemany(
                            """
                            INSERT OR REPLACE INTO wildlife_entities (
                                world_id, id, species_id, name, diet, x, y, home_x, home_y,
                                group_size, max_group_size, health, max_health, level,
                                threat_rank, hunger, age_days, status, last_repro_tick, color
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                            """,
                            [
                                (
                                    world_id,
                                    w.id,
                                    w.species_id,
                                    w.name,
                                    w.diet,
                                    w.x,
                                    w.y,
                                    w.home_x,
                                    w.home_y,
                                    w.group_size,
                                    w.max_group_size,
                                    w.health,
                                    w.max_health,
                                    w.level,
                                    w.threat_rank,
                                    w.hunger,
                                    w.age_days,
                                    w.status,
                                    w.last_repro_tick,
                                    w.color,
                                )
                                for w in wildlife
                            ],
                        )

                    if deleted_monster_ids:
                        conn.executemany(
                            "DELETE FROM monsters WHERE world_id = ? AND id = ?;",
                            [(world_id, mid) for mid in deleted_monster_ids],
                        )

                    if monsters:
                        conn.executemany(
                            """
                            INSERT OR REPLACE INTO monsters (
                                world_id, id, species_id, name, category, threat_rank, level,
                                x, y, home_x, home_y, health, max_health, mana, max_mana,
                                attack, defense, magic_power, agility, elemental_affinity,
                                abilities_json, territory_radius, aggression, status,
                                is_unique_guardian, dungeon_id, floor_number, age_days,
                                kills_count, defeated_tick, defeated_by_json, color
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                            """,
                            [
                                (
                                    world_id,
                                    m.id,
                                    m.species_id,
                                    m.name,
                                    m.category,
                                    m.threat_rank,
                                    m.level,
                                    m.x,
                                    m.y,
                                    m.home_x,
                                    m.home_y,
                                    m.health,
                                    m.max_health,
                                    m.mana,
                                    m.max_mana,
                                    m.attack,
                                    m.defense,
                                    m.magic_power,
                                    m.agility,
                                    m.elemental_affinity,
                                    json.dumps(m.abilities),
                                    m.territory_radius,
                                    m.aggression,
                                    m.status,
                                    1 if m.is_unique_guardian else 0,
                                    m.dungeon_id,
                                    m.floor_number,
                                    m.age_days,
                                    m.kills_count,
                                    m.defeated_tick,
                                    json.dumps(m.defeated_by_names),
                                    m.color,
                                )
                                for m in monsters
                            ],
                        )

                    if deleted_party_ids:
                        conn.executemany(
                            "DELETE FROM adventurer_parties WHERE world_id = ? AND id = ?;",
                            [(world_id, pid) for pid in deleted_party_ids],
                        )

                    if parties:
                        conn.executemany(
                            """
                            INSERT OR REPLACE INTO adventurer_parties (
                                world_id, id, name, guild_id, guild_name, leader_id, leader_name,
                                member_ids_json, member_names_json, x, y, home_settlement_id,
                                target_x, target_y, active_quest_id, dungeon_id, current_floor,
                                status, provisions_food, provisions_water, provisions_salve,
                                loot_copper, loot_materials_json, party_rank, formed_tick,
                                expeditions_completed, retreat_reason
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                            """,
                            [
                                (
                                    world_id,
                                    p.id,
                                    p.name,
                                    p.guild_id,
                                    p.guild_name,
                                    p.leader_id,
                                    p.leader_name,
                                    json.dumps(p.member_ids),
                                    json.dumps(p.member_names),
                                    p.x,
                                    p.y,
                                    p.home_settlement_id,
                                    p.target_x,
                                    p.target_y,
                                    p.active_quest_id,
                                    p.dungeon_id,
                                    p.current_floor,
                                    p.status,
                                    p.provisions_food,
                                    p.provisions_water,
                                    p.provisions_salve,
                                    p.loot_copper,
                                    json.dumps(p.loot_materials),
                                    p.party_rank,
                                    p.formed_tick,
                                    p.expeditions_completed,
                                    p.retreat_reason,
                                )
                                for p in parties
                            ],
                        )

                    if deleted_quest_ids:
                        conn.executemany(
                            "DELETE FROM quests WHERE world_id = ? AND id = ?;",
                            [(world_id, qid) for qid in deleted_quest_ids],
                        )

                    if quests:
                        conn.executemany(
                            """
                            INSERT OR REPLACE INTO quests (
                                world_id, id, quest_type, title, description, rank,
                                issuer_type, issuer_id, issuer_name, guild_id,
                                target_x, target_y, target_entity_id, target_resource,
                                target_amount, target_floor, escrow_copper, escrow_item_ids_json,
                                status, assigned_party_id, assigned_citizen_ids_json,
                                created_tick, expires_tick, completed_tick, outcome_summary
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                            """,
                            [
                                (
                                    world_id,
                                    q.id,
                                    q.quest_type,
                                    q.title,
                                    q.description,
                                    q.rank,
                                    q.issuer_type,
                                    q.issuer_id,
                                    q.issuer_name,
                                    q.guild_id,
                                    q.target_x,
                                    q.target_y,
                                    q.target_entity_id,
                                    q.target_resource,
                                    q.target_amount,
                                    q.target_floor,
                                    q.escrow_copper,
                                    json.dumps(q.escrow_item_ids),
                                    q.status,
                                    q.assigned_party_id,
                                    json.dumps(q.assigned_citizen_ids),
                                    q.created_tick,
                                    q.expires_tick,
                                    q.completed_tick,
                                    q.outcome_summary,
                                )
                                for q in quests
                            ],
                        )

                    if dungeon is not None:
                        conn.execute(
                            """
                            INSERT OR REPLACE INTO dungeons (
                                world_id, id, name, x, y, discovered, discovered_tick,
                                discovered_by_id, discovered_by_name, deepest_floor_reached,
                                deepest_floor_cleared, total_expeditions, total_casualties
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                            """,
                            (
                                world_id,
                                dungeon.id,
                                dungeon.name,
                                dungeon.x,
                                dungeon.y,
                                1 if dungeon.discovered else 0,
                                dungeon.discovered_tick,
                                dungeon.discovered_by_id,
                                dungeon.discovered_by_name,
                                dungeon.deepest_floor_reached,
                                dungeon.deepest_floor_cleared,
                                dungeon.total_expeditions,
                                dungeon.total_casualties,
                            ),
                        )
                        if dungeon.floors:
                            conn.executemany(
                                """
                                INSERT OR REPLACE INTO dungeon_floors (
                                    world_id, dungeon_id, floor_number, name, theme_elements_json,
                                    threat_rank, environmental_effect, rooms_json, explored_rooms,
                                    total_rooms, exploration_pct, guardian_id, guardian_name,
                                    guardian_rank, guardian_defeated, guardian_defeated_tick,
                                    guardian_victors_json, minor_creatures_remaining,
                                    last_visited_tick, unlocked
                                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                                """,
                                [
                                    (
                                        world_id,
                                        dungeon.id,
                                        fl.floor_number,
                                        fl.name,
                                        json.dumps(fl.theme_elements),
                                        fl.threat_rank,
                                        fl.environmental_effect,
                                        json.dumps([rm.model_dump() for rm in fl.rooms]),
                                        fl.explored_rooms,
                                        fl.total_rooms,
                                        fl.exploration_pct,
                                        fl.guardian_id,
                                        fl.guardian_name,
                                        fl.guardian_rank,
                                        1 if fl.guardian_defeated else 0,
                                        fl.guardian_defeated_tick,
                                        json.dumps(fl.guardian_victors),
                                        fl.minor_creatures_remaining,
                                        fl.last_visited_tick,
                                        1 if fl.unlocked else 0,
                                    )
                                    for fl in dungeon.floors
                                ],
                            )

                    if expeditions:
                        conn.executemany(
                            """
                            INSERT OR REPLACE INTO expeditions (
                                world_id, id, dungeon_id, dungeon_name, party_id, party_name,
                                leader_name, member_names_json, floor_number, floor_name,
                                started_tick, ended_tick, outcome, rooms_mapped, casualties,
                                loot_summary, notes
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                            """,
                            [
                                (
                                    world_id,
                                    ex.id,
                                    ex.dungeon_id,
                                    ex.dungeon_name,
                                    ex.party_id,
                                    ex.party_name,
                                    ex.leader_name,
                                    json.dumps(ex.member_names),
                                    ex.floor_number,
                                    ex.floor_name,
                                    ex.started_tick,
                                    ex.ended_tick,
                                    ex.outcome,
                                    ex.rooms_mapped,
                                    ex.casualties,
                                    ex.loot_summary,
                                    ex.notes,
                                )
                                for ex in expeditions
                            ],
                        )

                    if combat_records:
                        conn.executemany(
                            """
                            INSERT OR REPLACE INTO combat_records (
                                world_id, id, tick, x, y, location_label, encounter_kind,
                                attacker_ids_json, attacker_names_json, defender_id,
                                defender_name, defender_rank, rounds, outcome,
                                damage_dealt, damage_taken, casualties_json,
                                notable_spells_json, notable_items_json, loot_summary, summary
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                            """,
                            [
                                (
                                    world_id,
                                    cr.id,
                                    cr.tick,
                                    cr.x,
                                    cr.y,
                                    cr.location_label,
                                    cr.encounter_kind,
                                    json.dumps(cr.attacker_ids),
                                    json.dumps(cr.attacker_names),
                                    cr.defender_id,
                                    cr.defender_name,
                                    cr.defender_rank,
                                    cr.rounds,
                                    cr.outcome,
                                    cr.damage_dealt,
                                    cr.damage_taken,
                                    json.dumps(cr.casualties),
                                    json.dumps(cr.notable_spells),
                                    json.dumps(cr.notable_items),
                                    cr.loot_summary,
                                    cr.summary,
                                )
                                for cr in combat_records[-MAX_STORED_COMBAT_RECORDS:]
                            ],
                        )
                        conn.execute(
                            """
                            DELETE FROM combat_records
                            WHERE world_id = ? AND id NOT IN (
                                SELECT id FROM combat_records
                                WHERE world_id = ?
                                ORDER BY tick DESC, id DESC
                                LIMIT ?
                            );
                            """,
                            (world_id, world_id, MAX_STORED_COMBAT_RECORDS),
                        )

                    if diplomacy:
                        conn.executemany(
                            """
                            INSERT OR REPLACE INTO diplomatic_relations (
                                world_id, id, polity_a_id, polity_a_name, polity_b_id,
                                polity_b_name, state, trust, border_friction, trade_volume,
                                last_change_tick, notes
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                            """,
                            [
                                (
                                    world_id,
                                    dr.id,
                                    dr.polity_a_id,
                                    dr.polity_a_name,
                                    dr.polity_b_id,
                                    dr.polity_b_name,
                                    dr.state,
                                    dr.trust,
                                    dr.border_friction,
                                    dr.trade_volume,
                                    dr.last_change_tick,
                                    dr.notes,
                                )
                                for dr in diplomacy
                            ],
                        )

                    if deleted_disaster_ids:
                        conn.executemany(
                            "DELETE FROM world_disasters WHERE world_id = ? AND id = ?;",
                            [(world_id, did) for did in deleted_disaster_ids],
                        )

                    if disasters:
                        conn.executemany(
                            """
                            INSERT OR REPLACE INTO world_disasters (
                                world_id, id, disaster_type, name, x, y, radius, severity,
                                started_tick, duration_ticks, ends_tick, status,
                                trigger_reason, impact_summary
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                            """,
                            [
                                (
                                    world_id,
                                    ds.id,
                                    ds.disaster_type,
                                    ds.name,
                                    ds.x,
                                    ds.y,
                                    ds.radius,
                                    ds.severity,
                                    ds.started_tick,
                                    ds.duration_ticks,
                                    ds.ends_tick,
                                    ds.status,
                                    ds.trigger_reason,
                                    ds.impact_summary,
                                )
                                for ds in disasters
                            ],
                        )

                    if log_event:
                        msg = event_message or f"World state archived to SQLite at tick {current_tick}."
                        conn.execute(
                            """
                            INSERT INTO world_events (world_id, tick, category, message, created_at)
                            VALUES (?, ?, ?, ?, ?);
                            """,
                            (world_id, current_tick, event_category, msg, now),
                        )
                row = conn.execute("SELECT * FROM worlds WHERE id = ?;", (world_id,)).fetchone()
                metadata = self._row_to_metadata(row)
            finally:
                conn.close()
        return metadata, self.get_events(world_id)

    def add_events_with_ticks(
        self, world_id: str, events_to_log: List[Tuple[int, str, str]]
    ) -> List[WorldEvent]:
        if not events_to_log:
            return self.get_events(world_id)
        now = utc_now_iso()
        with self._db.lock:
            conn = self._db.connect()
            try:
                with conn:
                    conn.executemany(
                        """
                        INSERT INTO world_events (world_id, tick, category, message, source_kind, created_at)
                        VALUES (?, ?, ?, ?, ?, ?);
                        """,
                        [
                            (
                                world_id,
                                tick,
                                cat,
                                msg,
                                "intervention"
                                if (cat == "INTERVENTION" or msg.startswith("[INTERVENTION]"))
                                else "organic",
                                now,
                            )
                            for tick, cat, msg in events_to_log
                        ],
                    )
            finally:
                conn.close()
        return self.get_events(world_id)

    def add_events_bulk(
        self, world_id: str, tick: int, events_to_log: List[Tuple[str, str]]
    ) -> List[WorldEvent]:
        if not events_to_log:
            return self.get_events(world_id)
        return self.add_events_with_ticks(
            world_id, [(tick, cat, msg) for cat, msg in events_to_log]
        )

    def add_event(self, world_id: str, tick: int, category: str, message: str) -> List[WorldEvent]:
        return self.add_events_bulk(world_id, tick, [(category, message)])

    def delete_world(self, world_id: str) -> bool:
        with self._db.lock:
            conn = self._db.connect()
            try:
                with conn:
                    cur = conn.execute("DELETE FROM worlds WHERE id = ?;", (world_id,))
                    return cur.rowcount > 0
            finally:
                conn.close()

    # ---- v0.9 Otherworld, Observer Interventions, Chronicles, Hall of Legends & Sanctuary Wards ----

    def load_rivalry(self, world_id: str) -> RivalryData:
        with self._db.lock:
            conn = self._db.connect()
            try:
                row = conn.execute("SELECT rivalry_json FROM worlds WHERE id = ?;", (world_id,)).fetchone()
                return RivalryData(**json.loads(row["rivalry_json"] or "{}")) if row else RivalryData()
            finally:
                conn.close()

    def save_rivalry(self, world_id: str, state: RivalryData) -> None:
        with self._db.lock:
            conn = self._db.connect()
            try:
                with conn:
                    conn.execute("UPDATE worlds SET rivalry_json = ? WHERE id = ?;", (state.model_dump_json(), world_id))
            finally:
                conn.close()

    def load_goal(self, world_id: str) -> GoalData:
        with self._db.lock:
            conn = self._db.connect()
            try:
                row = conn.execute("SELECT goal_json FROM worlds WHERE id = ?;", (world_id,)).fetchone()
                return GoalData(**json.loads(row["goal_json"] or "{}")) if row else GoalData()
            finally:
                conn.close()

    def save_goal(self, world_id: str, state: GoalData) -> None:
        with self._db.lock:
            conn = self._db.connect()
            try:
                with conn:
                    conn.execute("UPDATE worlds SET goal_json = ? WHERE id = ?;", (state.model_dump_json(), world_id))
            finally:
                conn.close()

    def update_otherworld_flags(
        self,
        world_id: str,
        otherworld_enabled: Optional[bool] = None,
        observer_mode: Optional[str] = None,
        intervention_count: Optional[int] = None,
    ) -> WorldMetadata:
        now = utc_now_iso()
        with self._db.lock:
            conn = self._db.connect()
            try:
                with conn:
                    conn.execute(
                        """
                        UPDATE worlds
                        SET otherworld_enabled = COALESCE(?, otherworld_enabled),
                            observer_mode = COALESCE(?, observer_mode),
                            intervention_count = COALESCE(?, intervention_count),
                            updated_at = ?
                        WHERE id = ?;
                        """,
                        (
                            (1 if otherworld_enabled else 0) if otherworld_enabled is not None else None,
                            observer_mode,
                            intervention_count,
                            now,
                            world_id,
                        ),
                    )
                row = conn.execute("SELECT * FROM worlds WHERE id = ?;", (world_id,)).fetchone()
                return self._row_to_metadata(row)
            finally:
                conn.close()

    def load_otherworld_records(
        self, world_id: str
    ) -> Tuple[
        List[ObserverInterventionData],
        List[ChronicleEntryData],
        List[HallOfLegendsEntryData],
        Dict[str, SanctuaryWardData],
    ]:
        with self._db.lock:
            conn = self._db.connect()
            try:
                i_rows = conn.execute(
                    "SELECT * FROM observer_interventions WHERE world_id = ? ORDER BY tick DESC, id DESC LIMIT 250;",
                    (world_id,),
                ).fetchall()
                interventions = [
                    ObserverInterventionData(
                        id=r["id"],
                        world_id=r["world_id"],
                        tick=r["tick"],
                        intervention_type=r["intervention_type"],
                        target_type=r["target_type"],
                        target_id=r["target_id"],
                        x=r["x"],
                        y=r["y"],
                        parameters=json.loads(r["parameters_json"]) if r["parameters_json"] else {},
                        effect_summary=r["effect_summary"],
                        ledger_delta=json.loads(r["ledger_delta_json"]) if r["ledger_delta_json"] else {},
                        created_at=r["created_at"],
                    )
                    for r in i_rows
                ]
                c_rows = conn.execute(
                    "SELECT * FROM chronicle_entries WHERE world_id = ? ORDER BY end_tick DESC, id DESC LIMIT 60;",
                    (world_id,),
                ).fetchall()
                chronicles = [
                    ChronicleEntryData(
                        id=r["id"],
                        world_id=r["world_id"],
                        scope=r["scope"],
                        style=r["style"],
                        narrator_mode=r["narrator_mode"],
                        model_name=r["model_name"],
                        title=r["title"],
                        start_tick=r["start_tick"],
                        end_tick=r["end_tick"],
                        subject_id=r["subject_id"],
                        subject_name=r["subject_name"],
                        source_fact_hash=r["source_fact_hash"],
                        deterministic_text=r["deterministic_text"],
                        narrative_text=r["narrative_text"],
                        contains_interventions=bool(r["contains_interventions"]),
                        created_at=r["created_at"],
                    )
                    for r in c_rows
                ]
                h_rows = conn.execute(
                    "SELECT * FROM hall_of_legends_entries WHERE world_id = ? ORDER BY category ASC, score DESC, id ASC;",
                    (world_id,),
                ).fetchall()
                hall_entries = [
                    HallOfLegendsEntryData(
                        id=r["id"],
                        world_id=r["world_id"],
                        category=r["category"],
                        entity_type=r["entity_type"],
                        entity_id=r["entity_id"],
                        name=r["name"],
                        subtitle=r["subtitle"],
                        score=float(r["score"]),
                        achieved_tick=r["achieved_tick"],
                        origin_purity=r["origin_purity"],
                        life_status=r["life_status"],
                        summary=r["summary"],
                        details=json.loads(r["details_json"]) if r["details_json"] else {},
                    )
                    for r in h_rows
                ]
                s_rows = conn.execute(
                    "SELECT * FROM sanctuary_wards WHERE world_id = ? ORDER BY started_tick ASC, id ASC;",
                    (world_id,),
                ).fetchall()
                wards = {
                    r["id"]: SanctuaryWardData(
                        id=r["id"],
                        world_id=r["world_id"],
                        x=r["x"],
                        y=r["y"],
                        radius=r["radius"],
                        started_tick=r["started_tick"],
                        expires_tick=r["expires_tick"],
                        label=r["label"],
                    )
                    for r in s_rows
                }
                return interventions, chronicles, hall_entries, wards
            finally:
                conn.close()

    def save_intervention(self, item: ObserverInterventionData) -> None:
        with self._db.lock:
            conn = self._db.connect()
            try:
                with conn:
                    conn.execute(
                        """
                        INSERT OR REPLACE INTO observer_interventions (
                            world_id, id, tick, intervention_type, target_type, target_id,
                            x, y, parameters_json, effect_summary, ledger_delta_json, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                        """,
                        (
                            item.world_id,
                            item.id,
                            item.tick,
                            item.intervention_type,
                            item.target_type,
                            item.target_id,
                            item.x,
                            item.y,
                            json.dumps(item.parameters),
                            item.effect_summary,
                            json.dumps(item.ledger_delta),
                            item.created_at or utc_now_iso(),
                        ),
                    )
            finally:
                conn.close()

    def save_chronicle_entry(self, entry: ChronicleEntryData) -> None:
        with self._db.lock:
            conn = self._db.connect()
            try:
                with conn:
                    conn.execute(
                        """
                        INSERT OR REPLACE INTO chronicle_entries (
                            world_id, id, scope, style, narrator_mode, model_name, title,
                            start_tick, end_tick, subject_id, subject_name, source_fact_hash,
                            deterministic_text, narrative_text, contains_interventions, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                        """,
                        (
                            entry.world_id,
                            entry.id,
                            entry.scope,
                            entry.style,
                            entry.narrator_mode,
                            entry.model_name,
                            entry.title,
                            entry.start_tick,
                            entry.end_tick,
                            entry.subject_id,
                            entry.subject_name,
                            entry.source_fact_hash,
                            entry.deterministic_text,
                            entry.narrative_text,
                            1 if entry.contains_interventions else 0,
                            entry.created_at or utc_now_iso(),
                        ),
                    )
            finally:
                conn.close()

    def save_hall_of_legends(
        self, world_id: str, entries: List[HallOfLegendsEntryData]
    ) -> None:
        with self._db.lock:
            conn = self._db.connect()
            try:
                with conn:
                    conn.execute("DELETE FROM hall_of_legends_entries WHERE world_id = ?;", (world_id,))
                    if entries:
                        conn.executemany(
                            """
                            INSERT OR REPLACE INTO hall_of_legends_entries (
                                world_id, id, category, entity_type, entity_id, name, subtitle,
                                score, achieved_tick, origin_purity, life_status, summary, details_json
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                            """,
                            [
                                (
                                    world_id,
                                    e.id,
                                    e.category,
                                    e.entity_type,
                                    e.entity_id,
                                    e.name,
                                    e.subtitle,
                                    e.score,
                                    e.achieved_tick,
                                    e.origin_purity,
                                    e.life_status,
                                    e.summary,
                                    json.dumps(e.details),
                                )
                                for e in entries
                            ],
                        )
            finally:
                conn.close()

    def save_sanctuary_wards(
        self, world_id: str, wards: Iterable[SanctuaryWardData]
    ) -> None:
        ward_list = list(wards)
        with self._db.lock:
            conn = self._db.connect()
            try:
                with conn:
                    conn.execute("DELETE FROM sanctuary_wards WHERE world_id = ?;", (world_id,))
                    if ward_list:
                        conn.executemany(
                            """
                            INSERT OR REPLACE INTO sanctuary_wards (
                                world_id, id, x, y, radius, started_tick, expires_tick, label
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?);
                            """,
                            [
                                (
                                    world_id,
                                    w.id,
                                    w.x,
                                    w.y,
                                    w.radius,
                                    w.started_tick,
                                    w.expires_tick,
                                    w.label,
                                )
                                for w in ward_list
                            ],
                        )
            finally:
                conn.close()

    @property
    def db(self) -> Database:
        return self._db

    def search_events(
        self,
        world_id: str,
        query: Optional[str] = None,
        category: Optional[str] = None,
        source_kind: Optional[str] = None,
        min_tick: Optional[int] = None,
        max_tick: Optional[int] = None,
        page: int = 1,
        limit: int = 50,
    ) -> Tuple[List[WorldEvent], int]:
        """Full persisted historical event search across SQLite world_events with composite index support."""
        clauses = ["world_id = ?"]
        params: List[object] = [world_id]
        if query and query.strip():
            clauses.append("(LOWER(message) LIKE ? OR LOWER(category) LIKE ?)")
            pat = f"%{query.strip().lower()}%"
            params.extend([pat, pat])
        if category and category != "ALL":
            clauses.append("category = ?")
            params.append(category)
        if source_kind and source_kind in ("organic", "intervention"):
            clauses.append("source_kind = ?")
            params.append(source_kind)
        if min_tick is not None:
            clauses.append("tick >= ?")
            params.append(int(min_tick))
        if max_tick is not None:
            clauses.append("tick <= ?")
            params.append(int(max_tick))

        where_sql = " AND ".join(clauses)
        safe_limit = max(1, min(200, int(limit)))
        safe_page = max(1, int(page))
        offset = (safe_page - 1) * safe_limit

        with self._db.lock:
            conn = self._db.connect()
            try:
                total = int(
                    conn.execute(
                        f"SELECT COUNT(*) FROM world_events WHERE {where_sql};", tuple(params)
                    ).fetchone()[0]
                )
                rows = conn.execute(
                    f"""
                    SELECT id, world_id, tick, category, message, created_at, source_kind
                    FROM world_events
                    WHERE {where_sql}
                    ORDER BY tick DESC, id DESC
                    LIMIT ? OFFSET ?;
                    """,
                    tuple(params + [safe_limit, offset]),
                ).fetchall()
            finally:
                conn.close()

        items = [
            WorldEvent(
                id=int(r["id"]),
                world_id=str(r["world_id"]),
                tick=int(r["tick"]),
                category=str(r["category"]),
                message=str(r["message"]),
                created_at=str(r["created_at"]),
                source_kind=str(r["source_kind"] or "organic"),  # type: ignore[arg-type]
            )
            for r in rows
        ]
        return items, total

    def get_event_category_counts(self, world_id: str) -> Dict[str, int]:
        with self._db.lock:
            conn = self._db.connect()
            try:
                rows = conn.execute(
                    "SELECT category, COUNT(*) AS cnt FROM world_events WHERE world_id = ? GROUP BY category ORDER BY cnt DESC;",
                    (world_id,),
                ).fetchall()
            finally:
                conn.close()
        return {str(r["category"]): int(r["cnt"]) for r in rows}

    # ------------------------------------------------------------------
    # Phase E (v1.1): Physical Roads & Faction Conflicts Persistence
    # ------------------------------------------------------------------

    def load_roads(self, world_id: str) -> List[RoadSegmentData]:
        with self._db.lock:
            conn = self._db.connect()
            try:
                rows = conn.execute(
                    "SELECT * FROM road_segments WHERE world_id = ? ORDER BY id ASC;",
                    (world_id,),
                ).fetchall()
            finally:
                conn.close()
        out: List[RoadSegmentData] = []
        for r in rows:
            out.append(
                RoadSegmentData(
                    id=str(r["id"]),
                    world_id=str(r["world_id"]),
                    settlement_a_id=str(r["settlement_a_id"]),
                    settlement_b_id=str(r["settlement_b_id"]),
                    settlement_a_name=str(r["settlement_a_name"]),
                    settlement_b_name=str(r["settlement_b_name"]),
                    road_type=str(r["road_type"]),  # type: ignore[arg-type]
                    status=str(r["status"]),  # type: ignore[arg-type]
                    tiles=json.loads(r["tiles_json"] or "[]"),
                    work_progress=float(r["work_progress"]),
                    work_required=float(r["work_required"]),
                    condition=float(r["condition"]),
                    built_tick=int(r["built_tick"]) if r["built_tick"] is not None else None,
                    observer_built=bool(r["observer_built"]),
                )
            )
        return out

    def save_roads(self, world_id: str, roads: Iterable[RoadSegmentData]) -> None:
        batch = [
            (
                rd.id,
                world_id,
                rd.settlement_a_id,
                rd.settlement_b_id,
                rd.settlement_a_name,
                rd.settlement_b_name,
                rd.road_type,
                rd.status,
                json.dumps(rd.tiles),
                rd.work_progress,
                rd.work_required,
                rd.condition,
                rd.built_tick,
                1 if rd.observer_built else 0,
            )
            for rd in roads
        ]
        if not batch:
            return
        with self._db.lock:
            conn = self._db.connect()
            try:
                with conn:
                    conn.executemany(
                        """
                        INSERT OR REPLACE INTO road_segments (
                            id, world_id, settlement_a_id, settlement_b_id,
                            settlement_a_name, settlement_b_name, road_type, status,
                            tiles_json, work_progress, work_required, condition,
                            built_tick, observer_built
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                        """,
                        batch,
                    )
            finally:
                conn.close()

    def load_armies(self, world_id: str) -> List[ArmyData]:
        with self._db.lock:
            conn = self._db.connect()
            try:
                rows = conn.execute("SELECT data_json FROM armies WHERE world_id = ? ORDER BY id;", (world_id,)).fetchall()
            finally:
                conn.close()
        # A cloned world keeps the original's id inside the record, so always take it from the row's own world.
        return [ArmyData.model_validate({**json.loads(r["data_json"]), "world_id": world_id}) for r in rows]

    def save_armies(self, world_id: str, armies: Iterable[ArmyData], deleted: Iterable[str]) -> None:
        batch = [(world_id, a.id, a.model_dump_json()) for a in armies]
        gone = [(world_id, aid) for aid in deleted]
        if not batch and not gone:
            return
        with self._db.lock:
            conn = self._db.connect()
            try:
                with conn:
                    conn.executemany("DELETE FROM armies WHERE world_id = ? AND id = ?;", gone)
                    conn.executemany("INSERT OR REPLACE INTO armies (world_id, id, data_json) VALUES (?, ?, ?);", batch)
            finally:
                conn.close()

    def load_conflicts(self, world_id: str) -> List[FactionConflictData]:
        with self._db.lock:
            conn = self._db.connect()
            try:
                rows = conn.execute(
                    "SELECT * FROM faction_conflicts WHERE world_id = ? ORDER BY started_tick DESC, id ASC;",
                    (world_id,),
                ).fetchall()
            finally:
                conn.close()
        out: List[FactionConflictData] = []
        for r in rows:
            out.append(
                FactionConflictData(
                    id=str(r["id"]),
                    world_id=str(r["world_id"]),
                    polity_a_id=str(r["polity_a_id"]),
                    polity_a_name=str(r["polity_a_name"]),
                    polity_b_id=str(r["polity_b_id"]),
                    polity_b_name=str(r["polity_b_name"]),
                    ally_a_ids=json.loads(r["ally_a_ids_json"] or "[]"),
                    ally_b_ids=json.loads(r["ally_b_ids_json"] or "[]"),
                    cause=str(r["cause"]),  # type: ignore[arg-type]
                    cause_detail=str(r["cause_detail"] or ""),
                    status=str(r["status"]),  # type: ignore[arg-type]
                    started_tick=int(r["started_tick"]),
                    ended_tick=int(r["ended_tick"]) if r["ended_tick"] is not None else None,
                    intensity=float(r["intensity"]),
                    casualties_a=int(r["casualties_a"]),
                    casualties_b=int(r["casualties_b"]),
                    displaced_count=int(r["displaced_count"]),
                    settlements_changed=json.loads(r["settlements_changed_json"] or "[]"),
                    outcome_summary=str(r["outcome_summary"] or ""),
                )
            )
        return out

    def save_conflicts(self, world_id: str, conflicts: Iterable[FactionConflictData]) -> None:
        batch = [
            (
                cf.id,
                world_id,
                cf.polity_a_id,
                cf.polity_a_name,
                cf.polity_b_id,
                cf.polity_b_name,
                json.dumps(cf.ally_a_ids),
                json.dumps(cf.ally_b_ids),
                cf.cause,
                cf.cause_detail,
                cf.status,
                cf.started_tick,
                cf.ended_tick,
                cf.intensity,
                cf.casualties_a,
                cf.casualties_b,
                cf.displaced_count,
                json.dumps(cf.settlements_changed),
                cf.outcome_summary,
            )
            for cf in conflicts
        ]
        if not batch:
            return
        with self._db.lock:
            conn = self._db.connect()
            try:
                with conn:
                    conn.executemany(
                        """
                        INSERT OR REPLACE INTO faction_conflicts (
                            id, world_id, polity_a_id, polity_a_name,
                            polity_b_id, polity_b_name, ally_a_ids_json, ally_b_ids_json,
                            cause, cause_detail, status, started_tick, ended_tick,
                            intensity, casualties_a, casualties_b, displaced_count,
                            settlements_changed_json, outcome_summary
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                        """,
                        batch,
                    )
            finally:
                conn.close()
