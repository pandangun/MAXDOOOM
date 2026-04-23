from __future__ import annotations

import math
import random

from .sprites import Sprite


class Particle(Sprite):
    def __init__(
        self,
        x: float,
        y: float,
        texture_id: str,
        vx: float,
        vy: float,
        ttl: float,
        scale: float,
    ) -> None:
        super().__init__(x, y, texture_id, scale)
        self.vx = vx
        self.vy = vy
        self.ttl = ttl
        self.max_ttl = ttl
        self.alpha = 1.0
        self.alive = True

    def update(self, dt: float, is_wall) -> None:
        if not self.alive:
            return
        self.ttl -= dt
        if self.ttl <= 0.0:
            self.alive = False
            return
        self.alpha = max(0.0, self.ttl / self.max_ttl)
        new_x = self.x + self.vx * dt
        new_y = self.y + self.vy * dt
        if not is_wall(int(new_x), int(new_y)):
            self.x = new_x
            self.y = new_y
        else:
            self.vx *= 0.2
            self.vy *= 0.2


class BloodPool(Sprite):
    def __init__(
        self,
        x: float,
        y: float,
        scale: float = 0.85,
        ttl: float = 8.0,
        alpha: float = 0.9,
    ) -> None:
        super().__init__(x, y, "blood_pool", scale)
        self.render_mode = "floor_decal"
        self.alive = True
        self.ttl = ttl
        self.max_ttl = self.ttl
        self.base_alpha = alpha
        self.alpha = alpha

    def update(self, dt: float, is_wall) -> None:
        self.ttl -= dt
        if self.ttl <= 0.0:
            self.alive = False
            return
        self.alpha = self.base_alpha * max(0.0, self.ttl / self.max_ttl)


class PoisonPool(Sprite):
    def __init__(self, x: float, y: float) -> None:
        super().__init__(x, y, "poison_pool", 1.0)
        self.render_mode = "floor_decal"
        self.alive = True
        self.ttl = 6.0
        self.max_ttl = self.ttl
        self.alpha = 0.85
        self.tick = 0.0
        self.damage = 4

    def update_with_player(self, dt: float, is_wall, player) -> None:
        self.ttl -= dt
        if self.ttl <= 0.0:
            self.alive = False
            return
        self.alpha = 0.85 * max(0.0, self.ttl / self.max_ttl)
        if player is None:
            return
        self.tick -= dt
        if self.tick <= 0.0:
            if math.hypot(self.x - player.x, self.y - player.y) < 0.8:
                player.apply_damage(self.damage)
                self.tick = 0.6


def spawn_blood(x: float, y: float, dir_x: float, dir_y: float, heavy: bool) -> list[Sprite]:
    particles: list[Sprite] = []
    count = 10 if heavy else 6
    base_speed = 1.6 if heavy else 1.2
    for _ in range(count):
        spread_x = dir_x + random.uniform(-0.6, 0.6)
        spread_y = dir_y + random.uniform(-0.6, 0.6)
        speed = base_speed * random.uniform(0.6, 1.2)
        ttl = random.uniform(0.35, 0.7)
        scale = random.uniform(0.25, 0.4)
        particles.append(
            Particle(
                x + random.uniform(-0.05, 0.05),
                y + random.uniform(-0.05, 0.05),
                "blood",
                spread_x * speed,
                spread_y * speed,
                ttl,
                scale,
            )
        )
    if heavy:
        particles.append(BloodPool(x, y, 0.9, 9.0, 0.95))
    else:
        # Even light hits leave a small floor stain; the flying particles stay short-lived.
        particles.append(BloodPool(x, y, 0.38, 3.2, 0.45))
    return particles
