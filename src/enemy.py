from __future__ import annotations

import math
import random

from .projectiles import Fireball
from .sprites import Sprite


class Enemy(Sprite):
    def __init__(
        self,
        x: float,
        y: float,
        texture_id: str = "imp",
        scale: float = 1.1,
        health: int = 60,
        speed: float = 1.2,
        damage: int = 8,
        aggro_range: float = 7.0,
        attack_range: float = 0.7,
        attack_cooldown: float = 0.9,
    ) -> None:
        self.base_texture = texture_id
        super().__init__(x, y, f"{texture_id}_0", scale)
        self.health = health
        self.max_health = health
        self.speed = speed
        self.damage = damage
        self.aggro_range = aggro_range
        self.attack_range = attack_range
        self.attack_cooldown = attack_cooldown
        self.cooldown = 0.0
        self.attack_timer = 0.0
        self.anim_timer = 0.0
        self.anim_speed = 6.0
        self.hurt_timer = 0.0
        self.push_x = 0.0
        self.push_y = 0.0
        self.push_decay = 8.0
        self.just_attacked = False
        self.just_died = False
        self.alive = True
        self.render_when_dead = True

    def update(self, dt: float, player: object, is_wall) -> None:
        if not self.alive:
            return

        self.just_attacked = False
        self.just_died = False
        self.cooldown = max(0.0, self.cooldown - dt)
        self._apply_push(dt, is_wall)
        self._tick_animation(dt)
        if self.attack_timer > 0.0 and self.hurt_timer <= 0.0:
            self.texture_id = f"{self.base_texture}_attack"

        dx = player.x - self.x
        dy = player.y - self.y
        dist = math.hypot(dx, dy)

        if dist > self.aggro_range:
            return

        if not _line_of_sight(self.x, self.y, player.x, player.y, is_wall):
            return

        if dist <= self.attack_range:
            if self.cooldown <= 0.0:
                player.apply_damage(self.damage)
                self.cooldown = self.attack_cooldown
                self.just_attacked = True
            return

        # Chase
        if dist > 0.0001:
            step = self.speed * dt
            move_x = dx / dist * step
            move_y = dy / dist * step

            new_x = self.x + move_x
            if not is_wall(int(new_x), int(self.y)):
                self.x = new_x
            new_y = self.y + move_y
            if not is_wall(int(self.x), int(new_y)):
                self.y = new_y

    def take_damage(self, amount: int, dir_x: float | None = None, dir_y: float | None = None) -> None:
        if not self.alive:
            return
        self.hurt_timer = 0.12
        if dir_x is not None and dir_y is not None:
            self.push_x += dir_x * 2.2
            self.push_y += dir_y * 2.2
        self.health -= amount
        if self.health <= 0:
            self.alive = False
            self.just_died = True
            self.texture_id = f"{self.base_texture}_dead"

    def _tick_animation(self, dt: float) -> None:
        if not self.alive:
            return
        self.anim_timer += dt
        if self.hurt_timer > 0.0:
            self.hurt_timer = max(0.0, self.hurt_timer - dt)
            self.texture_id = f"{self.base_texture}_hurt"
            return
        frame = int(self.anim_timer * self.anim_speed) % 2
        self.texture_id = f"{self.base_texture}_{frame}"

    def _apply_push(self, dt: float, is_wall) -> None:
        if abs(self.push_x) + abs(self.push_y) < 0.0001:
            return
        move_x = self.push_x * dt
        move_y = self.push_y * dt
        new_x = self.x + move_x
        if not is_wall(int(new_x), int(self.y)):
            self.x = new_x
        new_y = self.y + move_y
        if not is_wall(int(self.x), int(new_y)):
            self.y = new_y
        decay = max(0.0, 1.0 - self.push_decay * dt)
        self.push_x *= decay
        self.push_y *= decay


class Lich(Enemy):
    def __init__(
        self,
        x: float,
        y: float,
        texture_id: str = "lich",
        scale: float = 1.15,
    ) -> None:
        super().__init__(
            x,
            y,
            texture_id=texture_id,
            scale=scale,
            health=90,
            speed=0.9,
            damage=0,
            aggro_range=9.0,
            attack_range=8.0,
            attack_cooldown=1.6,
        )
        self.projectile_speed = 2.6
        self.projectile_damage = 35
        self.preferred_min = 2.8

    def update(self, dt: float, player: object, is_wall) -> Fireball | None:
        if not self.alive:
            return None

        self.just_attacked = False
        self.just_died = False
        self.cooldown = max(0.0, self.cooldown - dt)
        self._apply_push(dt, is_wall)
        self._tick_animation(dt)
        if self.attack_timer > 0.0 and self.hurt_timer <= 0.0:
            self.texture_id = f"{self.base_texture}_attack"

        dx = player.x - self.x
        dy = player.y - self.y
        dist = math.hypot(dx, dy)

        if dist > self.aggro_range:
            return None

        if not _line_of_sight(self.x, self.y, player.x, player.y, is_wall):
            return None

        # Keep distance
        if dist < self.preferred_min and dist > 0.001:
            step = self.speed * dt
            move_x = -dx / dist * step
            move_y = -dy / dist * step
            new_x = self.x + move_x
            if not is_wall(int(new_x), int(self.y)):
                self.x = new_x
            new_y = self.y + move_y
            if not is_wall(int(self.x), int(new_y)):
                self.y = new_y
            return None

        if dist <= self.attack_range and self.cooldown <= 0.0:
            if dist > 0.001:
                dir_x = dx / dist
                dir_y = dy / dist
            else:
                dir_x, dir_y = 1.0, 0.0
            self.cooldown = self.attack_cooldown
            self.just_attacked = True
            return Fireball(
                self.x + dir_x * 0.3,
                self.y + dir_y * 0.3,
                dir_x,
                dir_y,
                self.projectile_speed,
                self.projectile_damage,
            )

        # Slow chase if too far
        if dist > self.attack_range and dist > 0.001:
            step = self.speed * dt
            move_x = dx / dist * step
            move_y = dy / dist * step
            new_x = self.x + move_x
            if not is_wall(int(new_x), int(self.y)):
                self.x = new_x
            new_y = self.y + move_y
            if not is_wall(int(self.x), int(new_y)):
                self.y = new_y

        return None


class Trooper(Enemy):
    def __init__(
        self,
        x: float,
        y: float,
        texture_id: str = "trooper",
        scale: float = 1.05,
    ) -> None:
        super().__init__(
            x,
            y,
            texture_id=texture_id,
            scale=scale,
            health=70,
            speed=1.1,
            damage=10,
            aggro_range=8.5,
            attack_range=5.5,
            attack_cooldown=0.9,
        )
        self.preferred_min = 2.2
        self.projectile_speed = 6.5
        self.projectile_damage = 12
        self.attack_timer = 0.0
        self.burst_count = 0
        self.burst_timer = 0.0
        self.burst_delay = 0.12
        self.fire_dir_x = 1.0
        self.fire_dir_y = 0.0

    def update(self, dt: float, player: object, is_wall) -> "TrooperBullet | None":
        if not self.alive:
            return

        self.just_attacked = False
        self.just_died = False
        self.cooldown = max(0.0, self.cooldown - dt)
        self.attack_timer = max(0.0, self.attack_timer - dt)
        if self.burst_count > 0:
            self.burst_timer -= dt
            if self.burst_timer <= 0.0:
                self.burst_timer = self.burst_delay
                self.burst_count -= 1
                spread = random.uniform(-0.12, 0.12)
                cos_s = math.cos(spread)
                sin_s = math.sin(spread)
                dir_x = self.fire_dir_x * cos_s - self.fire_dir_y * sin_s
                dir_y = self.fire_dir_x * sin_s + self.fire_dir_y * cos_s
                self.attack_timer = 0.12
                from .projectiles import TrooperBullet

                return TrooperBullet(
                    self.x + dir_x * 0.4,
                    self.y + dir_y * 0.4,
                    dir_x,
                    dir_y,
                    self.projectile_speed,
                    self.projectile_damage,
                )
        self._apply_push(dt, is_wall)
        self._tick_animation(dt)

        dx = player.x - self.x
        dy = player.y - self.y
        dist = math.hypot(dx, dy)

        if dist > self.aggro_range:
            return None

        if not _line_of_sight(self.x, self.y, player.x, player.y, is_wall):
            return None

        if dist < self.preferred_min and dist > 0.001:
            step = self.speed * dt
            move_x = -dx / dist * step
            move_y = -dy / dist * step
            new_x = self.x + move_x
            if not is_wall(int(new_x), int(self.y)):
                self.x = new_x
            new_y = self.y + move_y
            if not is_wall(int(self.x), int(new_y)):
                self.y = new_y
            return None

        if dist <= self.attack_range:
            if self.cooldown <= 0.0:
                if dist > 0.001:
                    dir_x = dx / dist
                    dir_y = dy / dist
                else:
                    dir_x, dir_y = 1.0, 0.0
                self.cooldown = self.attack_cooldown
                self.just_attacked = True
                self.attack_timer = 0.18
                self.fire_dir_x = dir_x
                self.fire_dir_y = dir_y
                self.burst_count = 3
                self.burst_timer = 0.0
                return None
            return None

        if dist > 0.001:
            step = self.speed * dt
            move_x = dx / dist * step
            move_y = dy / dist * step
            new_x = self.x + move_x
            if not is_wall(int(new_x), int(self.y)):
                self.x = new_x
            new_y = self.y + move_y
            if not is_wall(int(self.x), int(new_y)):
                self.y = new_y
        return None


class Spider(Enemy):
    def __init__(
        self,
        x: float,
        y: float,
        texture_id: str = "spider",
        scale: float = 1.4,
    ) -> None:
        super().__init__(
            x,
            y,
            texture_id=texture_id,
            scale=scale,
            health=140,
            speed=0.8,
            damage=18,
            aggro_range=9.0,
            attack_range=0.9,
            attack_cooldown=0.8,
        )
        self.attack_range = 6.0
        self.projectile_speed = 3.2
        self.projectile_damage = 16
        self.attack_timer = 0.0

    def update(self, dt: float, player: object, is_wall) -> "SpiderSpit | None":
        if not self.alive:
            return None

        self.just_attacked = False
        self.just_died = False
        self.cooldown = max(0.0, self.cooldown - dt)
        self.attack_timer = max(0.0, self.attack_timer - dt)
        self._apply_push(dt, is_wall)
        self._tick_animation(dt)

        dx = player.x - self.x
        dy = player.y - self.y
        dist = math.hypot(dx, dy)

        if dist > self.aggro_range:
            return None

        if not _line_of_sight(self.x, self.y, player.x, player.y, is_wall):
            return None

        if dist <= self.attack_range and self.cooldown <= 0.0:
            if dist > 0.001:
                dir_x = dx / dist
                dir_y = dy / dist
            else:
                dir_x, dir_y = 1.0, 0.0
            self.cooldown = self.attack_cooldown
            self.just_attacked = True
            self.attack_timer = 0.2
            from .projectiles import SpiderSpit

            return SpiderSpit(
                self.x + dir_x * 0.35,
                self.y + dir_y * 0.35,
                dir_x,
                dir_y,
                self.projectile_speed,
                self.projectile_damage,
            )

        if dist > 0.001:
            step = self.speed * dt
            move_x = dx / dist * step
            move_y = dy / dist * step
            new_x = self.x + move_x
            if not is_wall(int(new_x), int(self.y)):
                self.x = new_x
            new_y = self.y + move_y
            if not is_wall(int(self.x), int(new_y)):
                self.y = new_y

        return None


class SpiderBoss(Spider):
    def __init__(
        self,
        x: float,
        y: float,
        texture_id: str = "enemy_spider_boss",
        scale: float = 1.6,
    ) -> None:
        super().__init__(x, y, texture_id=texture_id, scale=scale)
        self.health = 260
        self.damage = 24
        self.attack_range = 7.0
        self.attack_cooldown = 0.7


class Octopus(Enemy):
    def __init__(
        self,
        x: float,
        y: float,
        texture_id: str = "octo",
        scale: float = 1.45,
    ) -> None:
        super().__init__(
            x,
            y,
            texture_id=texture_id,
            scale=scale,
            health=165,
            speed=0.74,
            damage=0,
            aggro_range=10.5,
            attack_range=7.2,
            attack_cooldown=1.75,
        )
        self.preferred_min = 2.4
        self.projectile_speed = 2.45
        self.projectile_damage = 28
        self.weave_phase = random.uniform(0.0, math.tau)

    def update(self, dt: float, player: object, is_wall) -> "OctoInkBolt | None":
        if not self.alive:
            return None

        self.just_attacked = False
        self.just_died = False
        self.cooldown = max(0.0, self.cooldown - dt)
        self.attack_timer = max(0.0, self.attack_timer - dt)
        self.weave_phase += dt * 1.8
        self._apply_push(dt, is_wall)
        self._tick_animation(dt)
        if self.attack_timer > 0.0 and self.hurt_timer <= 0.0:
            self.texture_id = f"{self.base_texture}_attack"

        dx = player.x - self.x
        dy = player.y - self.y
        dist = math.hypot(dx, dy)

        if dist > self.aggro_range:
            return None

        if not _line_of_sight(self.x, self.y, player.x, player.y, is_wall):
            return None

        if dist < self.preferred_min and dist > 0.001:
            step = self.speed * dt * 0.95
            move_x = -dx / dist * step
            move_y = -dy / dist * step
            new_x = self.x + move_x
            if not is_wall(int(new_x), int(self.y)):
                self.x = new_x
            new_y = self.y + move_y
            if not is_wall(int(self.x), int(new_y)):
                self.y = new_y
            return None

        if dist <= self.attack_range and self.cooldown <= 0.0:
            if dist > 0.001:
                dir_x = dx / dist
                dir_y = dy / dist
            else:
                dir_x, dir_y = 1.0, 0.0
            self.cooldown = self.attack_cooldown
            self.just_attacked = True
            self.attack_timer = 0.32
            from .projectiles import OctoInkBolt

            return OctoInkBolt(
                self.x + dir_x * 0.45,
                self.y + dir_y * 0.45,
                dir_x,
                dir_y,
                self.projectile_speed,
                self.projectile_damage,
            )

        if dist > 0.001:
            step = self.speed * dt
            dir_x = dx / dist
            dir_y = dy / dist
            side_x = -dir_y
            side_y = dir_x
            weave = math.sin(self.weave_phase) * 0.28
            move_x = dir_x * step + side_x * step * weave
            move_y = dir_y * step + side_y * step * weave
            new_x = self.x + move_x
            if not is_wall(int(new_x), int(self.y)):
                self.x = new_x
            new_y = self.y + move_y
            if not is_wall(int(self.x), int(new_y)):
                self.y = new_y

        return None

    def _tick_animation(self, dt: float) -> None:
        if not self.alive:
            return
        self.anim_timer += dt
        if self.hurt_timer > 0.0:
            self.hurt_timer = max(0.0, self.hurt_timer - dt)
            self.texture_id = f"{self.base_texture}_hurt"
            return
        if self.attack_timer > 0.0:
            self.texture_id = f"{self.base_texture}_attack"
            return
        if self.health <= self.max_health * 0.33:
            frame = int(self.anim_timer * 3.0) % 2
            self.texture_id = f"{self.base_texture}_near_death" if frame == 0 else f"{self.base_texture}_0"
            return
        frame = int(self.anim_timer * self.anim_speed) % 2
        self.texture_id = f"{self.base_texture}_{frame}"

def _line_of_sight(x0: float, y0: float, x1: float, y1: float, is_wall) -> bool:
    dx = x1 - x0
    dy = y1 - y0
    dist = math.hypot(dx, dy)
    if dist <= 0.01:
        return True

    steps = max(2, int(dist / 0.12))
    for i in range(1, steps):
        t = i / steps
        x = x0 + dx * t
        y = y0 + dy * t
        if is_wall(int(x), int(y)):
            return False
    return True
