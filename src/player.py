from __future__ import annotations

import math
from typing import Callable

import pygame

from .settings import MOUSE_SENSITIVITY, PLAYER_RADIUS, PLAYER_SPEED


class Player:
    def __init__(self, x: float, y: float, angle: float = 0.0) -> None:
        self.x = x
        self.y = y
        self.angle = angle
        self.max_health = 100
        self.max_armor = 100
        self.health = self.max_health
        self.armor = 0

    def update(
        self,
        dt: float,
        keys: pygame.key.ScancodeWrapper,
        mouse_dx: float,
        is_wall: Callable[[int, int], bool],
    ) -> None:
        # Rotation
        self.angle += mouse_dx * MOUSE_SENSITIVITY
        self.angle %= math.tau

        # Movement
        sin_a = math.sin(self.angle)
        cos_a = math.cos(self.angle)
        speed = PLAYER_SPEED * dt
        dx = 0.0
        dy = 0.0

        if keys[pygame.K_w]:
            dx += cos_a * speed
            dy += sin_a * speed
        if keys[pygame.K_s]:
            dx -= cos_a * speed
            dy -= sin_a * speed
        if keys[pygame.K_a]:
            dx += sin_a * speed
            dy += -cos_a * speed
        if keys[pygame.K_d]:
            dx += -sin_a * speed
            dy += cos_a * speed

        # Collision: use a small body radius so the camera cannot clip through thin walls.
        new_x = self.x + dx
        if self._can_stand(new_x, self.y, is_wall):
            self.x = new_x

        new_y = self.y + dy
        if self._can_stand(self.x, new_y, is_wall):
            self.y = new_y

    @staticmethod
    def _can_stand(x: float, y: float, is_wall: Callable[[int, int], bool]) -> bool:
        r = PLAYER_RADIUS
        checks = (
            (x - r, y - r),
            (x + r, y - r),
            (x - r, y + r),
            (x + r, y + r),
        )
        return not any(is_wall(math.floor(cx), math.floor(cy)) for cx, cy in checks)

    def apply_damage(self, amount: int) -> None:
        if amount <= 0:
            return
        if self.armor > 0:
            absorb = min(self.armor, amount // 2)
            self.armor -= absorb
            amount -= absorb
        self.health = max(0, self.health - amount)

    def heal(self, amount: int) -> int:
        if amount <= 0 or self.health >= self.max_health:
            return 0
        before = self.health
        self.health = min(self.max_health, self.health + amount)
        return self.health - before

    def add_armor(self, amount: int) -> int:
        if amount <= 0 or self.armor >= self.max_armor:
            return 0
        before = self.armor
        self.armor = min(self.max_armor, self.armor + amount)
        return self.armor - before
