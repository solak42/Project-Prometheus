"""Atomic integer currency transfers, household wealth, inheritance & unclaimed estates (v0.6)."""

from __future__ import annotations

from typing import Dict, List, Optional, Set, Tuple

from app.core.config import COPPER_PER_GOLD, COPPER_PER_SILVER
from app.models.schemas import (
    CitizenData,
    CitizenPersonalEvent,
    CitizenTransactionEntry,
    GuildData,
    NotificationCategoryType,
    SettlementData,
    UnclaimedEstateData,
)
from app.simulation.agriculture import ResourceLedger
from app.simulation.bloodlines import BloodlinesSystem
from app.simulation.crafting import CraftingSystem
from app.simulation.enchanting import evaluate_cultural_significance
from app.simulation.guilds import GuildSystem
from app.simulation.settlements import SettlementSystem


def format_copper(copper: int) -> str:
    """Format canonical integer copper balance into Gold/Silver/Copper display string."""
    val = max(0, int(copper))
    gold = val // COPPER_PER_GOLD
    rem = val % COPPER_PER_GOLD
    silver = rem // COPPER_PER_SILVER
    cop = rem % COPPER_PER_SILVER
    if gold > 0:
        return f"{gold}g {silver}s {cop}c"
    if silver > 0:
        return f"{silver}s {cop}c"
    return f"{cop}c"


def record_citizen_tx(
    citizen: CitizenData, tick: int, kind: str, summary: str, copper_delta: int
) -> None:
    citizen.recent_transactions.insert(
        0, CitizenTransactionEntry(tick=tick, kind=kind, summary=summary, copper_delta=copper_delta)
    )
    if len(citizen.recent_transactions) > 20:
        del citizen.recent_transactions[20:]


class WealthSystem:
    """
    Strictly conserved integer copper ledger, lawful ore-backed minting/retirement,
    atomic inheritance upon citizen death, and persistent unclaimed estates.
    """

    def __init__(
        self,
        settlements: SettlementSystem,
        bloodlines: BloodlinesSystem,
        guilds: GuildSystem,
        crafting: CraftingSystem,
    ) -> None:
        self.settlements = settlements
        self.bloodlines = bloodlines
        self.guilds = guilds
        self.crafting = crafting

        self.unclaimed_estates: Dict[str, UnclaimedEstateData] = {}
        self.dirty_estates: Set[str] = set()
        self._next_estate_seq = 1

    def reset_stores(self, estates: List[UnclaimedEstateData]) -> None:
        self.unclaimed_estates = {e.id: e for e in estates}
        self.dirty_estates.clear()
        mx = 0
        for eid in self.unclaimed_estates:
            if eid.startswith("est-"):
                try:
                    mx = max(mx, int(eid[4:]))
                except ValueError:
                    pass
        self._next_estate_seq = mx + 1

    def mint_to_settlement(
        self,
        settlement: SettlementData,
        amount_copper: int,
        ledger: Optional[ResourceLedger] = None,
    ) -> bool:
        """Record authorized resource-backed currency issuance into a settlement treasury."""
        if amount_copper <= 0:
            return False
        settlement.treasury_copper += amount_copper
        settlement.minted_this_season += amount_copper
        self.settlements.dirty_settlements.add(settlement.id)
        if ledger is not None:
            ledger.currency_minted += amount_copper
        return True

    def retire_from_settlement(
        self,
        settlement: SettlementData,
        amount_copper: int,
        ledger: Optional[ResourceLedger] = None,
    ) -> bool:
        """Record explicit removal/melting of currency from a settlement treasury."""
        if amount_copper <= 0 or settlement.treasury_copper < amount_copper:
            return False
        settlement.treasury_copper -= amount_copper
        self.settlements.dirty_settlements.add(settlement.id)
        if ledger is not None:
            ledger.currency_retired += amount_copper
        return True

    def transfer_citizen_to_citizen(
        self,
        sender: CitizenData,
        receiver: CitizenData,
        amount: int,
        tick: int,
        reason: str,
        dirty_citizens: Set[str],
    ) -> bool:
        if amount <= 0 or sender.copper_balance < amount:
            return False
        sender.copper_balance -= amount
        sender.lifetime_spent += amount
        receiver.copper_balance += amount
        receiver.lifetime_earnings += amount
        record_citizen_tx(sender, tick, "transfer", f"Paid {receiver.name}: {reason}", -amount)
        record_citizen_tx(receiver, tick, "transfer", f"Received from {sender.name}: {reason}", amount)
        dirty_citizens.add(sender.id)
        dirty_citizens.add(receiver.id)
        return True

    def transfer_settlement_to_citizen(
        self,
        settlement: SettlementData,
        citizen: CitizenData,
        amount: int,
        tick: int,
        kind: str,
        reason: str,
        dirty_citizens: Set[str],
    ) -> bool:
        if amount <= 0 or settlement.treasury_copper < amount:
            return False
        settlement.treasury_copper -= amount
        citizen.copper_balance += amount
        citizen.lifetime_earnings += amount
        record_citizen_tx(citizen, tick, kind, f"{settlement.name}: {reason}", amount)
        self.settlements.dirty_settlements.add(settlement.id)
        dirty_citizens.add(citizen.id)
        return True

    def transfer_citizen_to_settlement(
        self,
        citizen: CitizenData,
        settlement: SettlementData,
        amount: int,
        tick: int,
        kind: str,
        reason: str,
        dirty_citizens: Set[str],
    ) -> bool:
        if amount <= 0 or citizen.copper_balance < amount:
            return False
        citizen.copper_balance -= amount
        citizen.lifetime_spent += amount
        settlement.treasury_copper += amount
        record_citizen_tx(citizen, tick, kind, f"{settlement.name}: {reason}", -amount)
        self.settlements.dirty_settlements.add(settlement.id)
        dirty_citizens.add(citizen.id)
        return True

    def transfer_citizen_to_guild(
        self,
        citizen: CitizenData,
        guild: GuildData,
        amount: int,
        tick: int,
        reason: str,
        dirty_citizens: Set[str],
    ) -> bool:
        if amount <= 0 or citizen.copper_balance < amount:
            return False
        citizen.copper_balance -= amount
        citizen.lifetime_spent += amount
        guild.treasury_copper += amount
        record_citizen_tx(citizen, tick, "guild", f"{guild.name}: {reason}", -amount)
        self.guilds.dirty_guilds.add(guild.id)
        dirty_citizens.add(citizen.id)
        return True

    def transfer_guild_to_citizen(
        self,
        guild: GuildData,
        citizen: CitizenData,
        amount: int,
        tick: int,
        reason: str,
        dirty_citizens: Set[str],
    ) -> bool:
        if amount <= 0 or guild.treasury_copper < amount:
            return False
        guild.treasury_copper -= amount
        citizen.copper_balance += amount
        citizen.lifetime_earnings += amount
        record_citizen_tx(citizen, tick, "guild", f"{guild.name}: {reason}", amount)
        self.guilds.dirty_guilds.add(guild.id)
        dirty_citizens.add(citizen.id)
        return True

    def settle_inheritance(
        self,
        world_id: str,
        deceased: CitizenData,
        citizen_by_id: Dict[str, CitizenData],
        tick: int,
        notifications: List[Tuple[NotificationCategoryType, str, str, Optional[str]]],
        global_events: List[Tuple[str, str]],
        dirty_citizens: Set[str],
    ) -> Optional[str]:
        """
        Atomically transfer a deceased citizen's currency, owned items, and workshop ownership
        following documented priority:
          1. Living Partner (50% coin if living children exist, else 100%)
          2. Living Children (split remaining coin evenly; deterministic oldest gets remainder)
          3. Living Parents / Siblings
          4. Home Settlement Treasury (escheat) or Local Guild
          5. Persistent UnclaimedEstateData (if completely unaffiliated — zero silent deletion!)
        Strictly idempotent via deceased.inheritance_settled = True.
        """
        if deceased.inheritance_settled:
            return None

        estate_copper = max(0, int(deceased.copper_balance))
        owned_items = list(self.crafting.get_owned_items("citizen", deceased.id))
        owned_buildings = [
            b for b in self.settlements.buildings.values() if b.owner_citizen_id == deceased.id
        ]

        # Clear equipped slots cleanly before ownership transfer
        for slot in list(deceased.equipped_items.keys()):
            deceased.equipped_items[slot] = None

        if estate_copper == 0 and not owned_items and not owned_buildings:
            deceased.inheritance_settled = True
            dirty_citizens.add(deceased.id)
            return None

        # Gather eligible living heirs deterministically
        partner: Optional[CitizenData] = None
        if deceased.partner_id:
            p = citizen_by_id.get(deceased.partner_id)
            if p is not None and p.life_status == "alive":
                partner = p

        children = sorted(
            [
                c
                for c in citizen_by_id.values()
                if c.life_status == "alive"
                and (c.mother_id == deceased.id or c.father_id == deceased.id)
            ],
            key=lambda c: (-c.age_days, c.id),  # oldest child deterministic priority
        )

        other_kin: List[CitizenData] = []
        if partner is None and not children:
            for pid in (deceased.mother_id, deceased.father_id):
                if pid:
                    par = citizen_by_id.get(pid)
                    if par is not None and par.life_status == "alive":
                        other_kin.append(par)
            if not other_kin:
                for c in sorted(citizen_by_id.values(), key=lambda item: (-item.age_days, item.id)):
                    if c.life_status != "alive" or c.id == deceased.id:
                        continue
                    if (deceased.mother_id and c.mother_id == deceased.mother_id) or (
                        deceased.father_id and c.father_id == deceased.father_id
                    ):
                        other_kin.append(c)

        summary_parts: List[str] = []

        # Case 1 & 2: Partner and/or Children
        if partner is not None or children:
            # Coin distribution (exact integer conservation)
            rem_copper = estate_copper
            if partner is not None and rem_copper > 0:
                partner_share = rem_copper if not children else (rem_copper // 2)
                if partner_share > 0:
                    deceased.copper_balance -= partner_share
                    partner.copper_balance += partner_share
                    partner.lifetime_earnings += partner_share
                    rem_copper -= partner_share
                    record_citizen_tx(
                        partner, tick, "inheritance", f"Inherited estate from {deceased.name}", partner_share
                    )
                    dirty_citizens.add(partner.id)
                    summary_parts.append(f"{partner.name} ({format_copper(partner_share)})")
            if children and rem_copper > 0:
                n = len(children)
                base_share = rem_copper // n
                extra = rem_copper % n
                for idx, ch in enumerate(children):
                    give = base_share + (extra if idx == 0 else 0)
                    if give > 0:
                        deceased.copper_balance -= give
                        ch.copper_balance += give
                        ch.lifetime_earnings += give
                        record_citizen_tx(
                            ch, tick, "inheritance", f"Inherited estate from parent {deceased.name}", give
                        )
                        dirty_citizens.add(ch.id)
                summary_parts.append(f"{n} child(ren) ({format_copper(rem_copper)})")

            # Item & workshop ownership distribution
            heir_ring: List[CitizenData] = ([partner] if partner else []) + children
            for idx, it in enumerate(owned_items):
                heir = heir_ring[idx % len(heir_ring)]
                it.is_heirloom = True
                it.generations_held = max(1, it.generations_held) + 1
                evaluate_cultural_significance(it, tick)
                self.crafting.set_item_owner(
                    it,
                    "citizen",
                    heir.id,
                    heir.x,
                    heir.y,
                    tick,
                    f"Inherited by {heir.name} upon the passing of {deceased.name}.",
                    actor_id=heir.id,
                    actor_name=heir.name,
                )
                self.crafting.auto_equip_best(heir)
                dirty_citizens.add(heir.id)

            primary_heir = heir_ring[0]
            for b in owned_buildings:
                b.owner_citizen_id = primary_heir.id
                self.settlements.dirty_buildings.add(b.id)

            summary = f"Estate of {deceased.name} inherited by {', '.join(summary_parts) or primary_heir.name} ({len(owned_items)} item(s))."

        # Case 3: Living Parents / Siblings
        elif other_kin:
            n = len(other_kin)
            if estate_copper > 0:
                base_share = estate_copper // n
                extra = estate_copper % n
                for idx, kin in enumerate(other_kin):
                    give = base_share + (extra if idx == 0 else 0)
                    if give > 0:
                        deceased.copper_balance -= give
                        kin.copper_balance += give
                        kin.lifetime_earnings += give
                        record_citizen_tx(
                            kin, tick, "inheritance", f"Inherited kin estate from {deceased.name}", give
                        )
                        dirty_citizens.add(kin.id)
            for idx, it in enumerate(owned_items):
                heir = other_kin[idx % n]
                it.is_heirloom = True
                self.crafting.set_item_owner(
                    it,
                    "citizen",
                    heir.id,
                    heir.x,
                    heir.y,
                    tick,
                    f"Inherited by kin {heir.name} from {deceased.name}.",
                    actor_id=heir.id,
                    actor_name=heir.name,
                )
                self.crafting.auto_equip_best(heir)
                dirty_citizens.add(heir.id)
            for b in owned_buildings:
                b.owner_citizen_id = other_kin[0].id
                self.settlements.dirty_buildings.add(b.id)
            summary = f"Estate of {deceased.name} ({format_copper(estate_copper)}, {len(owned_items)} item(s)) passed to kin {other_kin[0].name}."

        # Case 4: Home Settlement Escheat or Guild Escheat
        elif deceased.home_settlement_id and deceased.home_settlement_id in self.settlements.settlements and self.settlements.settlements[deceased.home_settlement_id].status != "abandoned":
            sett = self.settlements.settlements[deceased.home_settlement_id]
            if estate_copper > 0:
                deceased.copper_balance -= estate_copper
                sett.treasury_copper += estate_copper
                self.settlements.dirty_settlements.add(sett.id)
            for it in owned_items:
                self.crafting.set_item_owner(
                    it,
                    "settlement",
                    sett.id,
                    sett.x,
                    sett.y,
                    tick,
                    f"Escheated to {sett.name} communal storehouse after passing of {deceased.name}.",
                    actor_id=deceased.id,
                    actor_name=deceased.name,
                )
            for b in owned_buildings:
                b.owner_citizen_id = None
                self.settlements.dirty_buildings.add(b.id)
            summary = f"Estate of {deceased.name} ({format_copper(estate_copper)}, {len(owned_items)} item(s)) passed to {sett.name}."
            self.settlements.add_history(sett, tick, "INHERITANCE", summary)

        elif deceased.guild_id and deceased.guild_id in self.guilds.guilds:
            g = self.guilds.guilds[deceased.guild_id]
            if estate_copper > 0:
                deceased.copper_balance -= estate_copper
                g.treasury_copper += estate_copper
                self.guilds.dirty_guilds.add(g.id)
            for it in owned_items:
                self.crafting.set_item_owner(
                    it,
                    "guild",
                    g.id,
                    deceased.x,
                    deceased.y,
                    tick,
                    f"Bequeathed to {g.name} after passing of {deceased.name}.",
                    actor_id=deceased.id,
                    actor_name=deceased.name,
                )
            for b in owned_buildings:
                b.owner_citizen_id = None
                self.settlements.dirty_buildings.add(b.id)
            summary = f"Estate of {deceased.name} ({format_copper(estate_copper)}, {len(owned_items)} item(s)) passed to {g.name}."

        # Case 5: Persistent Unclaimed Estate (zero silent deletion of unaffiliated nomad wealth/items!)
        else:
            eid = f"est-{self._next_estate_seq:05d}"
            self._next_estate_seq += 1
            deceased.copper_balance -= estate_copper
            item_ids = []
            for it in owned_items:
                self.crafting.set_item_owner(
                    it,
                    "unclaimed",
                    eid,
                    deceased.x,
                    deceased.y,
                    tick,
                    f"Preserved in unclaimed estate {eid} after passing of unaffiliated soul {deceased.name}.",
                    actor_id=deceased.id,
                    actor_name=deceased.name,
                )
                item_ids.append(it.id)
            for b in owned_buildings:
                b.owner_citizen_id = None
                self.settlements.dirty_buildings.add(b.id)
            est = UnclaimedEstateData(
                id=eid,
                world_id=world_id,
                deceased_citizen_id=deceased.id,
                deceased_name=deceased.name,
                death_tick=tick,
                copper_balance=estate_copper,
                item_ids=item_ids,
                x=deceased.x,
                y=deceased.y,
                status="unclaimed",
            )
            self.unclaimed_estates[eid] = est
            self.dirty_estates.add(eid)
            summary = (
                f"Unclaimed estate {eid} preserved for {deceased.name} "
                f"({format_copper(estate_copper)}, {len(item_ids)} item(s))."
            )

        deceased.inheritance_settled = True
        deceased.milestones.insert(0, CitizenPersonalEvent(tick=tick, message=summary))
        dirty_citizens.add(deceased.id)
        if estate_copper >= 50 or any(it.rarity in ("rare", "epic") for it in owned_items):
            global_events.append(("INHERITANCE", summary))
            notifications.append(("INHERITANCE_TRANSFERRED", f"ESTATE SETTLED — {deceased.name}", summary, deceased.id))
        return summary

    def total_currency_in_world(
        self,
        all_citizens: List[CitizenData],
        caravans_copper: int = 0,
        escrow_copper: int = 0,
        party_copper: int = 0,
    ) -> int:
        """Exact sum of ALL integer copper across every container in the world for conservation verification."""
        c_sum = sum(max(0, int(c.copper_balance)) for c in all_citizens)
        f_sum = sum(max(0, int(getattr(f, "treasury_copper", 0))) for f in self.bloodlines.families.values())
        s_sum = sum(max(0, int(s.treasury_copper)) for s in self.settlements.settlements.values())
        g_sum = sum(max(0, int(g.treasury_copper)) for g in self.guilds.guilds.values())
        u_sum = sum(
            max(0, int(e.copper_balance))
            for e in self.unclaimed_estates.values()
            if e.status == "unclaimed"
        )
        return (
            c_sum
            + f_sum
            + s_sum
            + g_sum
            + u_sum
            + max(0, int(caravans_copper))
            + max(0, int(escrow_copper))
            + max(0, int(party_copper))
        )
