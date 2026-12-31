"""Goals (v1.1): something to play for. The simulation measures progress; it never changes because a goal is watching.

One goal at a time. Choosing a goal may switch on what it is about, such as raids or rival kingdoms, through the same
switches the player has. Winning or losing ends the goal, never the world.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from app.models.schemas import GoalChoice, GoalData, GoalWon, SettlementData, SettlementTierType
from app.simulation.city_management import require_city
from app.simulation.kingdoms import KingdomsSystem
from app.simulation.military import WarContext
from app.simulation.settlements import _TIER_ORDER, SettlementSystem

YEAR = 360
RAIDS_TO_BEAT = 5
YEARS_TO_HOLD = 5
CITIES_TO_UNITE = 10

TITLES: Dict[str, str] = {
    "grow": "Raise a great city",
    "raids": "Stand against the raiders",
    "survive": "Hold the realm",
    "unite": "Unite the realms",
}


def _a(tier: SettlementTierType) -> str:
    return f"an {tier}" if tier[0] in "aeiou" else f"a {tier}"


class GoalsSystem:
    def __init__(self, kingdoms: KingdomsSystem) -> None:
        self.kingdoms = kingdoms
        self.state = GoalData()
        self.dirty = False

    def load_state(self, state: GoalData) -> None:
        self.state = state
        self.dirty = False

    # ── What can be chosen ───────────────────────────────────────────────────

    def choices(self, ss: SettlementSystem, s: SettlementData) -> List[GoalChoice]:
        rivals = self.kingdoms.active
        out: List[GoalChoice] = []

        rank = _TIER_ORDER.index(s.tier)
        top = min(rank + 2, len(_TIER_ORDER) - 1)
        tier = _TIER_ORDER[top]
        out.append(
            GoalChoice(
                id="grow", title=TITLES["grow"], level="Calm", target=top - rank,
                description=f"Turn {s.name} into {_a(tier)}. It is {_a(s.tier)} now.",
                changes="Changes nothing else in the world.",
                blocked_reason=f"{s.name} already has the highest rank." if top == rank else None,
            )
        )
        out.append(
            GoalChoice(
                id="raids", title=TITLES["raids"], level="Tense", target=RAIDS_TO_BEAT,
                description=f"Beat {RAIDS_TO_BEAT} raids on {s.name}. Each one is bigger than the last.",
                changes="Raiders may attack this city. The first come in about a season.",
            )
        )
        cities = [c for c in ss.settlements.values() if c.status != "abandoned"]
        realm = [c for c in cities if c.id == s.id or (s.polity_id and c.polity_id == s.polity_id)]
        alone = "There is no other realm to play against." if len(realm) == len(cities) else None
        out.append(
            GoalChoice(
                id="survive", title=TITLES["survive"], level="Hard", target=YEARS_TO_HOLD * YEAR,
                description=f"Keep at least one city for {YEARS_TO_HOLD} years among bold rival kingdoms.",
                changes="Rival kingdoms are set to Bold. About once a year, neighbours may join forces against you.", blocked_reason=alone,
            )
        )
        target = CITIES_TO_UNITE if len(realm) < CITIES_TO_UNITE <= len(cities) else len(cities)
        out.append(
            GoalChoice(
                id="unite", title=TITLES["unite"], level="Hardest", target=target,
                description=f"Lead {target} cities at the same time. You lead {len(realm)} now.",
                changes="Rival kingdoms stay as they are." if rivals else "Rival kingdoms are turned on (Cautious).",
                blocked_reason=alone,
            )
        )
        return out

    # ── Orders ───────────────────────────────────────────────────────────────

    def choose(self, ctx: WarContext, s: SettlementData, goal_id: Optional[str]) -> str:
        choice = next((c for c in self.choices(ctx.ss, s) if c.id == goal_id), None)
        if choice is None:
            raise ValueError("Choose one of the goals on the list.")
        if choice.blocked_reason:
            raise ValueError(choice.blocked_reason)
        tier: Optional[SettlementTierType] = None
        if goal_id == "grow":
            tier = _TIER_ORDER[_TIER_ORDER.index(s.tier) + choice.target]
        elif goal_id == "raids":
            if not s.management.raids:
                s.management.raids = True
                s.management.last_raid_tick = ctx.tick
                ctx.ss.dirty_settlements.add(s.id)
        elif goal_id == "survive" or not self.kingdoms.active:
            self.kingdoms.set_level(ctx, s, "bold" if goal_id == "survive" else "cautious")
        self.state = GoalData(
            goal_id=goal_id, status="active", title=choice.title, settlement_id=s.id, started_tick=ctx.tick, target=choice.target,
            target_tier=tier, baseline=s.management.raids_beaten if goal_id == "raids" else 0, won=self.state.won,
        )
        self._measure(ctx, 0)
        self.dirty = True
        return f"New goal: {choice.title}. {choice.description}"

    def give_up(self) -> str:
        if self.state.status != "active":
            raise ValueError("There is no goal to give up.")
        title = self.state.title
        self.state = GoalData(won=self.state.won)
        self.dirty = True
        return f"Goal set aside: {title}."

    # ── The tick ─────────────────────────────────────────────────────────────

    def step(self, ctx: WarContext) -> None:
        """Runs after the day's fighting, so the last city lost or won that day counts."""
        g = self.state
        if g.status != "active":
            return
        before = (g.progress, g.note)
        lost = self._measure(ctx, 1)
        if lost:
            self._end(ctx, "lost", lost)
        elif g.progress >= g.target:
            self._end(ctx, "won", self._praise(ctx))
        elif before != (g.progress, g.note):
            self.dirty = True

    def _measure(self, ctx: WarContext, days: int) -> Optional[str]:
        """Bring progress up to date after so many days. Returns why the goal is lost, if it is."""
        g = self.state
        s = ctx.ss.settlements.get(g.settlement_id or "")
        if g.goal_id in ("grow", "raids"):
            if s is None or s.status == "abandoned":
                return "The city is gone."
            if self.kingdoms.active and not self.kingdoms.is_yours(s):
                return f"{s.name} belongs to another realm now."
        elif self.kingdoms.active and not self.kingdoms.state.city_ids:
            return "Your realm has fallen."
        if g.goal_id == "grow" and s is not None:
            g.progress, g.note = self._grown(ctx, s)
        elif g.goal_id == "raids" and s is not None:
            g.progress, g.note = self._raids(s)
        elif g.goal_id == "survive":
            # Only days with something to survive are counted.
            bold = self.kingdoms.state.level == "bold"
            g.progress += days if bold else 0
            g.note = "" if bold else "Waiting: this goal needs rival kingdoms set to Bold."
        elif g.goal_id == "unite":
            g.progress, g.note = self._united(ctx)
        return None

    def _grown(self, ctx: WarContext, s: SettlementData) -> Tuple[int, str]:
        now, goal = _TIER_ORDER.index(s.tier), _TIER_ORDER.index(self.state.target_tier or "city")
        left = max(0, goal - now)
        step = _TIER_ORDER[min(now + 1, goal)]
        gaps = ctx.ss.tier_gaps(s, step)
        note = f"To become {_a(step)}, {s.name} needs {', '.join(gaps)}." if gaps else f"{s.name} becomes {_a(step)} at the next season."
        return self.state.target - left, note

    def _raids(self, s: SettlementData) -> Tuple[int, str]:
        note = "" if s.management.raids else "Waiting: raids are turned off for this city."
        return min(self.state.target, s.management.raids_beaten - self.state.baseline), note

    def _united(self, ctx: WarContext) -> Tuple[int, str]:
        if not self.kingdoms.active:
            return self.state.progress, "Waiting: this goal needs rival kingdoms turned on."
        yours = len(self.kingdoms.state.city_ids)
        everyone = sum(1 for c in ctx.ss.settlements.values() if c.status != "abandoned")
        return self.state.target if yours == everyone else min(self.state.target, yours), ""

    # ── The end ──────────────────────────────────────────────────────────────

    def _praise(self, ctx: WarContext) -> str:
        g = self.state
        s = ctx.ss.settlements.get(g.settlement_id or "")
        name = s.name if s else "Your city"
        return {
            "grow": f"{name} is now {_a(g.target_tier or 'city')}.",
            "raids": f"{name} has beaten {g.target} raids.",
            "survive": f"Your realm has stood for {YEARS_TO_HOLD} years among bold rivals.",
            "unite": f"You lead {g.target} cities.",
        }[g.goal_id or "grow"]

    def _end(self, ctx: WarContext, how: str, why: str) -> None:
        g = self.state
        g.status = how  # type: ignore[assignment]
        g.ended_tick, g.note = ctx.tick, why
        if how == "won":
            g.won.append(GoalWon(goal_id=g.goal_id or "", title=g.title, tick=ctx.tick))
        title = f"GOAL {'REACHED' if how == 'won' else 'LOST'}: {g.title}"
        ctx.events.append(("SETTLEMENT", f"{title}. {why}"))
        ctx.notifications.append(("GENERATIONAL_MILESTONE", title, why, None))
        self.dirty = True
