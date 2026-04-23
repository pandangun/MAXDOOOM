from __future__ import annotations

from pathlib import Path

import pygame

from .types import GeneratedMap


TAG_COLORS = {
    "start": (85, 170, 120),
    "combat": (142, 78, 72),
    "arena": (190, 85, 58),
    "key": (220, 185, 72),
    "lock": (190, 132, 52),
    "secret": (112, 86, 150),
    "exit": (92, 132, 195),
}

ENTITY_COLORS = {
    "imp": (210, 92, 75),
    "trooper": (130, 170, 210),
    "lich": (175, 90, 165),
    "spider": (55, 55, 55),
    "octo": (82, 168, 150),
    "red_key": (220, 60, 60),
    "weapon_shotgun": (210, 170, 80),
    "weapon_machinegun": (176, 156, 90),
    "weapon_plasma": (75, 190, 210),
    "hourglass": (125, 205, 245),
}


def render_preview_surface(generated_map: GeneratedMap, scale: int) -> pygame.Surface:
    ensure_pygame()
    width = generated_map.config.width * scale
    height = generated_map.config.height * scale
    surface = pygame.Surface((width, height))
    draw_tiles(surface, generated_map, scale)
    draw_room_overlays(surface, generated_map, scale)
    draw_entities(surface, generated_map, scale)
    return surface


def save_preview(generated_map: GeneratedMap, path: str | Path, scale: int) -> Path:
    surface = render_preview_surface(generated_map, scale)
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    pygame.image.save(surface, str(output_path))
    return output_path


def show_preview(generated_map: GeneratedMap, scale: int, caption: str) -> None:
    ensure_pygame()
    surface = render_preview_surface(generated_map, scale)
    screen = pygame.display.set_mode(surface.get_size())
    pygame.display.set_caption(caption)
    clock = pygame.time.Clock()
    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN and event.key in (pygame.K_ESCAPE, pygame.K_RETURN):
                running = False
        screen.blit(surface, (0, 0))
        pygame.display.flip()
        clock.tick(60)
    pygame.display.quit()


def ensure_pygame() -> None:
    if not pygame.get_init():
        pygame.init()
    if not pygame.font.get_init():
        pygame.font.init()


def draw_tiles(surface: pygame.Surface, generated_map: GeneratedMap, scale: int) -> None:
    theme_floor = floor_color_for_theme(generated_map.config.theme)
    for y, row in enumerate(generated_map.tiles):
        for x, tile in enumerate(row):
            color = (18, 14, 14)
            if tile == ".":
                color = theme_floor
            elif tile == "R":
                color = (92, 78, 58)
            elif tile == "C":
                color = (76, 68, 64)
            elif tile == "D":
                color = (165, 120, 48)
            elif tile == "S":
                color = (96, 72, 132)
            elif tile == "E":
                color = (76, 140, 82)
            pygame.draw.rect(surface, color, (x * scale, y * scale, scale, scale))


def draw_room_overlays(surface: pygame.Surface, generated_map: GeneratedMap, scale: int) -> None:
    overlay = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
    font = pygame.font.SysFont("consolas", max(12, scale + 5), bold=True)
    sub_font = pygame.font.SysFont("consolas", max(10, scale + 2), bold=False)
    for room in generated_map.rooms:
        color = TAG_COLORS.get(room.tag, (150, 150, 150))
        rect = pygame.Rect(room.x * scale, room.y * scale, room.w * scale, room.h * scale)
        pygame.draw.rect(overlay, (*color, 34), rect)
        pygame.draw.rect(overlay, (*color, 200), rect, max(1, scale // 3))
        label = font.render(room.tag.upper(), True, color)
        overlay.blit(label, (rect.x + 4, rect.y + 4))
        template_id = str(room.metadata.get("template_id", ""))
        if template_id:
            template_label = sub_font.render(template_id, True, (220, 220, 220))
            overlay.blit(template_label, (rect.x + 4, rect.y + 6 + label.get_height()))
        anchor_map = room.metadata.get("door_anchors", {})
        if isinstance(anchor_map, dict):
            for side_points in anchor_map.values():
                for x, y in side_points:
                    pygame.draw.circle(
                        overlay,
                        (255, 235, 120),
                        (int(x) * scale + scale // 2, int(y) * scale + scale // 2),
                        max(2, scale // 3),
                    )
    surface.blit(overlay, (0, 0))


def draw_entities(surface: pygame.Surface, generated_map: GeneratedMap, scale: int) -> None:
    for entity in generated_map.entities:
        color = ENTITY_COLORS.get(entity.kind, (230, 230, 230))
        radius = max(2, scale // 2)
        center = (entity.x * scale + scale // 2, entity.y * scale + scale // 2)
        pygame.draw.circle(surface, color, center, radius)
        if "enemy" in entity.tags:
            pygame.draw.circle(surface, (20, 20, 20), center, radius, 1)


def floor_color_for_theme(theme: str) -> tuple[int, int, int]:
    palette = {
        "techbase": (40, 46, 52),
        "industrial": (50, 44, 40),
        "hell": (58, 32, 30),
        "lab": (34, 42, 46),
    }
    return palette.get(theme.lower(), (42, 42, 42))
