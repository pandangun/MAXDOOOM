from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable

import pygame

from .settings import FOV, HALF_FOV, MAX_DEPTH, SCREEN_HEIGHT, SCREEN_WIDTH
from .utils import normalize_angle


@dataclass
class Sprite:
    x: float
    y: float
    texture_id: str
    scale: float = 1.0

def render_sprites(
    screen: pygame.Surface,
    sprites: Iterable[Sprite],
    px: float,
    py: float,
    player_angle: float,
    z_buffer: list[float],
    textures: dict[str, pygame.Surface],
) -> None:
    def dist(obj: Sprite) -> float:
        return math.hypot(obj.x - px, obj.y - py)

    for sprite in sorted(sprites, key=dist, reverse=True):
        if not getattr(sprite, "alive", True):
            if not getattr(sprite, "render_when_dead", False):
                continue
        dx = sprite.x - px
        dy = sprite.y - py
        distance = math.hypot(dx, dy)
        if distance < 0.2:
            continue

        angle_to_sprite = math.atan2(dy, dx)
        delta = normalize_angle(angle_to_sprite - player_angle)

        if abs(delta) > HALF_FOV + 0.2:
            continue

        perp_dist = distance * math.cos(delta)
        if perp_dist <= 0.01:
            continue

        screen_x = (0.5 + delta / FOV) * SCREEN_WIDTH
        size = int(SCREEN_HEIGHT / perp_dist * sprite.scale)
        if size <= 2:
            continue

        texture = textures.get(sprite.texture_id)
        if texture is None:
            continue

        sprite_surface = pygame.transform.scale(texture, (size, size))
        shade = max(0.22, 1.0 - perp_dist / (MAX_DEPTH * 1.15))
        if shade < 0.99:
            sprite_surface = sprite_surface.copy()
            shade_color = (int(255 * shade), int(255 * shade), int(255 * shade))
            sprite_surface.fill(shade_color, special_flags=pygame.BLEND_MULT)

        alpha = getattr(sprite, "alpha", None)
        if alpha is not None:
            sprite_surface.set_alpha(int(255 * max(0.0, min(1.0, alpha))))
        draw_x = int(screen_x - size / 2)
        draw_y = int(SCREEN_HEIGHT / 2 - size / 2)
        texture_id = str(getattr(sprite, "texture_id", ""))
        if texture_id.startswith("octo"):
            draw_y += int(size * (0.08 if "dead" in texture_id else 0.04))
        elif texture_id.startswith("spider"):
            draw_y += int(size * (0.12 if "dead" in texture_id else 0.05))

        x_start = max(draw_x, 0)
        x_end = min(draw_x + size, SCREEN_WIDTH)
        if x_start >= x_end:
            continue

        for x in range(x_start, x_end):
            if perp_dist >= z_buffer[x]:
                continue
            tex_x = int((x - draw_x) / size * sprite_surface.get_width())
            column = sprite_surface.subsurface((tex_x, 0, 1, sprite_surface.get_height()))
            screen.blit(column, (x, draw_y))
