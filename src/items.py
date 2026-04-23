from __future__ import annotations

import math

from .sprites import Sprite


class Item(Sprite):
    def __init__(
        self,
        x: float,
        y: float,
        kind: str,
        amount: int,
        scale: float = 0.6,
    ) -> None:
        if kind.startswith("weapon_") and scale == 0.6:
            scale = 0.8
        super().__init__(x, y, kind, scale)
        self.kind = kind
        self.amount = amount
        self.alive = True

    def can_pickup(self, player) -> bool:
        if self.kind == "medkit":
            return player.health < player.max_health
        if self.kind == "armor":
            return player.armor < player.max_armor
        return True

    def try_pickup(self, player, weapon_system, bullet_time=None) -> str | None:
        if not self.alive:
            return None

        if self.kind == "medkit":
            healed = player.heal(self.amount)
            if healed <= 0:
                return None
            self.alive = False
            return f"Picked up medkit +{healed}"

        if self.kind == "armor":
            added = player.add_armor(self.amount)
            if added <= 0:
                return None
            self.alive = False
            return f"Picked up armor +{added}"

        if self.kind == "ammo_bullets":
            added = weapon_system.add_ammo("bullets", self.amount)
            if added <= 0:
                return None
            self.alive = False
            return f"Picked up bullets +{added}"

        if self.kind == "ammo_shells":
            added = weapon_system.add_ammo("shells", self.amount)
            if added <= 0:
                return None
            self.alive = False
            return f"Picked up shells +{added}"

        if self.kind == "ammo_cells":
            added = weapon_system.add_ammo("cells", self.amount)
            if added <= 0:
                return None
            self.alive = False
            return f"Picked up cells +{added}"

        if self.kind == "hourglass":
            if bullet_time is None:
                return None
            added = bullet_time.add_charge(float(self.amount))
            if added <= 0.0:
                return None
            self.alive = False
            return f"Picked up hourglass +{int(round(added))} focus"

        weapon_pickups = {
            "weapon_shotgun": ("SHOTGUN", "shells"),
            "weapon_machinegun": ("MACHINEGUN", "bullets"),
            "weapon_plasma": ("PLASMA", "cells"),
        }
        if self.kind in weapon_pickups:
            weapon_name, ammo_label = weapon_pickups[self.kind]
            unlocked, ammo_added = weapon_system.unlock_weapon(weapon_name, ammo_bonus=self.amount, auto_switch=True)
            if not unlocked and ammo_added <= 0:
                return None
            self.alive = False
            if unlocked:
                ammo_text = f" +{ammo_added} {ammo_label}" if ammo_added > 0 else ""
                return f"Picked up {weapon_name.lower()}{ammo_text}"
            return f"Picked up {ammo_label} +{ammo_added}"

        return None


def within_pickup_range(item: Item, px: float, py: float) -> bool:
    return math.hypot(item.x - px, item.y - py) < 0.6
