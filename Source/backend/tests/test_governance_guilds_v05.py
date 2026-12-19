"""Version 0.5 skill rank curve, governance, mortal succession, non-combat polities, territories & guilds tests."""

from __future__ import annotations

from app.models.schemas import BuildingData, SettlementData, SkillEntry
from app.simulation.bloodlines import BloodlinesSystem, RelationshipState, canonical_pair
from app.simulation.citizens import CitizenSystem
from app.simulation.governance import GovernanceSystem
from app.simulation.guilds import GuildRegistry, GuildSystem
from app.simulation.progression import ProgressionSystem, RANK_INDEX
from app.simulation.settlements import BuildingRegistry, SettlementSystem
from app.simulation.species import get_default_species_registry
from app.simulation.world_gen import generate_world


def test_revised_skill_rank_thresholds_and_historical_peak_preservation() -> None:
    """S: 4,000, SS: 11,000, SSS: 30,000 with steeper dampening above A; v0.4 historical peaks preserved."""
    prog = ProgressionSystem()
    assert prog.rank_for_xp(3999.0)[0] == "A"
    assert prog.rank_for_xp(4000.0)[0] == "S"
    assert prog.rank_for_xp(10999.0)[0] == "S"
    assert prog.rank_for_xp(11000.0)[0] == "SS"
    assert prog.rank_for_xp(29999.0)[0] == "SS"
    assert prog.rank_for_xp(30000.0)[0] == "SSS"

    # Steeper dampening above Rank A + preservation of v0.4 historical_highest_rank
    gen = generate_world(seed="RANK-CURVE-01")
    species = get_default_species_registry()
    cs = CitizenSystem("RANK-CURVE-01", 64, 64, species, prog)
    soul = cs.awaken_founders("w1", gen.tiles, 0, "high_fantasy_isekai", 1, "custom", {"elf": 1})[0]

    soul.skills.append(
        SkillEntry(
            skill_id="foraging",
            name="Foraging",
            rank="A",
            xp=1800.0,
            learned_tick=10,
            last_used_tick=100,
            historical_highest_rank="S",
        )
    )
    notifs = []
    before_xp = soul.skills[0].xp
    prog.award_skill_xp(soul, "foraging", 10.0, tick=200, notifications=notifs)
    gained = soul.skills[0].xp - before_xp
    assert gained < 4.5, "Above Rank A, dampening must strongly curb rapid skill inflation"
    assert soul.skills[0].historical_highest_rank == "S", "Historical peak rank from v0.4 must never be erased"


def test_mortal_governance_succession_polities_and_territory_layers() -> None:
    """Leaders are mortal autonomous souls with history; city does NOT auto-become kingdom; distinct territory layers."""
    gen = generate_world(seed="GOV-TEST-01")
    species = get_default_species_registry()
    prog = ProgressionSystem()
    blood = BloodlinesSystem("GOV-TEST-01", species, prog)
    cs = CitizenSystem("GOV-TEST-01", 64, 64, species, prog, blood)
    ss = SettlementSystem("GOV-TEST-01", 64, 64, species, prog, blood, BuildingRegistry())
    gov = GovernanceSystem("GOV-TEST-01", 64, 64, ss, blood, prog)

    souls = cs.awaken_founders("w1", gen.tiles, 0, "high_fantasy_isekai", 12, "balanced")
    st1 = SettlementData(
        id="s1",
        world_id="w1",
        name="Aurelia",
        x=20,
        y=20,
        founded_tick=20,
        tier="city",
        status="active",
        resident_count=6,
    )
    st2 = SettlementData(
        id="s2",
        world_id="w1",
        name="Brambleford",
        x=27,
        y=20,
        founded_tick=30,
        tier="village",
        status="active",
        resident_count=6,
    )
    ss.settlements["s1"] = st1
    ss.settlements["s2"] = st2

    for i, c in enumerate(souls):
        c.home_settlement_id = "s1" if i < 6 else "s2"
        c.x, c.y = (20, 20) if i < 6 else (27, 20)
    ss.buildings["adm-1"] = BuildingData(
        id="adm-1",
        settlement_id="s1",
        building_type="administrative_hall",
        name="Administrative Hall",
        x=20,
        y=20,
        status="complete",
        condition=1.0,
    )
    ss.rebuild_indexes(souls)
    citizen_by_id = {c.id: c for c in souls}

    # Strong trust between residents of s1 and s2
    for a in souls[:6]:
        for b in souls[6:]:
            k = canonical_pair(a.id, b.id)
            blood.relationships[k] = RelationshipState(
                citizen_a_id=k[0],
                citizen_b_id=k[1],
                familiarity=0.75,
                trust=0.80,
                respect=0.75,
                friendship=0.70,
                last_interaction_tick=40,
            )

    # 1. Verify an isolated City becomes a city_state (NOT automatically a kingdom!)
    ss_solo = SettlementSystem("GOV-SOLO", 64, 64, species, prog, blood, BuildingRegistry())
    st_solo = st1.model_copy(deep=True)
    ss_solo.settlements["s1"] = st_solo
    ss_solo.buildings["adm-1"] = ss.buildings["adm-1"]
    ss_solo.rebuild_indexes(souls[:6])
    gov_solo = GovernanceSystem("GOV-SOLO", 64, 64, ss_solo, blood, prog)
    gov_solo.step_governance(citizen_by_id, 60, [], [], set())
    gov_solo.step_polities_and_territory("w1", gen.tiles, 60, [], [])
    solo_pol = list(gov_solo.polities.values())[0]
    assert solo_pol.polity_type == "city_state", "Single city must NOT auto-convert into a kingdom"
    assert st_solo.is_capital is True

    # 2. Emergent mortal leadership & succession upon death
    events, notifs, dirty = [], [], set()
    gov.step_governance(citizen_by_id, 60, notifs, events, dirty)
    assert st1.leader_id is not None
    assert len(st1.leadership_history) == 1
    first_leader_id = st1.leader_id

    citizen_by_id[first_leader_id].life_status = "deceased"
    ss.rebuild_indexes([c for c in souls if c.life_status == "alive"])
    gov.step_governance(citizen_by_id, 90, notifs, events, dirty)
    assert st1.leader_id is not None and st1.leader_id != first_leader_id
    assert len(st1.leadership_history) == 2
    assert "passing" in st1.leadership_history[0].reason.lower()

    # 3. Peaceful unification of 2 trusted settlements + nearby unaligned settlement -> all 4 territorial layers
    st3 = SettlementData(
        id="s3",
        world_id="w1",
        name="Frostwatch",
        x=20,
        y=26,
        founded_tick=40,
        tier="village",
        status="active",
        resident_count=4,
    )
    ss.settlements["s3"] = st3
    gov.step_polities_and_territory("w1", gen.tiles, 90, notifs, events)
    assert st1.polity_id is not None
    assert st2.polity_id == st1.polity_id
    pol = gov.polities[st1.polity_id]
    assert pol.polity_type in ("confederation", "kingdom")
    assert st1.is_capital is True
    assert st2.is_capital is False

    layers = {cell.layer for cell in gov.territory_cells}
    assert "resource_use" in layers
    assert "community" in layers
    assert "political" in layers
    assert "overlap" in layers


def test_autonomous_guilds_and_learning_hall_knowledge_archive() -> None:
    """Non-combat guilds form autonomously with real members/activities & guildmaster succession; archive records Rank C+."""
    gen = generate_world(seed="GUILD-TEST-01")
    species = get_default_species_registry()
    prog = ProgressionSystem()
    blood = BloodlinesSystem("GUILD-TEST-01", species, prog)
    cs = CitizenSystem("GUILD-TEST-01", 64, 64, species, prog, blood)
    ss = SettlementSystem("GUILD-TEST-01", 64, 64, species, prog, blood, BuildingRegistry())
    gs = GuildSystem("GUILD-TEST-01", ss, blood, prog, GuildRegistry())

    assert len(gs.registry.list_all()) == 9

    souls = cs.awaken_founders("w1", gen.tiles, 0, "high_fantasy_isekai", 6, "balanced")
    st = SettlementData(
        id="s-guild",
        world_id="w1",
        name="Scholarsgate",
        x=22,
        y=22,
        founded_tick=20,
        tier="village",
        status="active",
        resident_count=6,
    )
    ss.settlements[st.id] = st
    ss.buildings["lh-1"] = BuildingData(
        id="lh-1",
        settlement_id=st.id,
        building_type="learning_hall",
        name="Learning Hall",
        x=22,
        y=22,
        status="complete",
        condition=1.0,
    )
    ss.buildings["gh-1"] = BuildingData(
        id="gh-1",
        settlement_id=st.id,
        building_type="guild_hall",
        name="Guild Hall",
        x=22,
        y=22,
        status="complete",
        condition=1.0,
    )

    for idx, c in enumerate(souls):
        c.home_settlement_id = st.id
        c.x, c.y = 22, 22
        if idx < 4:
            c.skills.append(
                SkillEntry(
                    skill_id="foraging",
                    name="Foraging",
                    rank="B" if idx == 0 else "D",
                    xp=1000.0 if idx == 0 else 160.0,
                    learned_tick=10,
                    last_used_tick=50,
                    historical_highest_rank="B" if idx == 0 else "D",
                )
            )
    ss.rebuild_indexes(souls)
    citizen_by_id = {c.id: c for c in souls}

    events, notifs, dirty = [], [], set()
    gs.step_guilds_and_knowledge("w1", citizen_by_id, 90, notifs, events, dirty)

    assert len(gs.guilds) == 1
    guild = list(gs.guilds.values())[0]
    assert guild.guild_type == "gatherer_guild"
    assert guild.member_count >= 3
    assert guild.leader_id is not None
    assert len(guild.activity_log) >= 1

    # Knowledge Archive preserves Rank B Foraging in Scholarsgate
    assert any(k.skill_id == "foraging" and RANK_INDEX[k.highest_rank] >= RANK_INDEX["B"] for k in st.knowledge_archive)

    # Guildmaster passes away -> transparent succession to another living member
    old_master_id = guild.leader_id
    citizen_by_id[old_master_id].life_status = "deceased"
    gs.step_guilds_and_knowledge("w1", citizen_by_id, 120, notifs, events, dirty)
    assert guild.leader_id is not None and guild.leader_id != old_master_id
    assert any("Guildmaster" in entry.message for entry in guild.activity_log)
