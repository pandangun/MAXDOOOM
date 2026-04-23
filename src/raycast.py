from __future__ import annotations

import math
from typing import Callable, List

import pygame

from .settings import (
    FOG_DENSITY,
    FOV,
    HALF_FOV,
    MAX_DEPTH,
    NUM_RAYS,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    TEXTURE_SIZE,
    WALL_COLOR,
)
from .textures import create_ceiling_texture, create_floor_texture

HUD_HEIGHT = 90
FLOOR_SCALE = 3
RAY_STEP = 2

_FLOOR_TEX = None
_CEIL_TEX = None
_FLOOR_COLORS = None
_CEIL_COLORS = None
_FOG_OVERLAY: pygame.Surface | None = None
_FC_SURFACE: pygame.Surface | None = None


def get_fog_overlay() -> pygame.Surface | None:
    return _FOG_OVERLAY


def _surface_to_colors(surf: pygame.Surface) -> list[list[tuple[int, int, int]]]:
    w, h = surf.get_size()
    colors: list[list[tuple[int, int, int]]] = []
    for y in range(h):
        row = []
        for x in range(w):
            r, g, b, _ = surf.get_at((x, y))
            row.append((r, g, b))
        colors.append(row)
    return colors


def _ensure_floor_ceiling() -> None:
    global _FLOOR_TEX, _CEIL_TEX, _FLOOR_COLORS, _CEIL_COLORS
    if _FLOOR_TEX is None:
        _FLOOR_TEX = create_floor_texture(TEXTURE_SIZE)
        _FLOOR_COLORS = _surface_to_colors(_FLOOR_TEX)
    if _CEIL_TEX is None:
        _CEIL_TEX = create_ceiling_texture(TEXTURE_SIZE)
        _CEIL_COLORS = _surface_to_colors(_CEIL_TEX)


def _get_fc_surface(view_height: int) -> tuple[pygame.Surface, int, int]:
    global _FC_SURFACE
    fc_w = max(1, SCREEN_WIDTH // FLOOR_SCALE)
    fc_h = max(1, view_height // FLOOR_SCALE)
    if _FC_SURFACE is None or _FC_SURFACE.get_size() != (fc_w, fc_h):
        _FC_SURFACE = pygame.Surface((fc_w, fc_h))
    return _FC_SURFACE, fc_w, fc_h


def cast_rays(
    screen: pygame.Surface,
    px: float,
    py: float,
    angle: float,
    is_wall: Callable[[int, int], bool],
    get_wall_id: Callable[[int, int], int],
    wall_textures: dict[int, pygame.Surface],
) -> List[float]:
    _ensure_floor_ceiling()
    screen.fill((0, 0, 0))

    z_buffer: List[float] = [MAX_DEPTH] * NUM_RAYS
    _render_floor_ceiling(screen, px, py, angle)

    for ray in range(0, NUM_RAYS, RAY_STEP):
        ray_angle = angle - HALF_FOV + ((ray + RAY_STEP * 0.5) / NUM_RAYS) * FOV
        sin_a = math.sin(ray_angle)
        cos_a = math.cos(ray_angle)

        map_x = int(px)
        map_y = int(py)

        delta_dist_x = abs(1 / cos_a) if cos_a != 0 else 1e30
        delta_dist_y = abs(1 / sin_a) if sin_a != 0 else 1e30

        if cos_a < 0:
            step_x = -1
            side_dist_x = (px - map_x) * delta_dist_x
        else:
            step_x = 1
            side_dist_x = (map_x + 1.0 - px) * delta_dist_x

        if sin_a < 0:
            step_y = -1
            side_dist_y = (py - map_y) * delta_dist_y
        else:
            step_y = 1
            side_dist_y = (map_y + 1.0 - py) * delta_dist_y

        hit = False
        side = 0

        while not hit:
            if side_dist_x < side_dist_y:
                side_dist_x += delta_dist_x
                map_x += step_x
                side = 0
            else:
                side_dist_y += delta_dist_y
                map_y += step_y
                side = 1

            if is_wall(map_x, map_y):
                hit = True

            # Safety to avoid infinite loops
            if abs(map_x - px) > MAX_DEPTH and abs(map_y - py) > MAX_DEPTH:
                hit = True

        if side == 0:
            perp_dist = (map_x - px + (1 - step_x) / 2) / cos_a
        else:
            perp_dist = (map_y - py + (1 - step_y) / 2) / sin_a

        if perp_dist <= 0:
            perp_dist = 0.001

        dist_value = min(perp_dist, MAX_DEPTH)
        for x in range(ray, min(ray + RAY_STEP, NUM_RAYS)):
            z_buffer[x] = dist_value

        line_height = int(SCREEN_HEIGHT / perp_dist)
        draw_start = max(0, SCREEN_HEIGHT // 2 - line_height // 2)
        draw_end = min(SCREEN_HEIGHT - 1, SCREEN_HEIGHT // 2 + line_height // 2)

        wall_id = get_wall_id(map_x, map_y)
        texture = wall_textures.get(wall_id)

        if texture is None:
            shade = 1.0 / (1.0 + perp_dist * FOG_DENSITY)
            if side == 1:
                shade *= 0.7
            color = (
                int(WALL_COLOR[0] * shade),
                int(WALL_COLOR[1] * shade),
                int(WALL_COLOR[2] * shade),
            )
            pygame.draw.rect(
                screen,
                color,
                pygame.Rect(ray, draw_start, RAY_STEP, draw_end - draw_start + 1),
            )
        else:
            if side == 0:
                wall_x = py + perp_dist * sin_a
            else:
                wall_x = px + perp_dist * cos_a
            wall_x -= math.floor(wall_x)

            tex_w = texture.get_width()
            tex_h = texture.get_height()
            tex_x = int(wall_x * tex_w)
            if side == 0 and cos_a > 0:
                tex_x = tex_w - tex_x - 1
            if side == 1 and sin_a < 0:
                tex_x = tex_w - tex_x - 1

            column = texture.subsurface((tex_x, 0, 1, tex_h))
            column = pygame.transform.scale(column, (RAY_STEP, line_height))

            shade = 1.0 / (1.0 + perp_dist * FOG_DENSITY)
            if side == 1:
                shade *= 0.7
            if shade < 0.99:
                column = column.copy()
                shade_color = (int(255 * shade), int(255 * shade), int(255 * shade))
                column.fill(shade_color, special_flags=pygame.BLEND_MULT)

            screen.blit(column, (ray, draw_start))

    _update_fog_overlay(z_buffer)
    fog_overlay = get_fog_overlay()
    if fog_overlay is not None:
        screen.blit(fog_overlay, (0, 0))
    return z_buffer


def compute_z_buffer(
    px: float,
    py: float,
    angle: float,
    is_wall: Callable[[int, int], bool],
) -> List[float]:
    z_buffer: List[float] = [MAX_DEPTH] * NUM_RAYS
    for ray in range(0, NUM_RAYS, RAY_STEP):
        ray_angle = angle - HALF_FOV + ((ray + RAY_STEP * 0.5) / NUM_RAYS) * FOV
        sin_a = math.sin(ray_angle)
        cos_a = math.cos(ray_angle)

        map_x = int(px)
        map_y = int(py)

        delta_dist_x = abs(1 / cos_a) if cos_a != 0 else 1e30
        delta_dist_y = abs(1 / sin_a) if sin_a != 0 else 1e30

        if cos_a < 0:
            step_x = -1
            side_dist_x = (px - map_x) * delta_dist_x
        else:
            step_x = 1
            side_dist_x = (map_x + 1.0 - px) * delta_dist_x

        if sin_a < 0:
            step_y = -1
            side_dist_y = (py - map_y) * delta_dist_y
        else:
            step_y = 1
            side_dist_y = (map_y + 1.0 - py) * delta_dist_y

        hit = False
        side = 0

        while not hit:
            if side_dist_x < side_dist_y:
                side_dist_x += delta_dist_x
                map_x += step_x
                side = 0
            else:
                side_dist_y += delta_dist_y
                map_y += step_y
                side = 1

            if is_wall(map_x, map_y):
                hit = True

            if abs(map_x - px) > MAX_DEPTH and abs(map_y - py) > MAX_DEPTH:
                hit = True

        if side == 0:
            perp_dist = (map_x - px + (1 - step_x) / 2) / cos_a
        else:
            perp_dist = (map_y - py + (1 - step_y) / 2) / sin_a

        if perp_dist <= 0:
            perp_dist = 0.001

        dist_value = min(perp_dist, MAX_DEPTH)
        for x in range(ray, min(ray + RAY_STEP, NUM_RAYS)):
            z_buffer[x] = dist_value

    return z_buffer


def _render_floor_ceiling(screen: pygame.Surface, px: float, py: float, angle: float) -> None:
    if _FLOOR_TEX is None or _CEIL_TEX is None or _FLOOR_COLORS is None or _CEIL_COLORS is None:
        return

    tex_size = _FLOOR_TEX.get_width()
    horizon = SCREEN_HEIGHT // 2
    view_height = SCREEN_HEIGHT - HUD_HEIGHT
    if view_height <= 0:
        view_height = SCREEN_HEIGHT

    fc_surface, fc_w, fc_h = _get_fc_surface(view_height)
    map_rgb = fc_surface.map_rgb

    ray_dir_x0 = math.cos(angle - HALF_FOV)
    ray_dir_y0 = math.sin(angle - HALF_FOV)
    ray_dir_x1 = math.cos(angle + HALF_FOV)
    ray_dir_y1 = math.sin(angle + HALF_FOV)

    arr = pygame.PixelArray(fc_surface)
    for y_lr in range(fc_h):
        y_full = int((y_lr + 0.5) * FLOOR_SCALE)
        if y_full >= view_height:
            break

        is_floor = y_full >= horizon
        p = y_full - horizon if is_floor else horizon - y_full
        if p <= 0:
            continue

        row_distance = (0.5 * SCREEN_HEIGHT) / p
        shade = 1.0 / (1.0 + row_distance * FOG_DENSITY)
        if not is_floor:
            shade = min(1.0, shade * 1.1)

        step_x = row_distance * (ray_dir_x1 - ray_dir_x0) / SCREEN_WIDTH
        step_y = row_distance * (ray_dir_y1 - ray_dir_y0) / SCREEN_WIDTH

        world_x = px + row_distance * ray_dir_x0
        world_y = py + row_distance * ray_dir_y0

        for x_lr in range(fc_w):
            tx = int((world_x - int(world_x)) * tex_size) & (tex_size - 1)
            ty = int((world_y - int(world_y)) * tex_size) & (tex_size - 1)

            if is_floor:
                r, g, b = _FLOOR_COLORS[ty][tx]
            else:
                r, g, b = _CEIL_COLORS[ty][tx]

            r = int(r * shade)
            g = int(g * shade)
            b = int(b * shade)

            arr[x_lr, y_lr] = map_rgb((r, g, b))

            world_x += step_x * FLOOR_SCALE
            world_y += step_y * FLOOR_SCALE
    del arr

    scaled = pygame.transform.scale(fc_surface, (SCREEN_WIDTH, view_height))
    screen.blit(scaled, (0, 0))


def _update_fog_overlay(z_buffer: List[float]) -> None:
    global _FOG_OVERLAY
    view_height = SCREEN_HEIGHT - HUD_HEIGHT
    if view_height <= 0:
        view_height = SCREEN_HEIGHT
    if _FOG_OVERLAY is None or _FOG_OVERLAY.get_size() != (SCREEN_WIDTH, view_height):
        _FOG_OVERLAY = pygame.Surface((SCREEN_WIDTH, view_height), pygame.SRCALPHA)

    _FOG_OVERLAY.fill((0, 0, 0, 0))
    for x, dist in enumerate(z_buffer):
        fog = int(140 * (dist / MAX_DEPTH) ** 1.6)
        if fog <= 0:
            continue
        if fog > 180:
            fog = 180
        pygame.draw.line(_FOG_OVERLAY, (0, 0, 0, fog), (x, 0), (x, view_height - 1))
