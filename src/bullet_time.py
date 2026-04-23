from __future__ import annotations

from dataclasses import dataclass

from .settings import (
    BULLET_TIME_DRAIN_PER_SECOND,
    BULLET_TIME_EMPTY_COOLDOWN,
    BULLET_TIME_ENABLED,
    BULLET_TIME_MAX_CHARGE,
    BULLET_TIME_MIN_CHARGE,
    BULLET_TIME_PLAYER_SCALE,
    BULLET_TIME_RECHARGE_PER_SECOND,
    BULLET_TIME_SCALE,
)


@dataclass
class BulletTimeController:
    charge: float = BULLET_TIME_MAX_CHARGE
    active: bool = False
    cooldown: float = 0.0
    visual_strength: float = 0.0

    def reset(self) -> None:
        self.charge = BULLET_TIME_MAX_CHARGE
        self.active = False
        self.cooldown = 0.0
        self.visual_strength = 0.0

    def update(self, dt: float) -> None:
        if dt <= 0.0:
            return

        self.cooldown = max(0.0, self.cooldown - dt)
        if self.active and not BULLET_TIME_ENABLED:
            self.active = False

        if self.active:
            self.charge = max(0.0, self.charge - BULLET_TIME_DRAIN_PER_SECOND * dt)
            if self.charge <= 0.0:
                self.active = False
                self.cooldown = BULLET_TIME_EMPTY_COOLDOWN
        else:
            self.charge = min(BULLET_TIME_MAX_CHARGE, self.charge + BULLET_TIME_RECHARGE_PER_SECOND * dt)

        target_visual = 1.0 if self.active else 0.0
        blend_speed = min(1.0, dt * 7.5)
        self.visual_strength += (target_visual - self.visual_strength) * blend_speed

    def toggle(self) -> str:
        if not BULLET_TIME_ENABLED:
            return "disabled"
        if self.active:
            self.active = False
            return "off"
        if self.cooldown > 0.0:
            return "cooldown"
        if self.charge < BULLET_TIME_MIN_CHARGE:
            return "low"
        self.active = True
        return "on"

    def add_charge(self, amount: float) -> float:
        if amount <= 0.0:
            return 0.0
        current = self.charge
        self.charge = min(BULLET_TIME_MAX_CHARGE, self.charge + amount)
        return self.charge - current

    @property
    def world_scale(self) -> float:
        return BULLET_TIME_SCALE if self.active else 1.0

    @property
    def player_scale(self) -> float:
        return BULLET_TIME_PLAYER_SCALE if self.active else 1.0

    @property
    def ratio(self) -> float:
        if BULLET_TIME_MAX_CHARGE <= 0.0:
            return 0.0
        return max(0.0, min(1.0, self.charge / BULLET_TIME_MAX_CHARGE))
