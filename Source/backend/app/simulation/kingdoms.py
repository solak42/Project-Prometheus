"""Rival kingdoms (v1.1): realms the player does not lead build defences, raise armies and go to war by themselves.

Off until the player asks for it. Rivals follow every rule the player does: they pay the same prices, enlist their own
residents, march with real supplies and take cities only by siege. All they get is a will of their own.
"""

from __future__ import annotations

import math
from typing import Callable, Dict, List, Optional, Set

from app.models.schemas import ArmyData, PolityData, RivalryData, SettlementData
from app.simulation import city_management
from app.simulation.city_management import Tile
from app.simulation.military import WALL_HP, MilitarySystem, WarContext, apart, people
from app.simulation.rng import FastRNG

CITY_TURN = 10  # Every city thinks once in this many days, spread out so no single day is busy.
WAR_TURN = 30
# A city this big keeps riders and, on the coast, ships.
CAVALRY_FROM = 16
WALL_RING = 4
TIMBER_KEPT = 16  # Left for the homes and farms the residents plan themselves.
MAX_OPEN_WALLS = 6
REACH = 22
TRUCE_TICKS = 240
REST_TICKS = 90
PEACE_AFTER = 90
MIN_FORCE = 3
# Leagues: neighbours who are too weak alone join forces against the player, at most once a year.
LEAGUE_EVERY = 360
LEAGUE_REACH = 32
LEAGUE_MOST = 5
LEAGUE_NOTICE = 10

# How long they leave everyone in peace, how eagerly they start wars, how sure they want to be, and who serves.
TEMPERS: Dict[str, Dict[str, float]] = {
    "cautious": {"grace": 180, "chance": 0.12, "margin": 1.3, "serve": 0.2, "wars": 2},
    "bold": {"grace": 90, "chance": 0.3, "margin": 0.95, "serve": 0.35, "wars": 4},
}


class KingdomsSystem:
    def __init__(self, military: MilitarySystem) -> None:
        self.military = military
        self.state = RivalryData()
        self.dirty = False

    def load_state(self, state: RivalryData) -> None:
        self.state = state
        self.dirty = False

    @property
    def active(self) -> bool:
        return self.state.level != "off"

    def is_yours(self, s: SettlementData) -> bool:
        return self.state.polity_id is not None and s.polity_id == self.state.polity_id

    def your_cities(self) -> Optional[Set[str]]:
        """Your settlements, or None while nobody plays against you."""
        return set(self.state.city_ids) if self.active and self.state.polity_id else None

    def require_yours(self, s: SettlementData) -> None:
        if self.active and self.state.polity_id and not self.is_yours(s):
            raise ValueError(f"{s.name} is not part of your realm. Rival kingdoms run their own cities.")

    # ── The player's side ────────────────────────────────────────────────────

    def set_level(self, ctx: WarContext, s: SettlementData, level: Optional[str]) -> str:
        if level != "off" and level not in TEMPERS:
            raise ValueError("Choose how rival kingdoms behave: off, cautious or bold.")
        st = self.state
        self.dirty = True
        if level == "off":
            st.level = "off"
            self._end_league()
            for a in self.military.armies.values():
                if a.ai:
                    self._call_home(ctx, a)
            return "Rival kingdoms will keep the peace. Their armies are going home."
        pol = ctx.governance.polities.get(s.polity_id or "")
        if pol is None or pol.status != "active":
            pol = self._found_realm(ctx, s, [s])
        if not self.active or st.polity_id != pol.id:
            st.since_tick = st.league_tick = ctx.tick
            self._end_league()
            for a in self.military.armies.values():
                home = ctx.ss.settlements.get(a.home_settlement_id)
                if a.side == "city" and home is not None:
                    a.ai = home.polity_id != pol.id
                    self.military.dirty.add(a.id)
        st.level = level  # type: ignore[assignment]
        st.polity_id = pol.id
        st.city_ids = self._members(ctx, pol)
        return f"You now lead {pol.name}. Every other realm is a {level} rival."

    def adopt(self, ctx: WarContext, s: SettlementData) -> None:
        """A city founded by the player joins their realm."""
        pol = ctx.governance.polities.get(self.state.polity_id or "")
        if not self.active or pol is None or s.polity_id is not None:
            return
        pol.member_settlement_ids.append(s.id)
        ctx.governance.dirty_polities.add(pol.id)
        s.polity_id, s.polity_name = pol.id, pol.name
        ctx.ss.dirty_settlements.add(s.id)
        self.state.city_ids = self._members(ctx, pol)
        self.dirty = True
        ctx.rebuild_territory()

    def offer_peace(self, ctx: WarContext, t: SettlementData) -> str:
        gov = ctx.governance
        mine, theirs = gov.polities.get(self.state.polity_id or ""), gov.polities.get(t.polity_id or "")
        war = ctx.conflicts.between(mine.id, theirs.id) if self.active and mine and theirs else None
        if war is None or mine is None or theirs is None:
            raise ValueError(f"You are not at war with {t.polity_name or t.name}.")
        if any(a.ai and a.siege > 0 and a.target_id in mine.member_settlement_ids for a in self._armies(ctx, theirs)):
            raise ValueError(f"{theirs.name} refuses: its army stands at your gates. Break the siege first.")
        ours = sum(a.power for a in self._armies(ctx, mine))
        if ours < 0.7 * sum(a.power for a in self._armies(ctx, theirs)) and ctx.tick - war.started_tick < PEACE_AFTER:
            raise ValueError(f"{theirs.name} refuses: it believes it is winning. Grow your army or ask again later.")
        summary = f"{mine.name} and {theirs.name} agreed on peace."
        ctx.conflicts.end(war, ctx.tick, summary)
        for a in self._armies(ctx, mine) + self._armies(ctx, theirs):
            goal = ctx.ss.settlements.get(a.target_id or "") if a.target_kind == "settlement" else None
            if goal is not None and goal.polity_id in (mine.id, theirs.id):
                self._call_home(ctx, a)
        ctx.announce(f"PEACE: {theirs.name}", summary)
        return summary

    # ── Bookkeeping ──────────────────────────────────────────────────────────

    @staticmethod
    def _members(ctx: WarContext, pol: PolityData) -> List[str]:
        return [sid for sid in pol.member_settlement_ids if sid in ctx.ss.settlements and ctx.ss.settlements[sid].status != "abandoned"]

    @staticmethod
    def _found_realm(ctx: WarContext, capital: SettlementData, members: List[SettlementData]) -> PolityData:
        pol = ctx.governance._create_polity(
            ctx.world_id, "confederation", f"Realm of {capital.name}", capital, members, ctx.tick, ctx.notifications, ctx.events, None
        )
        ctx.rebuild_territory()
        return pol

    def _armies(self, ctx: WarContext, pol: PolityData) -> List[ArmyData]:
        return [a for a in self.military.armies.values() if a.side == "city" and a.home_settlement_id in pol.member_settlement_ids]

    def _call_home(self, ctx: WarContext, a: ArmyData) -> None:
        home = ctx.ss.settlements.get(a.home_settlement_id)
        if home is not None and a.order != "return" and not self.military.is_home(a, home):
            self.military._go_home(a, home)
        elif a.order == "attack":
            self.military._stand_down(a, "")
        self.military.dirty.add(a.id)

    def _end_league(self) -> None:
        self.state.league_ids, self.state.league_target_id = [], None
        self.dirty = True

    def _follow_borders(self, ctx: WarContext) -> None:
        """Keep up with cities that changed hands, and with realms that fell apart."""
        st, ss, gov = self.state, ctx.ss, ctx.governance
        if st.polity_id is not None:
            pol = gov.polities.get(st.polity_id)
            now = self._members(ctx, pol) if pol is not None and pol.status == "active" else []
            if not now:
                old = [ss.settlements[i] for i in st.city_ids if i in ss.settlements and ss.settlements[i].status != "abandoned"]
                free = [s for s in old if s.polity_id is None]
                # A realm that dissolved by itself, not by conquest, stays yours under a new name.
                fresh = next((p for s in old if (p := gov.polities.get(s.polity_id or "")) and p.status == "active" and ctx.tick - p.founded_tick <= 1), None)
                if free:
                    fresh = self._found_realm(ctx, max(free, key=lambda s: (s.resident_count, s.id)), free)
                if fresh is not None:
                    st.polity_id, now = fresh.id, self._members(ctx, fresh)
                else:
                    st.polity_id = None
                    ctx.announce("YOUR REALM HAS FALLEN", "Your last city is gone. Choose another city to lead, or watch the rivals fight on.")
            if now != st.city_ids:
                for sid in set(st.city_ids) - set(now):
                    if sid in ss.settlements:  # Its new rulers let the residents decide again.
                        m = ss.settlements[sid].management
                        m.auto_build, m.workers, m.raids, m.priority_building_id = True, {}, False, None
                        ss.dirty_settlements.add(sid)
                st.city_ids = now
                self.dirty = True
        for a in list(self.military.armies.values()):
            home = ss.settlements.get(a.home_settlement_id)
            if a.side == "city" and home is not None and a.ai == self.is_yours(home):
                ctx.events.append(("CONFLICT", f"{a.name} laid down its arms: {home.name} has new rulers."))
                if not a.ai:
                    ctx.announce(f"ARMY DISBANDED: {a.name}", f"{a.name} laid down its arms because {home.name} has fallen.")
                self.military._release(ctx, a, home if self.military.is_home(a, home) else None)

    # ── The tick ─────────────────────────────────────────────────────────────

    def step(self, ctx: WarContext, blocked: Callable[[], Dict[Tile, str]]) -> bool:
        """One day of rival rule. Returns True when something visible was ordered."""
        if not self.active:
            for a in [a for a in self.military.armies.values() if a.ai]:
                home = ctx.ss.settlements.get(a.home_settlement_id)
                if home is None or self.military.is_home(a, home):
                    self.military._release(ctx, a, home)
            return False
        self._follow_borders(ctx)
        temper = TEMPERS[self.state.level]
        rng = FastRNG.from_stream(ctx.seed, f"kingdoms_v11:{ctx.tick}")
        changed = False
        cities = sorted((s for s in ctx.ss.settlements.values() if s.status != "abandoned" and not self.is_yours(s)), key=lambda s: s.id)
        for i, s in enumerate(cities):
            if (i + ctx.tick) % CITY_TURN == 0:
                changed |= self._fortify(ctx, s, blocked)
                self._recruit(ctx, s, temper)
        if ctx.tick % CITY_TURN == 5:
            realms = sorted((p for p in ctx.governance.polities.values() if p.status == "active" and p.id != self.state.polity_id), key=lambda p: p.id)
            for p in realms:
                self._command(ctx, p, temper, rng)
        if self.state.league_target_id is not None:
            self._lead_league(ctx)
        elif self.state.level == "bold" and ctx.tick % WAR_TURN == 15 and ctx.tick - self.state.league_tick >= LEAGUE_EVERY:
            self._form_league(ctx)
        return changed

    # ── Peacetime ────────────────────────────────────────────────────────────

    def _fortify(self, ctx: WarContext, s: SettlementData, blocked: Callable[[], Dict[Tile, str]]) -> bool:
        ss = ctx.ss
        standing = [b for b in ss.buildings_by_settlement.get(s.id, ()) if b.status != "abandoned"]
        count = lambda kind: sum(1 for b in standing if b.building_type == kind)  # noqa: E731
        if s.resident_count < 8 or s.reserves.food < s.resident_count or s.reserves.timber < TIMBER_KEPT:
            return False
        towers = count("watchtower")
        ringed = s.resident_count >= 12
        if not count("barracks"):
            return s.buildings_constructing < 2 and self._raise(ctx, s, "barracks", blocked())
        if not towers:
            return s.buildings_constructing < 2 and self._raise(ctx, s, "watchtower", blocked())
        if ringed and self._wall(ctx, s, {(b.x, b.y) for b in standing}, sum(1 for b in standing if b.building_type in WALL_HP and b.status == "under_construction"), blocked()):
            return True
        if s.resident_count >= CAVALRY_FROM and s.buildings_constructing < 2:
            if not count("stable") and self._raise(ctx, s, "stable", blocked()):
                return True
            if not count("harbour") and city_management.on_the_coast(ss, s, ctx.tiles) and self._raise(ctx, s, "harbour", blocked()):
                return True
        return towers < min(4, s.resident_count // 15) and s.buildings_constructing < 2 and self._raise(ctx, s, "watchtower", blocked())

    def _pays(self, ctx: WarContext, s: SettlementData, kind: str) -> bool:
        cost, missing = city_management._payable_cost(s, ctx.ss.building_registry.get(kind))
        return not missing and s.reserves.timber - cost.get("timber", 0) >= TIMBER_KEPT

    def _raise(self, ctx: WarContext, s: SettlementData, kind: str, blocked: Dict[Tile, str]) -> bool:
        if not self._pays(ctx, s, kind):
            return False
        bdef = ctx.ss.building_registry.get(kind)
        land = [
            t for t in city_management._reachable_tiles(ctx.ss, s, ctx.tiles, blocked)
            if (kind == "harbour" or apart(t.x, t.y, s.x, s.y) < WALL_RING) and city_management._suits(bdef, t, ctx.tiles, ctx.ss.width, ctx.ss.height)
        ]
        # Barracks stand near the square, towers out by the walls and apart from each other.
        others = [b for b in ctx.ss.buildings_by_settlement.get(s.id, ()) if b.building_type == kind and b.status != "abandoned"]
        want = WALL_RING - 1 if kind == "watchtower" else 2
        land.sort(key=lambda t: (abs(apart(t.x, t.y, s.x, s.y) - want), -min((apart(t.x, t.y, b.x, b.y) for b in others), default=0), t.y, t.x))
        return any(self._place(ctx, s, kind, (t.x, t.y), blocked) for t in land[:1])

    @staticmethod
    def _place(ctx: WarContext, s: SettlementData, kind: str, at: Tile, blocked: Dict[Tile, str]) -> bool:
        try:
            b = city_management.place_building(ctx.ss, s, kind, *at, ctx.tiles, blocked, ctx.theme, False, ctx.tick, by_player=False)
        except ValueError:
            return False
        if kind not in WALL_HP:
            ctx.ss.add_history(s, ctx.tick, "CONSTRUCTION", f"Started building {b.name} at ({b.x}, {b.y}).")
        return True

    def _wall(self, ctx: WarContext, s: SettlementData, taken: Set[Tile], open_sites: int, blocked: Dict[Tile, str]) -> bool:
        """Extend a ring of palisade around the city, with a gate wherever a road passes through."""
        r = WALL_RING
        ring = [(s.x + dx, s.y + dy) for dy in range(-r, r + 1) for dx in range(-r, r + 1) if max(abs(dx), abs(dy)) == r]
        ring.sort(key=lambda t: (math.atan2(t[0] - s.x, t[1] - s.y), t))
        roads = [t for t in ring if blocked.get(t) == "road"]
        gates = set(roads or [t for t in ring if t[0] == s.x])
        laid = 0
        for t in ring:
            if open_sites + laid >= MAX_OPEN_WALLS:
                break
            if t in taken or not (0 <= t[0] < ctx.ss.width and 0 <= t[1] < ctx.ss.height):
                continue
            kind = "gate" if t in gates else "palisade"
            if not self._pays(ctx, s, kind):
                break
            laid += self._place(ctx, s, kind, t, blocked)
        return laid > 0

    def _recruit(self, ctx: WarContext, s: SettlementData, temper: Dict[str, float]) -> None:
        mil, ss = self.military, ctx.ss
        mine = mil.of_city(s.id)
        at_home = [a for a in mine if mil.is_home(a, s)]
        if at_home and s.reserves.food == 0:
            mil._release(ctx, at_home[0], s)  # A hungry city needs farmers more than guards.
            return
        if not ss.has_completed_building(s.id, "barracks") or any(a.status == "fighting" for a in at_home):
            return
        serving = sum(len(a.soldiers) for a in mine)
        pool = len(mil.recruits(ss, s))
        want = int((pool + serving) * temper["serve"]) - serving
        # One small band of riders beside the main army, even when enough serve on foot already.
        band = next((a for a in mine if mil.mounted(a)), None)
        horses = ss.has_completed_building(s.id, "stable") and (serving >= 4 and len(mine) < 2 if band is None else band in at_home and len(band.soldiers) < 8)
        if horses:
            want = max(want, 3 - (len(band.soldiers) if band else 0))
        n = min(want, pool, 5, (s.reserves.food - 2 * s.resident_count) // 6, (s.reserves.timber - 6) // 6)
        if n < 1:
            return
        # Two spearmen for every archer, and swordsmen wherever a smith has ore to spare.
        kinds = ["swordsman"] if s.reserves.ore >= 6 * n else []
        if horses:
            kinds.insert(0, "horseman")
        kinds.append("archer" if (serving // 3) % 3 == 2 else "spearman")
        for kind in kinds:
            try:
                # Horses eat well: only as many as the city can feed.
                most = min(n, max(1, (s.reserves.food - s.resident_count) // 14)) if kind == "horseman" else n
                army, _ = mil.train(ctx, s, kind, most, None, False)
            except ValueError:
                continue
            army.ai = True
            return

    # ── War ──────────────────────────────────────────────────────────────────

    def _militia(self, ctx: WarContext, t: SettlementData) -> float:
        return 0.5 * sum(
            ctx.combat.compute_citizen_combat_profile(c, ctx.crafting, ctx.theme).attack
            for c in ctx.ss.residents_by_settlement.get(t.id, ())
            if c.life_status == "alive" and c.life_stage == "adulthood" and c.party_id is None
        )

    def _resistance(self, ctx: WarContext, t: SettlementData) -> float:
        guards = sum(a.power for a in self.military.of_city(t.id) if self.military.is_home(a, t))
        towers = ctx.ss.count_completed_building(t.id, "watchtower")
        return guards * 1.2 + self._militia(ctx, t) + towers * 12.0

    def _ready(self, ctx: WarContext, pol: PolityData, x: int, y: int, reach: int = REACH) -> List[ArmyData]:
        """Rested armies at home that could be sent there."""
        out = []
        for a in self._armies(ctx, pol):
            home = ctx.ss.settlements[a.home_settlement_id]
            if (
                a.ai and self.military.is_home(a, home) and a.status == "idle" and len(a.soldiers) >= MIN_FORCE and a.health >= 0.8
                and abs(home.x - x) + abs(home.y - y) <= reach and min(home.reserves.food, home.reserves.water) >= 2 * len(a.soldiers)
            ):
                out.append(a)
        return out

    def _send(self, ctx: WarContext, armies: List[ArmyData], x: int, y: int, siege: bool) -> bool:
        sent = False
        for a in armies:
            try:
                self.military.command(ctx, ctx.ss.settlements[a.home_settlement_id], a, "go", x, y, siege)
                sent = True
            except ValueError:
                continue
        return sent

    def _command(self, ctx: WarContext, pol: PolityData, temper: Dict[str, float], rng: FastRNG) -> None:
        mil, ss = self.military, ctx.ss
        wars = ctx.conflicts.wars_of(pol.id)
        foes = {cf.polity_b_id if cf.polity_a_id == pol.id else cf.polity_a_id for cf in wars}
        mine = self._armies(ctx, pol)
        # Not their own: a second army may still be marching on a city the first has just taken.
        invaders = [
            a for a in mil.armies.values()
            if a.side == "city" and a.target_kind == "settlement" and a.target_id in pol.member_settlement_ids and a.home_settlement_id not in pol.member_settlement_ids
        ]
        in_league = pol.id in self.state.league_ids
        abroad = False
        for a in mine:
            home = ss.settlements[a.home_settlement_id]
            if not a.ai or mil.is_home(a, home) or a.order == "return":
                continue
            goal = ss.settlements.get(a.target_id or "") if a.target_kind == "settlement" else None
            over = goal is not None and goal.polity_id is not None and goal.polity_id not in foes
            hopeless = a.note.endswith("too strong to take with this army.") and not (in_league and a.target_id == self.state.league_target_id and ctx.tick < self.state.league_tick + LEAGUE_NOTICE)
            needed = any(i.target_id == home.id and apart(i.x, i.y, home.x, home.y) <= 10 for i in invaders) and a.siege < 0.5
            if a.order == "guard" or over or hopeless or needed:
                self._call_home(ctx, a)
            elif goal is not None:
                abroad = True
        # Neighbours of a threatened city come to its aid.
        for inv in invaders:
            t = ss.settlements[inv.target_id or ""]
            if apart(inv.x, inv.y, t.x, t.y) > 10:
                continue
            help_ = [a for a in self._ready(ctx, pol, inv.x, inv.y, 16) if a.home_settlement_id != t.id]
            if help_ and sum(a.power for a in help_) >= 0.6 * inv.power:
                self._send(ctx, help_, inv.x, inv.y, False)
        if abroad or invaders or in_league:
            return
        if foes:
            goals = [ss.settlements[sid] for fid in sorted(foes) if fid in ctx.governance.polities for sid in self._members(ctx, ctx.governance.polities[fid])]
            self._strike(ctx, pol, goals, temper["margin"])
        elif ctx.tick % WAR_TURN == 5 and ctx.tick - self.state.since_tick >= temper["grace"]:
            self._consider_war(ctx, pol, temper, rng)

    # ── Leagues ──────────────────────────────────────────────────────────────

    def _loyal(self, ctx: WarContext, p: PolityData, me: PolityData) -> bool:
        """Whether a treaty still holds this realm back. Pacts may break from the second year, alliances from the third."""
        rel = ctx.diplomacy.get("dip-" + "-".join(sorted((p.id, me.id))))
        years = (ctx.tick - self.state.since_tick) // LEAGUE_EVERY
        return rel is not None and ((rel.state == "alliance" and years < 3) or (rel.state in ("trade_pact", "non_aggression") and years < 2))

    def _march(self, ctx: WarContext, a: ArmyData, t: SettlementData) -> int:
        """Days the army needs to reach the city, or 0 when it cannot."""
        return self.military.days_to(ctx, a, (t.x, t.y), t.id)

    def _form_league(self, ctx: WarContext) -> None:
        """Neighbours of the player who are too weak alone agree on one city and one day."""
        st, gov, cf = self.state, ctx.governance, ctx.conflicts
        me = gov.polities.get(st.polity_id or "")
        if me is None or cf.wars_of(me.id):
            return
        free = [
            p for p in sorted(gov.polities.values(), key=lambda p: p.id)
            if p.status == "active" and p.id != me.id and not cf.wars_of(p.id) and not self._loyal(ctx, p, me)
            and cf.last_peace(p.id, me.id) <= ctx.tick - TRUCE_TICKS
        ]
        best = None
        for sid in st.city_ids:
            t = ctx.ss.settlements[sid]
            need = self._resistance(ctx, t)
            power = {p.id: sum(a.power for a in self._ready(ctx, p, t.x, t.y, LEAGUE_REACH) if self._march(ctx, a, t)) for p in free}
            band: List[PolityData] = []
            for p in sorted(free, key=lambda p: (-power[p.id], p.id)):
                if power[p.id] and len(band) < LEAGUE_MOST and (len(band) < 2 or sum(power[q.id] for q in band) < need * TEMPERS["bold"]["margin"]):
                    band.append(p)
            odds = sum(power[p.id] for p in band) / max(1.0, need)
            # The biggest prize they can take, not the easiest.
            if len(band) >= 2 and odds >= TEMPERS["bold"]["margin"] and (best is None or (t.resident_count, t.id) > (best[0].resident_count, best[0].id)):
                best = (t, band)
        if best is None:
            return
        t, band = best
        armies = [a for p in band for a in self._ready(ctx, p, t.x, t.y, LEAGUE_REACH)]
        st.league_ids, st.league_target_id = [p.id for p in band], t.id
        st.league_tick = ctx.tick + LEAGUE_NOTICE + max(self._march(ctx, a, t) for a in armies)
        self.dirty = True
        for p in band:
            cf.declare(ctx.world_id, ctx.tick, p, me, f"{p.name} joined a league against {t.name}.")
            rel = ctx.diplomacy.get("dip-" + "-".join(sorted((p.id, me.id))))
            if rel is not None:
                if rel.state in ("alliance", "trade_pact", "non_aggression"):
                    ctx.events.append(("CONFLICT", f"{p.name} broke its treaty with {me.name}."))
                rel.state, rel.trust, rel.last_change_tick = "dispute", min(rel.trust, 0.15), ctx.tick
                ctx.dirty_diplomacy.add(rel.id)
        names = ", ".join(p.name for p in band[:-1]) + f" and {band[-1].name}"
        ctx.announce(
            "A LEAGUE AGAINST YOU",
            f"{names} joined forces to take {t.name}. Together they have {people(sum(len(a.soldiers) for a in armies), 'soldier', 'soldiers')} "
            f"and mean to stand before it in {st.league_tick - ctx.tick} days.",
        )

    def _lead_league(self, ctx: WarContext) -> None:
        """Each army leaves in time to arrive with the others."""
        st, gov = self.state, ctx.governance
        t = ctx.ss.settlements.get(st.league_target_id or "")
        members = [p for i in st.league_ids if (p := gov.polities.get(i)) is not None and p.status == "active" and ctx.conflicts.between(p.id, st.polity_id or "") is not None]
        if t is None or t.status == "abandoned" or not self.is_yours(t) or not members:
            self._end_league()
            return
        out = [a for p in members for a in self._armies(ctx, p) if a.target_kind == "settlement" and a.target_id == t.id]
        if ctx.tick > st.league_tick and not out:  # Beaten back, or never came.
            self._end_league()
            return
        if ctx.tick <= st.league_tick:
            for p in members:
                for a in self._ready(ctx, p, t.x, t.y, LEAGUE_REACH):
                    days = self._march(ctx, a, t)
                    if days and ctx.tick + days >= st.league_tick:
                        self._send(ctx, [a], t.x, t.y, True)

    def _odds(self, ctx: WarContext, pol: PolityData, t: SettlementData) -> float:
        force = sum(a.power for a in self._ready(ctx, pol, t.x, t.y))
        return force / max(1.0, self._resistance(ctx, t)) if force else 0.0

    def _strike(self, ctx: WarContext, pol: PolityData, goals: List[SettlementData], margin: float) -> None:
        best = max(((self._odds(ctx, pol, t), t.id, t) for t in goals), default=None)
        if best is not None and best[0] >= margin:
            t = best[2]
            self._send(ctx, self._ready(ctx, pol, t.x, t.y), t.x, t.y, True)

    def _consider_war(self, ctx: WarContext, pol: PolityData, temper: Dict[str, float], rng: FastRNG) -> None:
        cf = ctx.conflicts
        if cf.last_peace(pol.id) > ctx.tick - REST_TICKS or sum(1 for c in cf.conflicts.values() if c.status == "active") >= temper["wars"]:
            return
        if rng.random() >= temper["chance"]:
            return
        best = None
        for t in sorted(ctx.ss.settlements.values(), key=lambda s: s.id):
            if t.status == "abandoned" or t.polity_id == pol.id:
                continue
            odds = self._odds(ctx, pol, t)
            if odds < temper["margin"]:
                continue
            trust = 0.5
            if t.polity_id is not None:
                rel = ctx.diplomacy.get("dip-" + "-".join(sorted((pol.id, t.polity_id))))
                if rel is not None and rel.state in ("alliance", "trade_pact", "non_aggression"):
                    continue
                trust = rel.trust if rel is not None else 0.5
                if cf.last_peace(pol.id, t.polity_id) > ctx.tick - TRUCE_TICKS:
                    continue
                # One war at a time against the player.
                if t.polity_id == self.state.polity_id and cf.wars_of(t.polity_id):
                    continue
            army = self._ready(ctx, pol, t.x, t.y)[0]
            days = self._march(ctx, army, t)
            if not days or days > 2 * REACH:
                continue
            score = min(odds, 3.0) + (1.0 - trust) - days / 40.0
            if best is None or score > best[0]:
                best = (score, t)
        if best is None:
            return
        t = best[1]
        foe = ctx.governance.polities.get(t.polity_id or "")
        if foe is None:  # A settlement without a realm has no one to declare war on.
            self._send(ctx, self._ready(ctx, pol, t.x, t.y), t.x, t.y, True)
            return
        yours = foe.id == self.state.polity_id
        cf.declare(ctx.world_id, ctx.tick, pol, foe, f"{pol.name} wants {t.name}.")
        if yours:
            strength = sum(len(a.soldiers) for a in self._armies(ctx, pol))
            ctx.announce(f"WAR DECLARED ON YOU: {pol.name}", f"{pol.name} wants {t.name} and has {people(strength, 'soldier', 'soldiers')}. Its army sets out in about {CITY_TURN} days.")
        else:
            ctx.announce(f"WAR: {pol.name} and {foe.name}", f"{pol.name} declared war on {foe.name} over {t.name}.")
