from __future__ import annotations

import math

from .sprites import Sprite


class Fireball(Sprite):
    def __init__(
        self,
        x: float,
        y: float,
        dx: float,
        dy: float,
        speed: float,
        damage: int,
        scale: float = 0.8,
    ) -> None:
        super().__init__(x, y, "fireball", scale)
        self.dx = dx
        self.dy = dy
        self.speed = speed
        self.damage = damage
        self.alive = True
        self.ttl = 4.0

    def update(self, dt: float, player, is_wall):
        if not self.alive:
            return None

        self.ttl -= dt
        if self.ttl <= 0:
            self.alive = False
            return None

        move_x = self.dx * self.speed * dt
        move_y = self.dy * self.speed * dt
        new_x = self.x + move_x
        new_y = self.y + move_y

        if is_wall(int(new_x), int(new_y)):
            self.alive = False
            return None

        self.x = new_x
        self.y = new_y

        if math.hypot(self.x - player.x, self.y - player.y) < 0.45:
            player.apply_damage(self.damage)
            self.alive = False
        return None


class PlasmaBall(Sprite):
    def __init__(
        self,
        x: float,
        y: float,
        dx: float,
        dy: float,
        speed: float,
        damage: int,
        scale: float = 0.7,
    ) -> None:
        super().__init__(x, y, "plasma", scale)
        self.dx = dx
        self.dy = dy
        self.speed = speed
        self.damage = damage
        self.alive = True
        self.ttl = 4.5

    def update_with_enemies(self, dt: float, player, enemies, is_wall):
        if not self.alive:
            return None

        self.ttl -= dt
        if self.ttl <= 0:
            self.alive = False
            return None

        move_x = self.dx * self.speed * dt
        move_y = self.dy * self.speed * dt
        new_x = self.x + move_x
        new_y = self.y + move_y

        if is_wall(int(new_x), int(new_y)):
            self.alive = False
            return None

        self.x = new_x
        self.y = new_y

        for enemy in enemies:
            if not getattr(enemy, "alive", True):
                continue
            if math.hypot(self.x - enemy.x, self.y - enemy.y) < 0.5:
                dx = enemy.x - self.x
                dy = enemy.y - self.y
                dist = math.hypot(dx, dy)
                if dist > 0.001:
                    dir_x = dx / dist
                    dir_y = dy / dist
                else:
                    dir_x, dir_y = 1.0, 0.0
                enemy.take_damage(self.damage, dir_x, dir_y)
                self.alive = False
                break
        return None


class PlayerBullet(Sprite):
    def __init__(
        self,
        x: float,
        y: float,
        dx: float,
        dy: float,
        speed: float,
        damage: int,
        texture_id: str,
        scale: float = 0.24,
        ttl: float = 1.6,
    ) -> None:
        super().__init__(x, y, texture_id, scale)
        self.dx = dx
        self.dy = dy
        self.speed = speed
        self.damage = damage
        self.alive = True
        self.ttl = ttl
        self.alpha = 1.0
        self.just_hit_enemy = None
        self.just_hit_wall = False
        self.impact_dir = (dx, dy)

    def update_with_enemies(self, dt: float, player, enemies, is_wall):
        self.just_hit_enemy = None
        self.just_hit_wall = False
        if not self.alive:
            return None

        self.ttl -= dt
        if self.ttl <= 0.0:
            self.alive = False
            return None

        travel = self.speed * dt
        steps = max(1, int(math.ceil(travel / 0.12)))
        step_x = self.dx * travel / steps
        step_y = self.dy * travel / steps

        for _ in range(steps):
            new_x = self.x + step_x
            new_y = self.y + step_y

            if is_wall(int(new_x), int(new_y)):
                self.x = new_x
                self.y = new_y
                self.just_hit_wall = True
                self.alive = False
                return None

            self.x = new_x
            self.y = new_y

            for enemy in enemies:
                if not getattr(enemy, "alive", True):
                    continue
                radius = max(0.32, getattr(enemy, "scale", 1.0) * 0.22)
                if math.hypot(self.x - enemy.x, self.y - enemy.y) >= radius:
                    continue
                dx = enemy.x - self.x
                dy = enemy.y - self.y
                dist = math.hypot(dx, dy)
                if dist > 0.001:
                    dir_x = dx / dist
                    dir_y = dy / dist
                else:
                    dir_x, dir_y = self.dx, self.dy
                enemy.take_damage(self.damage, dir_x, dir_y)
                self.just_hit_enemy = enemy
                self.impact_dir = (dir_x, dir_y)
                self.alive = False
                return None
        return None


class TrooperBullet(Sprite):
    def __init__(
        self,
        x: float,
        y: float,
        dx: float,
        dy: float,
        speed: float,
        damage: int,
        scale: float = 0.35,
    ) -> None:
        super().__init__(x, y, "bullet", scale)
        self.dx = dx
        self.dy = dy
        self.speed = speed
        self.damage = damage
        self.alive = True
        self.ttl = 1.6

    def update(self, dt: float, player, is_wall):
        if not self.alive:
            return None

        self.ttl -= dt
        if self.ttl <= 0:
            self.alive = False
            return None

        move_x = self.dx * self.speed * dt
        move_y = self.dy * self.speed * dt
        new_x = self.x + move_x
        new_y = self.y + move_y

        if is_wall(int(new_x), int(new_y)):
            self.alive = False
            return None

        self.x = new_x
        self.y = new_y

        if math.hypot(self.x - player.x, self.y - player.y) < 0.4:
            player.apply_damage(self.damage)
            self.alive = False
        return None


class SpiderSpit(Sprite):
    def __init__(
        self,
        x: float,
        y: float,
        dx: float,
        dy: float,
        speed: float,
        damage: int,
        scale: float = 0.55,
    ) -> None:
        super().__init__(x, y, "spit", scale)
        self.dx = dx
        self.dy = dy
        self.speed = speed
        self.damage = damage
        self.alive = True
        self.ttl = 2.4

    def update(self, dt: float, player, is_wall):
        if not self.alive:
            return None

        self.ttl -= dt
        if self.ttl <= 0:
            self.alive = False
            from .effects import PoisonPool

            return PoisonPool(self.x, self.y)

        move_x = self.dx * self.speed * dt
        move_y = self.dy * self.speed * dt
        new_x = self.x + move_x
        new_y = self.y + move_y

        if is_wall(int(new_x), int(new_y)):
            self.alive = False
            from .effects import PoisonPool

            return PoisonPool(self.x, self.y)

        self.x = new_x
        self.y = new_y

        if math.hypot(self.x - player.x, self.y - player.y) < 0.45:
            player.apply_damage(self.damage)
            self.alive = False
            from .effects import PoisonPool

            return PoisonPool(self.x, self.y)
        return None


class OctoInkBolt(Sprite):
    def __init__(
        self,
        x: float,
        y: float,
        dx: float,
        dy: float,
        speed: float,
        damage: int,
        scale: float = 0.68,
    ) -> None:
        super().__init__(x, y, "inkbolt", scale)
        self.dx = dx
        self.dy = dy
        self.speed = speed
        self.damage = damage
        self.alive = True
        self.ttl = 3.6

    def update(self, dt: float, player, is_wall):
        if not self.alive:
            return None

        self.ttl -= dt
        if self.ttl <= 0:
            self.alive = False
            from .effects import PoisonPool

            return PoisonPool(self.x, self.y)

        move_x = self.dx * self.speed * dt
        move_y = self.dy * self.speed * dt
        new_x = self.x + move_x
        new_y = self.y + move_y

        if is_wall(int(new_x), int(new_y)):
            self.alive = False
            from .effects import PoisonPool

            return PoisonPool(self.x, self.y)

        self.x = new_x
        self.y = new_y

        if math.hypot(self.x - player.x, self.y - player.y) < 0.5:
            player.apply_damage(self.damage)
            self.alive = False
            from .effects import PoisonPool

            return PoisonPool(self.x, self.y)
        return None
