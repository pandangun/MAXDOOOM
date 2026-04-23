from __future__ import annotations

import math
import random
from typing import Iterable

from .settings import FOV, HALF_FOV, SCREEN_HEIGHT, SCREEN_WIDTH
from .utils import normalize_angle
from .weapons import Weapon


def apply_shot(
    weapon: Weapon,
    player: object,
    enemies: Iterable[object],
    z_buffer: list[float],
) -> list[tuple[object, float, float]]:
    hits: list[tuple[object, float, float]] = []
    pellets = max(1, weapon.pellets)

    for _ in range(pellets):
        offset = random.uniform(-weapon.spread / 2, weapon.spread / 2)
        pellet_angle = player.angle + offset
        pellet_x = int(SCREEN_WIDTH / 2 + (offset / FOV) * SCREEN_WIDTH)
        if pellet_x < 0 or pellet_x >= SCREEN_WIDTH:
            continue

        best_target = None
        best_dist = 1e9

        for enemy in enemies:
            if not getattr(enemy, "alive", True):
                continue
            proj = _project_sprite(player.x, player.y, player.angle, enemy.x, enemy.y, enemy.scale)
            if proj is None:
                continue
            screen_x, size, distance, angle_to = proj
            if distance > weapon.range:
                continue

            if abs(screen_x - pellet_x) > size / 2:
                continue

            delta_ray = normalize_angle(angle_to - pellet_angle)
            perp_dist = distance * math.cos(delta_ray)
            if perp_dist <= 0:
                continue
            if perp_dist >= z_buffer[pellet_x] - 0.05:
                continue

            if distance < best_dist:
                best_dist = distance
                best_target = enemy

        if best_target is not None:
            dx = best_target.x - player.x
            dy = best_target.y - player.y
            dist = math.hypot(dx, dy)
            if dist > 0.001:
                dir_x = dx / dist
                dir_y = dy / dist
            else:
                dir_x, dir_y = 1.0, 0.0
            best_target.take_damage(weapon.damage, dir_x, dir_y)
            hits.append((best_target, dir_x, dir_y))

    return hits


def _project_sprite(
    px: float,
    py: float,
    p_angle: float,
    sx: float,
    sy: float,
    scale: float,
) -> tuple[float, float, float, float] | None:
    dx = sx - px
    dy = sy - py
    distance = math.hypot(dx, dy)
    if distance <= 0.01:
        return None

    angle_to = math.atan2(dy, dx)
    delta = normalize_angle(angle_to - p_angle)
    if abs(delta) > HALF_FOV + 0.2:
        return None

    perp_dist = distance * math.cos(delta)
    if perp_dist <= 0.01:
        return None

    screen_x = (0.5 + delta / FOV) * SCREEN_WIDTH
    size = SCREEN_HEIGHT / perp_dist * scale
    return screen_x, size, distance, angle_to
