from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Weapon:
    name: str
    ammo_type: str
    damage: int
    range: float
    fire_rate: float
    pellets: int = 1
    spread: float = 0.0
    ammo_per_shot: int = 1
    bullet_time_projectile_speed: float = 0.0
    bullet_time_projectile_scale: float = 0.0
    bullet_time_projectile_texture: str = "bullet"
    bullet_time_projectile_ttl: float = 0.0


@dataclass(frozen=True)
class WeaponViewConfig:
    sprite_paths: dict[str, tuple[str, ...]]
    base_scale: float
    anchor_offset: tuple[int, int]
    idle_anim_speed: float
    fire_anim_speed: float
    fire_duration: float
    recoil_distance: float
    muzzle_flash: bool
    muzzle_flash_duration: float
    switch_duration: float
    pump_duration: float
    bob_amount: tuple[float, float]
    sway_amount: tuple[float, float]
    muzzle_anchor: tuple[float, float]
    glow_pulse_speed: float = 0.0
    glow_strength: float = 0.0
    flash_scale: float = 1.0


@dataclass(frozen=True)
class WeaponViewSnapshot:
    weapon_name: str
    state: str
    state_elapsed: float
    anim_time: float
    bob_x: float
    bob_y: float
    sway_x: float
    sway_y: float
    recoil_y: float
    transition_y: float
    flash_ratio: float


WEAPON_VIEW_CONFIGS: dict[str, WeaponViewConfig] = {
    "PISTOL": WeaponViewConfig(
        sprite_paths={
            "idle": ("weapons/pistol/pistol_idle.png",),
            "fire": (
                "weapons/pistol/pistol_fire_1.png",
                "weapons/pistol/pistol_fire_2.png",
            ),
            "switch_in": ("weapons/pistol/pistol_switch_in.png",),
            "switch_out": ("weapons/pistol/pistol_switch_out.png",),
            "flash": ("weapons/common/muzzle_flash_small.png",),
        },
        base_scale=0.52,
        anchor_offset=(126, 44),
        idle_anim_speed=4.0,
        fire_anim_speed=22.0,
        fire_duration=0.085,
        recoil_distance=9.5,
        muzzle_flash=True,
        muzzle_flash_duration=0.035,
        switch_duration=0.08,
        pump_duration=0.0,
        bob_amount=(4.5, 5.5),
        sway_amount=(6.0, 2.5),
        muzzle_anchor=(0.76, 0.18),
        flash_scale=0.85,
    ),
    "SHOTGUN": WeaponViewConfig(
        sprite_paths={
            "idle": ("weapons/shotgun/shotgun_idle.png",),
            "fire": (
                "weapons/shotgun/shotgun_fire_1.png",
                "weapons/shotgun/shotgun_fire_2.png",
            ),
            "pump": (
                "weapons/shotgun/shotgun_pump_1.png",
                "weapons/shotgun/shotgun_pump_2.png",
            ),
            "switch_in": ("weapons/shotgun/shotgun_switch_in.png",),
            "switch_out": ("weapons/shotgun/shotgun_switch_out.png",),
            "flash": ("weapons/common/muzzle_flash_large.png",),
        },
        base_scale=0.34,
        anchor_offset=(0, 56),
        idle_anim_speed=2.5,
        fire_anim_speed=15.0,
        fire_duration=0.095,
        recoil_distance=26.0,
        muzzle_flash=True,
        muzzle_flash_duration=0.055,
        switch_duration=0.11,
        pump_duration=0.18,
        bob_amount=(5.5, 6.5),
        sway_amount=(3.0, 1.6),
        muzzle_anchor=(0.84, 0.20),
        flash_scale=1.18,
    ),
    "MACHINEGUN": WeaponViewConfig(
        sprite_paths={
            "idle": (
                "weapons/machinegun/machinegun_idle_0.png",
                "weapons/machinegun/machinegun_idle_1.png",
                "weapons/machinegun/machinegun_idle_2.png",
                "weapons/machinegun/machinegun_idle_3.png",
            ),
            "fire": (
                "weapons/machinegun/machinegun_fire_0.png",
                "weapons/machinegun/machinegun_fire_1.png",
                "weapons/machinegun/machinegun_fire_2.png",
                "weapons/machinegun/machinegun_fire_3.png",
            ),
            "switch_in": ("weapons/machinegun/machinegun_switch_in.png",),
            "switch_out": ("weapons/machinegun/machinegun_switch_out.png",),
            "flash": ("weapons/common/muzzle_flash_small.png",),
        },
        base_scale=0.24,
        anchor_offset=(40, 70),
        idle_anim_speed=7.0,
        fire_anim_speed=28.0,
        fire_duration=0.06,
        recoil_distance=11.0,
        muzzle_flash=True,
        muzzle_flash_duration=0.028,
        switch_duration=0.08,
        pump_duration=0.0,
        bob_amount=(4.0, 5.0),
        sway_amount=(5.0, 2.1),
        muzzle_anchor=(0.76, 0.16),
        flash_scale=0.82,
    ),
    "PLASMA": WeaponViewConfig(
        sprite_paths={
            "idle": (
                "weapons/plasma/plasma_idle_0.png",
                "weapons/plasma/plasma_idle_1.png",
                "weapons/plasma/plasma_idle_2.png",
                "weapons/plasma/plasma_idle_3.png",
            ),
            "fire": (
                "weapons/plasma/plasma_fire_0.png",
                "weapons/plasma/plasma_fire_1.png",
                "weapons/plasma/plasma_fire_2.png",
                "weapons/plasma/plasma_fire_3.png",
            ),
            "switch_in": ("weapons/plasma/plasma_switch_in.png",),
            "switch_out": ("weapons/plasma/plasma_switch_out.png",),
            "glow_mask": ("weapons/plasma/plasma_glow_mask.png",),
        },
        base_scale=1.45,
        anchor_offset=(34, 52),
        idle_anim_speed=6.0,
        fire_anim_speed=20.0,
        fire_duration=0.12,
        recoil_distance=15.0,
        muzzle_flash=False,
        muzzle_flash_duration=0.0,
        switch_duration=0.1,
        pump_duration=0.0,
        bob_amount=(4.5, 5.5),
        sway_amount=(5.5, 2.5),
        muzzle_anchor=(0.78, 0.26),
        glow_pulse_speed=2.8,
        glow_strength=0.55,
        flash_scale=0.82,
    ),
}


class FirstPersonWeaponView:
    def __init__(self, initial_weapon: str) -> None:
        self.display_weapon = initial_weapon
        self.pending_weapon: str | None = None
        self.state = "idle"
        self.state_elapsed = 0.0
        self.anim_time = 0.0
        self.bob_phase = 0.0
        self.bob_strength = 0.0
        self.sway_x = 0.0
        self.sway_y = 0.0
        self.recoil = 0.0
        self.flash_timer = 0.0

    def switch_to(self, weapon_name: str) -> None:
        if weapon_name == self.pending_weapon:
            return
        if weapon_name == self.display_weapon and self.pending_weapon is None:
            return
        self.pending_weapon = weapon_name
        self.state = "switch_out"
        self.state_elapsed = 0.0

    def trigger_fire(self, weapon_name: str) -> None:
        cfg = WEAPON_VIEW_CONFIGS.get(weapon_name, WEAPON_VIEW_CONFIGS["PISTOL"])
        self.display_weapon = weapon_name
        self.pending_weapon = None
        self.state = "fire"
        self.state_elapsed = 0.0
        self.recoil = max(self.recoil, cfg.recoil_distance)
        if cfg.muzzle_flash:
            self.flash_timer = cfg.muzzle_flash_duration

    def update(self, dt: float, moving: bool, mouse_dx: float) -> None:
        cfg = WEAPON_VIEW_CONFIGS.get(self.display_weapon, WEAPON_VIEW_CONFIGS["PISTOL"])
        self.anim_time += dt

        target_bob = 1.0 if moving else 0.0
        self.bob_strength += (target_bob - self.bob_strength) * min(1.0, dt * 10.0)
        self.bob_phase += dt * (6.5 + self.bob_strength * 7.0)

        target_sway_x = max(-1.0, min(1.0, -mouse_dx * 0.035)) * cfg.sway_amount[0]
        target_sway_y = -abs(target_sway_x) * 0.08
        self.sway_x += (target_sway_x - self.sway_x) * min(1.0, dt * 14.0)
        self.sway_y += (target_sway_y - self.sway_y) * min(1.0, dt * 12.0)

        self.recoil += (0.0 - self.recoil) * min(1.0, dt * 18.0)
        self.flash_timer = max(0.0, self.flash_timer - dt)

        if self.state == "idle":
            return

        self.state_elapsed += dt
        duration = self._state_duration(cfg, self.state)
        if duration <= 0.0 or self.state_elapsed < duration:
            return

        if self.state == "switch_out" and self.pending_weapon is not None:
            self.display_weapon = self.pending_weapon
            self.pending_weapon = None
            self.state = "switch_in"
            self.state_elapsed = 0.0
            return

        if self.state == "fire" and cfg.pump_duration > 0.0:
            self.state = "pump"
            self.state_elapsed = 0.0
            self.recoil = max(self.recoil, cfg.recoil_distance * 0.28)
            return

        self.state = "idle"
        self.state_elapsed = 0.0

    def snapshot(self) -> WeaponViewSnapshot:
        cfg = WEAPON_VIEW_CONFIGS.get(self.display_weapon, WEAPON_VIEW_CONFIGS["PISTOL"])
        bob_x = math.sin(self.bob_phase) * cfg.bob_amount[0] * self.bob_strength
        bob_y = abs(math.cos(self.bob_phase * 0.9)) * cfg.bob_amount[1] * self.bob_strength
        transition_y = 0.0
        if self.state in {"switch_out", "switch_in"}:
            duration = max(0.001, self._state_duration(cfg, self.state))
            progress = max(0.0, min(1.0, self.state_elapsed / duration))
            if self.state == "switch_out":
                transition_y = progress * 46.0
            else:
                transition_y = (1.0 - progress) * 46.0
        flash_ratio = 0.0
        if cfg.muzzle_flash and cfg.muzzle_flash_duration > 0.0:
            flash_ratio = max(0.0, min(1.0, self.flash_timer / cfg.muzzle_flash_duration))
        return WeaponViewSnapshot(
            weapon_name=self.display_weapon,
            state=self.state,
            state_elapsed=self.state_elapsed,
            anim_time=self.anim_time,
            bob_x=bob_x,
            bob_y=bob_y,
            sway_x=self.sway_x,
            sway_y=self.sway_y,
            recoil_y=-self.recoil,
            transition_y=transition_y,
            flash_ratio=flash_ratio,
        )

    @staticmethod
    def _state_duration(cfg: WeaponViewConfig, state: str) -> float:
        if state == "fire":
            return cfg.fire_duration
        if state == "pump":
            return cfg.pump_duration
        if state in {"switch_in", "switch_out"}:
            return cfg.switch_duration
        return 0.0


class WeaponSystem:
    def __init__(self) -> None:
        self.weapons = [
            Weapon(
                name="PISTOL",
                ammo_type="bullets",
                damage=15,
                range=1000.0,
                fire_rate=3.0,
                pellets=1,
                spread=0.0075,
                ammo_per_shot=1,
                bullet_time_projectile_speed=8.4,
                bullet_time_projectile_scale=0.28,
                bullet_time_projectile_texture="player_bullet_pistol",
                bullet_time_projectile_ttl=1.8,
            ),
            Weapon(
                name="SHOTGUN",
                ammo_type="shells",
                damage=9,
                range=6.0,
                fire_rate=1.0,
                pellets=6,
                spread=0.14,
                ammo_per_shot=1,
            ),
            Weapon(
                name="MACHINEGUN",
                ammo_type="bullets",
                damage=11,
                range=1000.0,
                fire_rate=10.0,
                pellets=1,
                spread=0.022,
                ammo_per_shot=1,
                bullet_time_projectile_speed=12.0,
                bullet_time_projectile_scale=0.22,
                bullet_time_projectile_texture="player_bullet_machinegun",
                bullet_time_projectile_ttl=1.45,
            ),
            Weapon(
                name="PLASMA",
                ammo_type="cells",
                damage=85,
                range=12.0,
                fire_rate=0.8,
                pellets=1,
                spread=0.0,
                ammo_per_shot=1,
            ),
        ]
        self.weapon_index = {weapon.name: idx for idx, weapon in enumerate(self.weapons)}
        self.unlocked = {"PISTOL", "SHOTGUN", "PLASMA"}
        self.current = 0
        self.cooldown = 0.0
        self.ammo = {
            "bullets": 50,
            "shells": 10,
            "cells": 6,
        }
        self.max_ammo = {
            "bullets": 200,
            "shells": 50,
            "cells": 40,
        }

    def update(self, dt: float) -> None:
        self.cooldown = max(0.0, self.cooldown - dt)

    def is_unlocked(self, weapon_name: str) -> bool:
        return weapon_name in self.unlocked

    def switch(self, index: int) -> bool:
        if not (0 <= index < len(self.weapons)):
            return False
        if not self.is_unlocked(self.weapons[index].name):
            return False
        if index != self.current:
            self.current = index
            return True
        return False

    def cycle(self, step: int) -> bool:
        if not self.weapons:
            return False
        direction = 1 if step >= 0 else -1
        for offset in range(1, len(self.weapons) + 1):
            index = (self.current + direction * offset) % len(self.weapons)
            if self.is_unlocked(self.weapons[index].name):
                self.current = index
                return True
        return False

    def current_weapon(self) -> Weapon:
        current = self.weapons[self.current]
        if self.is_unlocked(current.name):
            return current
        for index, weapon in enumerate(self.weapons):
            if self.is_unlocked(weapon.name):
                self.current = index
                return weapon
        self.current = 0
        return self.weapons[0]

    def ammo_for_current(self) -> int:
        weapon = self.current_weapon()
        return self.ammo.get(weapon.ammo_type, 0)

    def unlock_weapon(self, weapon_name: str, ammo_bonus: int = 0, auto_switch: bool = True) -> tuple[bool, int]:
        weapon = next((item for item in self.weapons if item.name == weapon_name), None)
        if weapon is None:
            return False, 0
        unlocked_now = weapon_name not in self.unlocked
        self.unlocked.add(weapon_name)
        ammo_added = self.add_ammo(weapon.ammo_type, ammo_bonus) if ammo_bonus > 0 else 0
        if auto_switch and unlocked_now:
            self.current = self.weapon_index.get(weapon_name, self.current)
        return unlocked_now, ammo_added

    def try_fire(self) -> Weapon | None:
        weapon = self.current_weapon()
        if not self.is_unlocked(weapon.name):
            return None
        if self.cooldown > 0.0:
            return None
        if self.ammo.get(weapon.ammo_type, 0) < weapon.ammo_per_shot:
            return None

        self.ammo[weapon.ammo_type] -= weapon.ammo_per_shot
        self.cooldown = 1.0 / weapon.fire_rate
        return weapon

    def add_ammo(self, ammo_type: str, amount: int) -> int:
        if amount <= 0:
            return 0
        current = self.ammo.get(ammo_type, 0)
        cap = self.max_ammo.get(ammo_type, current)
        if current >= cap:
            return 0
        new_value = min(cap, current + amount)
        self.ammo[ammo_type] = new_value
        return new_value - current
