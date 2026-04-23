from __future__ import annotations

import functools
import math
import random
from dataclasses import dataclass
from pathlib import Path

import pygame

from .settings import TEXTURE_SIZE
from .weapons import WEAPON_VIEW_CONFIGS, WeaponViewConfig


@dataclass
class WeaponSpriteSet:
    config: WeaponViewConfig
    frames: dict[str, list[pygame.Surface]]
    using_external: bool = False


SUPPORTED_TEXTURE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".tga"}
THEME_COLOR_GRADES: dict[str, tuple[tuple[int, int, int], float, float]] = {
    "techbase": ((10, 22, 34), 0.07, 1.02),
    "industrial": ((24, 12, 6), 0.08, 0.96),
    "hell": ((34, 6, 4), 0.12, 0.9),
    "sewer": ((6, 22, 10), 0.09, 0.92),
    "lab": ((6, 24, 30), 0.07, 1.04),
}


def create_wall_textures(theme: str | None = None, variant_seed: int = 0) -> dict[int, pygame.Surface]:
    themed = _pick_theme_surfaces("walls", theme, variant_seed, 3, TEXTURE_SIZE)
    fallback = [_brick_texture(TEXTURE_SIZE), _metal_texture(TEXTURE_SIZE), _tech_texture(TEXTURE_SIZE)]
    textures: dict[int, pygame.Surface] = {}
    for wall_id in (1, 2, 3):
        source = themed[wall_id - 1] if wall_id - 1 < len(themed) else fallback[wall_id - 1]
        textures[wall_id] = source.copy()
    return textures


def create_floor_texture(size: int, theme: str | None = None, variant_seed: int = 0) -> pygame.Surface:
    themed = _pick_theme_surfaces("floors", theme, variant_seed, 1, size)
    if themed:
        return themed[0].copy()
    surf = pygame.Surface((size, size))
    base = (35, 28, 24)
    alt = (55, 40, 35)
    grout = (20, 16, 14)
    surf.fill(base)

    tile = size // 4
    for y in range(0, size, tile):
        for x in range(0, size, tile):
            color = alt if (x // tile + y // tile) % 2 == 0 else base
            pygame.draw.rect(surf, color, pygame.Rect(x, y, tile, tile))
            pygame.draw.rect(surf, grout, pygame.Rect(x, y, tile, tile), 1)

    # grime + blood speckles
    for i in range(size * 3):
        surf.set_at((i % size, (i * 7) % size), (30, 26, 22))
    for i in range(size):
        surf.set_at(((i * 5) % size, (i * 3) % size), (80, 10, 10))

    return _grade_surface_for_theme(surf, theme, variant_seed, "floors")


def create_ceiling_texture(size: int, theme: str | None = None, variant_seed: int = 0) -> pygame.Surface:
    themed = _pick_theme_surfaces("ceilings", theme, variant_seed, 1, size)
    if themed:
        return themed[0].copy()
    surf = pygame.Surface((size, size))
    base = (20, 20, 24)
    line = (14, 14, 18)
    light = (45, 10, 10)
    surf.fill(base)

    for y in range(0, size, 8):
        pygame.draw.line(surf, line, (0, y), (size, y), 1)
    for x in range(0, size, 16):
        pygame.draw.line(surf, light, (x, 0), (x, size), 1)

    pygame.draw.rect(surf, (60, 0, 0), pygame.Rect(6, 6, size - 12, size - 12), 1)
    return _grade_surface_for_theme(surf, theme, variant_seed, "ceilings")


def create_sprite_textures() -> dict[str, pygame.Surface]:
    asset_root = Path(__file__).resolve().parent.parent / "assets"
    common_dir = asset_root / "weapons" / "common"
    spider_dir = _enemy_asset_dir("spider")
    idle_01 = _load_external_sprite(spider_dir / "spider_idle_01.png", TEXTURE_SIZE)
    idle_02 = _load_external_sprite(spider_dir / "spider_idle_02.png", TEXTURE_SIZE)
    attack = _load_external_sprite(spider_dir / "spider_attack.png", TEXTURE_SIZE)
    hit = _load_external_sprite(spider_dir / "spider_hit.png", TEXTURE_SIZE)
    dead = _load_external_sprite(spider_dir / "spider_dead.png", TEXTURE_SIZE)
    if idle_01 is not None and idle_02 is not None and attack is not None and hit is not None and dead is not None:
        spider_0 = idle_01
        spider_1 = idle_02
        spider_hurt = hit
        spider_attack = attack
        spider_dead = dead
    else:
        spider_0 = _spider_sprite(TEXTURE_SIZE, variant=0)
        spider_1 = _spider_sprite(TEXTURE_SIZE, variant=1)
        spider_hurt = _spider_sprite(TEXTURE_SIZE, variant=0, hurt=True)
        spider_attack = _spider_sprite(TEXTURE_SIZE, variant=0, attack=True)
        spider_dead = _spider_dead(TEXTURE_SIZE)

    boss_0 = spider_0
    boss_1 = spider_1
    boss_hurt = spider_hurt
    boss_attack = spider_attack
    boss_dead = spider_dead

    octo_dir = _enemy_asset_dir("octo_monster")
    octo_idle = _load_external_sprite(octo_dir / "octo_monster_idle.png", TEXTURE_SIZE)
    octo_attack = _load_external_sprite(octo_dir / "octo_monster_attack_03.png", TEXTURE_SIZE)
    if octo_attack is None:
        octo_attack = _load_external_sprite(octo_dir / "octo_monster_attack.png", TEXTURE_SIZE)
    octo_hurt = _load_external_sprite(octo_dir / "octo_monster_pain.png", TEXTURE_SIZE)
    if octo_hurt is None:
        octo_hurt = _load_external_sprite(octo_dir / "octo_monster_injured.png", TEXTURE_SIZE)
    octo_dead = _load_external_sprite(octo_dir / "octo_monster_dead.png", TEXTURE_SIZE)
    octo_near_death = _load_external_sprite(octo_dir / "octo_monster_near_death.png", TEXTURE_SIZE)
    if octo_idle is not None and octo_attack is not None and octo_hurt is not None and octo_dead is not None:
        octo_0 = octo_idle
        octo_1 = _shift_surface(octo_idle, 0, -2)
        if octo_near_death is None:
            octo_near_death = _darken_surface(_tint_surface(octo_idle, (64, 8, 8), 0.18), 0.82)
    else:
        octo_0 = _lich_sprite(TEXTURE_SIZE, variant=0, hurt=True)
        octo_1 = _shift_surface(octo_0, 0, -2)
        octo_hurt = _tint_surface(octo_0, (80, 10, 10), 0.2)
        octo_attack = _tint_surface(octo_0, (0, 70, 30), 0.15)
        octo_dead = _lich_dead(TEXTURE_SIZE)
        octo_near_death = _darken_surface(_tint_surface(octo_0, (90, 16, 16), 0.22), 0.78)

    plasma_orb = _load_external_sprite(common_dir / "plasma_orb_blue.png", TEXTURE_SIZE)
    return {
        "imp_0": _imp_sprite(TEXTURE_SIZE, variant=0),
        "imp_1": _imp_sprite(TEXTURE_SIZE, variant=1),
        "imp_hurt": _imp_sprite(TEXTURE_SIZE, variant=0, hurt=True),
        "imp_dead": _imp_dead(TEXTURE_SIZE),
        "lich_0": _lich_sprite(TEXTURE_SIZE, variant=0),
        "lich_1": _lich_sprite(TEXTURE_SIZE, variant=1),
        "lich_hurt": _lich_sprite(TEXTURE_SIZE, variant=0, hurt=True),
        "lich_dead": _lich_dead(TEXTURE_SIZE),
        "trooper_0": _trooper_sprite(TEXTURE_SIZE, variant=0),
        "trooper_1": _trooper_sprite(TEXTURE_SIZE, variant=1),
        "trooper_hurt": _trooper_sprite(TEXTURE_SIZE, variant=0, hurt=True),
        "trooper_attack": _trooper_sprite(TEXTURE_SIZE, variant=0, attack=True),
        "trooper_dead": _trooper_dead(TEXTURE_SIZE),
        "spider_0": spider_0,
        "spider_1": spider_1,
        "spider_hurt": spider_hurt,
        "spider_attack": spider_attack,
        "spider_dead": spider_dead,
        "enemy_spider_boss_0": boss_0,
        "enemy_spider_boss_1": boss_1,
        "enemy_spider_boss_hurt": boss_hurt,
        "enemy_spider_boss_attack": boss_attack,
        "enemy_spider_boss_dead": boss_dead,
        "octo_0": octo_0,
        "octo_1": octo_1,
        "octo_hurt": octo_hurt,
        "octo_attack": octo_attack,
        "octo_dead": octo_dead,
        "octo_near_death": octo_near_death,
        "fireball": _fireball_sprite(TEXTURE_SIZE),
        "plasma": plasma_orb or _plasma_sprite(TEXTURE_SIZE),
        "bullet": _bullet_sprite(TEXTURE_SIZE),
        "player_bullet_pistol": _player_bullet_sprite(TEXTURE_SIZE, variant="pistol"),
        "player_bullet_machinegun": _player_bullet_sprite(TEXTURE_SIZE, variant="machinegun"),
        "spit": _spit_sprite(TEXTURE_SIZE),
        "inkbolt": _inkbolt_sprite(TEXTURE_SIZE),
        "blood": _blood_blob(TEXTURE_SIZE),
        "blood_pool": _blood_pool(TEXTURE_SIZE),
        "poison_pool": _poison_pool(TEXTURE_SIZE),
        "ammo_bullets": _ammo_bullets(TEXTURE_SIZE),
        "ammo_shells": _ammo_shells(TEXTURE_SIZE),
        "ammo_cells": _ammo_cells(TEXTURE_SIZE),
        "medkit": _medkit(TEXTURE_SIZE),
        "armor": _armor(TEXTURE_SIZE),
        "hourglass": _hourglass_sprite(TEXTURE_SIZE),
        "weapon_shotgun": _weapon_pickup_sprite(TEXTURE_SIZE, variant="shotgun"),
        "weapon_machinegun": _weapon_pickup_sprite(TEXTURE_SIZE, variant="machinegun"),
        "weapon_plasma": _weapon_pickup_sprite(TEXTURE_SIZE, variant="plasma"),
        "exit": _exit_sprite(TEXTURE_SIZE),
    }


def create_weapon_sprite_sets() -> dict[str, WeaponSpriteSet]:
    root = Path(__file__).resolve().parent.parent / "assets"
    sprite_sets: dict[str, WeaponSpriteSet] = {}
    for weapon_name, config in WEAPON_VIEW_CONFIGS.items():
        frames: dict[str, list[pygame.Surface]] = {}
        using_external = False
        for state, rel_paths in config.sprite_paths.items():
            loaded = []
            for rel_path in rel_paths:
                frame = _load_weapon_frame(root / rel_path)
                if frame is not None:
                    loaded.append(frame)
            if loaded:
                using_external = True
            frames[state] = loaded

        fallback = _fallback_weapon_frames(weapon_name)
        idle_frames = frames.get("idle") or fallback["idle"]
        frames["idle"] = idle_frames
        for state in ("fire", "pump", "switch_in", "switch_out"):
            frames[state] = frames.get(state) or fallback.get(state) or idle_frames
        frames["glow_mask"] = frames.get("glow_mask") or fallback.get("glow_mask") or []
        if config.muzzle_flash:
            frames["flash"] = frames.get("flash") or fallback.get("flash") or [_muzzle_flash_small(96, 64)]
        else:
            frames["flash"] = []
        sprite_sets[weapon_name] = WeaponSpriteSet(config=config, frames=frames, using_external=using_external)
    return sprite_sets


def create_weapon_textures() -> dict[str, pygame.Surface]:
    sprite_sets = create_weapon_sprite_sets()
    machinegun_idle = _fit_surface(sprite_sets["MACHINEGUN"].frames["idle"][0], 320, 220)
    return {
        "PISTOL": sprite_sets["PISTOL"].frames["idle"][0],
        "SHOTGUN": sprite_sets["SHOTGUN"].frames["idle"][0],
        "MACHINEGUN": machinegun_idle,
        "PLASMA": sprite_sets["PLASMA"].frames["idle"][0],
        "FLASH": sprite_sets["PISTOL"].frames["flash"][0] if sprite_sets["PISTOL"].frames["flash"] else _muzzle_flash_small(96, 64),
    }


def _fit_surface(surface: pygame.Surface, max_w: int, max_h: int) -> pygame.Surface:
    width, height = surface.get_size()
    if width <= max_w and height <= max_h:
        return surface.copy()
    scale = min(max_w / max(1, width), max_h / max(1, height))
    return pygame.transform.smoothscale(surface, (max(1, int(width * scale)), max(1, int(height * scale))))


def _crop_surface(surface: pygame.Surface, min_alpha: int = 48) -> pygame.Surface:
    working = surface.copy()
    try:
        alpha = pygame.surfarray.pixels_alpha(working)
        alpha[alpha < min_alpha] = 0
        del alpha
    except Exception:
        pass
    rect = working.get_bounding_rect(min_alpha=min_alpha)
    if rect.width <= 0 or rect.height <= 0:
        return surface.copy()
    return working.subsurface(rect).copy()


def _load_weapon_pickup_icon(path: Path, size: int) -> pygame.Surface | None:
    frame = _load_weapon_frame(path)
    if frame is None:
        return None
    cropped = _crop_surface(frame, min_alpha=96)
    side = max(cropped.get_width(), cropped.get_height())
    pad = max(3, int(side * 0.14))
    canvas_side = side + pad * 2
    canvas = pygame.Surface((canvas_side, canvas_side), pygame.SRCALPHA)
    draw_x = (canvas_side - cropped.get_width()) // 2
    draw_y = canvas_side - cropped.get_height() - pad
    canvas.blit(cropped, (draw_x, draw_y))
    return pygame.transform.smoothscale(canvas, (size, size))


def _pick_theme_surfaces(
    category: str,
    theme: str | None,
    variant_seed: int,
    count: int,
    size: int,
) -> list[pygame.Surface]:
    if count <= 0:
        return []

    normalized_theme = (theme or "techbase").lower()
    rng = random.Random(f"{normalized_theme}:{category}:{variant_seed}")

    # --- generated textures: select paths first, load only what we need ---
    generated_dir = _texture_root() / "generated" / category / normalized_theme
    generated_paths = _list_texture_paths(generated_dir)
    if generated_paths:
        order = list(range(len(generated_paths)))
        rng.shuffle(order)
        selected: list[pygame.Surface] = []
        for idx in range(count):
            path = generated_paths[order[idx % len(order)]]
            surface = _load_texture_surface_cached(path, size)
            if surface is not None:
                src = surface.copy()
                if idx >= len(order):
                    src = _grade_surface_for_theme(src, normalized_theme, variant_seed + idx * 53, category)
                selected.append(src)
        if selected:
            return selected

    # --- fallback: base textures (small directory, load all) ---
    base_paths = _list_texture_paths(_texture_root() / "base" / category)
    if not base_paths:
        return []
    order = list(range(len(base_paths)))
    rng.shuffle(order)
    selected = []
    for idx in range(count):
        path = base_paths[order[idx % len(order)]]
        surface = _load_texture_surface_cached(path, size)
        if surface is not None:
            src = _grade_surface_for_theme(surface.copy(), normalized_theme, variant_seed + idx * 37, category)
            if idx >= len(order):
                src = _grade_surface_for_theme(src, normalized_theme, variant_seed + idx * 53, category)
            selected.append(src)
    return selected


def _enemy_asset_dir(name: str) -> Path:
    assets_root = Path(__file__).resolve().parent.parent / "assets"
    return assets_root / "enemies" / name


def _texture_root() -> Path:
    return Path(__file__).resolve().parent.parent / "assets" / "textures"


def _list_texture_paths(directory: Path) -> list[Path]:
    """Return sorted list of texture file paths without loading them."""
    if not directory.exists():
        return []
    return sorted(
        p for p in directory.iterdir()
        if p.is_file() and p.suffix.lower() in SUPPORTED_TEXTURE_EXTENSIONS
    )


@functools.lru_cache(maxsize=256)
def _load_texture_surface_cached(path: Path, size: int) -> pygame.Surface | None:
    """Load and cache a texture surface by path. Cached to avoid reloading across level transitions."""
    try:
        surface = pygame.image.load(str(path)).convert_alpha()
    except Exception:
        return None
    if surface.get_width() != size or surface.get_height() != size:
        surface = pygame.transform.scale(surface, (size, size))
    return surface


def _load_texture_surface(path: Path, size: int) -> pygame.Surface | None:
    return _load_texture_surface_cached(path, size)


def _grade_surface_for_theme(
    surface: pygame.Surface,
    theme: str | None,
    variant_seed: int,
    category: str,
) -> pygame.Surface:
    normalized_theme = (theme or "techbase").lower()
    tint_color, base_strength, brightness = THEME_COLOR_GRADES.get(
        normalized_theme,
        THEME_COLOR_GRADES["techbase"],
    )
    rng = random.Random(f"{normalized_theme}:{category}:{variant_seed}")
    strength = max(0.02, base_strength + (rng.random() - 0.5) * 0.03)
    if category in {"floors", "ceilings"}:
        strength *= 0.72
    elif category == "walls":
        strength *= 1.12

    graded = _tint_surface(surface, tint_color, strength)
    brightness_factor = max(0.72, min(1.18, brightness + (rng.random() - 0.5) * 0.08))
    graded = _multiply_surface(graded, brightness_factor)
    if normalized_theme == "hell" and category == "walls":
        graded = _tint_surface(graded, (48, 10, 8), 0.06)
    if normalized_theme == "lab" and category == "ceilings":
        graded = _tint_surface(graded, (8, 32, 38), 0.05)
    return graded


def _load_weapon_frame(path: Path) -> pygame.Surface | None:
    if not path.exists():
        return None
    try:
        img = pygame.image.load(str(path)).convert_alpha()
    except Exception:
        return None
    lowered_parts = {part.lower() for part in path.parts}
    if "plasma" in lowered_parts or "machinegun" in lowered_parts:
        return _fit_surface(img, 1024, 640)
    rect = img.get_bounding_rect(min_alpha=8)
    if rect.width <= 0 or rect.height <= 0:
        return _fit_surface(img, 1024, 640)
    pad = max(2, int(max(rect.width, rect.height) * 0.03))
    crop = pygame.Rect(
        max(0, rect.x - pad),
        max(0, rect.y - pad),
        min(img.get_width() - max(0, rect.x - pad), rect.width + pad * 2),
        min(img.get_height() - max(0, rect.y - pad), rect.height + pad * 2),
    )
    return _fit_surface(img.subsurface(crop).copy(), 1024, 640)


def _fallback_weapon_frames(weapon_name: str) -> dict[str, list[pygame.Surface]]:
    if weapon_name == "PISTOL":
        idle = _weapon_pistol_sprite(200, 132, variant="idle")
        fire_1 = _weapon_pistol_sprite(200, 132, variant="fire_1")
        fire_2 = _weapon_pistol_sprite(200, 132, variant="fire_2")
        return {
            "idle": [idle],
            "fire": [fire_1, fire_2],
            "switch_in": [_weapon_pistol_sprite(200, 132, variant="switch_in")],
            "switch_out": [_weapon_pistol_sprite(200, 132, variant="switch_out")],
            "flash": [_muzzle_flash_small(96, 64)],
        }
    if weapon_name == "SHOTGUN":
        idle = _weapon_shotgun_sprite(268, 148, variant="idle")
        return {
            "idle": [idle],
            "fire": [
                _weapon_shotgun_sprite(268, 148, variant="fire_1"),
                _weapon_shotgun_sprite(268, 148, variant="fire_2"),
            ],
            "pump": [
                _weapon_shotgun_sprite(268, 148, variant="pump_1"),
                _weapon_shotgun_sprite(268, 148, variant="pump_2"),
            ],
            "switch_in": [_weapon_shotgun_sprite(268, 148, variant="switch_in")],
            "switch_out": [_weapon_shotgun_sprite(268, 148, variant="switch_out")],
            "flash": [_muzzle_flash_large(148, 108)],
        }
    if weapon_name == "MACHINEGUN":
        idle = _weapon_shotgun_sprite(252, 138, variant="idle")
        return {
            "idle": [idle],
            "fire": [
                _weapon_shotgun_sprite(252, 138, variant="fire_1"),
                _weapon_shotgun_sprite(252, 138, variant="fire_2"),
            ],
            "switch_in": [_weapon_shotgun_sprite(252, 138, variant="switch_in")],
            "switch_out": [_weapon_shotgun_sprite(252, 138, variant="switch_out")],
            "flash": [_muzzle_flash_small(108, 76)],
        }
    idle = _weapon_plasma(260, 140)
    return {
        "idle": [
            _weapon_plasma_sprite(258, 146, variant="idle_0"),
            _weapon_plasma_sprite(258, 146, variant="idle_1"),
            _weapon_plasma_sprite(258, 146, variant="idle_2"),
            _weapon_plasma_sprite(258, 146, variant="idle_3"),
        ],
        "fire": [
            _weapon_plasma_sprite(258, 146, variant="fire_0"),
            _weapon_plasma_sprite(258, 146, variant="fire_1"),
            _weapon_plasma_sprite(258, 146, variant="fire_2"),
            _weapon_plasma_sprite(258, 146, variant="fire_3"),
        ],
        "pump": [idle],
        "switch_in": [_weapon_plasma_sprite(258, 146, variant="switch_in")],
        "switch_out": [_weapon_plasma_sprite(258, 146, variant="switch_out")],
        "glow_mask": [_weapon_plasma_glow_mask(258, 146)],
        "flash": [_muzzle_flash(120, 90)],
    }


def _weapon_pickup_sprite(size: int, variant: str = "shotgun") -> pygame.Surface:
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    pygame.draw.ellipse(surf, (0, 0, 0, 90), pygame.Rect(size // 6, int(size * 0.76), int(size * 0.68), int(size * 0.12)))

    crate = pygame.Rect(int(size * 0.18), int(size * 0.44), int(size * 0.56), int(size * 0.2))
    pygame.draw.rect(surf, (44, 34, 28), crate, border_radius=4)
    pygame.draw.rect(surf, (88, 68, 56), crate, 2, border_radius=4)
    pygame.draw.rect(
        surf,
        (26, 22, 20),
        pygame.Rect(crate.x + 4, crate.y + 4, crate.width - 8, crate.height - 8),
        border_radius=3,
    )

    if variant == "plasma":
        body = (76, 86, 98)
        accent = (70, 200, 255)
        pygame.draw.rect(surf, body, pygame.Rect(int(size * 0.22), int(size * 0.26), int(size * 0.4), int(size * 0.12)), border_radius=5)
        pygame.draw.rect(surf, (26, 32, 40), pygame.Rect(int(size * 0.22), int(size * 0.26), int(size * 0.4), int(size * 0.12)), 2, border_radius=5)
        pygame.draw.rect(surf, accent, pygame.Rect(int(size * 0.34), int(size * 0.29), int(size * 0.14), int(size * 0.07)), border_radius=4)
        glow = pygame.Surface((size, size), pygame.SRCALPHA)
        pygame.draw.ellipse(glow, (*accent, 90), pygame.Rect(int(size * 0.28), int(size * 0.2), int(size * 0.28), int(size * 0.2)))
        surf.blit(glow, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)
    elif variant == "machinegun":
        body = (92, 96, 82)
        accent = (214, 156, 82)
        pygame.draw.rect(surf, body, pygame.Rect(int(size * 0.22), int(size * 0.26), int(size * 0.42), int(size * 0.12)), border_radius=4)
        pygame.draw.ellipse(surf, body, pygame.Rect(int(size * 0.16), int(size * 0.2), int(size * 0.18), int(size * 0.18)))
        pygame.draw.rect(surf, body, pygame.Rect(int(size * 0.5), int(size * 0.3), int(size * 0.14), int(size * 0.04)), border_radius=2)
        pygame.draw.rect(surf, (28, 28, 24), pygame.Rect(int(size * 0.22), int(size * 0.26), int(size * 0.42), int(size * 0.12)), 2, border_radius=4)
        pygame.draw.ellipse(surf, (28, 28, 24), pygame.Rect(int(size * 0.16), int(size * 0.2), int(size * 0.18), int(size * 0.18)), 2)
        pygame.draw.rect(surf, accent, pygame.Rect(int(size * 0.52), int(size * 0.31), int(size * 0.08), int(size * 0.025)), border_radius=2)
    else:
        body = (106, 106, 112)
        accent = (196, 138, 82)
        pygame.draw.rect(surf, body, pygame.Rect(int(size * 0.2), int(size * 0.28), int(size * 0.46), int(size * 0.1)), border_radius=4)
        pygame.draw.rect(surf, body, pygame.Rect(int(size * 0.16), int(size * 0.32), int(size * 0.16), int(size * 0.06)), border_radius=3)
        pygame.draw.rect(surf, accent, pygame.Rect(int(size * 0.44), int(size * 0.3), int(size * 0.14), int(size * 0.07)), border_radius=3)
        pygame.draw.rect(surf, (28, 28, 28), pygame.Rect(int(size * 0.2), int(size * 0.28), int(size * 0.46), int(size * 0.1)), 2, border_radius=4)

    grip = [
        (int(size * 0.34), int(size * 0.38)),
        (int(size * 0.42), int(size * 0.38)),
        (int(size * 0.44), int(size * 0.54)),
        (int(size * 0.36), int(size * 0.54)),
    ]
    pygame.draw.polygon(surf, (88, 62, 34), grip)
    pygame.draw.polygon(surf, (32, 22, 16), grip, 2)
    return surf


def _load_external_sprite(path: Path, size: int) -> pygame.Surface | None:
    if not path.exists():
        return None
    try:
        img = pygame.image.load(str(path)).convert_alpha()
    except Exception:
        return None
    rect = img.get_bounding_rect(min_alpha=8)
    if rect.width <= 0 or rect.height <= 0:
        return None
    cropped = img.subsurface(rect).copy()
    side = max(rect.width, rect.height)
    pad = max(2, int(side * 0.08))
    canvas_side = side + pad * 2
    canvas = pygame.Surface((canvas_side, canvas_side), pygame.SRCALPHA)
    draw_x = (canvas_side - rect.width) // 2
    draw_y = canvas_side - rect.height - pad
    canvas.blit(cropped, (draw_x, draw_y))
    return pygame.transform.smoothscale(canvas, (size, size))


def _tint_surface(surf: pygame.Surface, color: tuple[int, int, int], strength: float = 0.35) -> pygame.Surface:
    tinted = surf.copy()
    overlay = pygame.Surface(surf.get_size(), pygame.SRCALPHA)
    overlay.fill((*color, int(255 * max(0.0, min(1.0, strength)))))
    tinted.blit(overlay, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)
    return tinted


def _multiply_surface(surf: pygame.Surface, factor: float) -> pygame.Surface:
    shaded = surf.copy()
    value = max(0, min(255, int(255 * factor)))
    shaded.fill((value, value, value, 255), special_flags=pygame.BLEND_RGBA_MULT)
    return shaded


def _darken_surface(surf: pygame.Surface, strength: float = 0.6) -> pygame.Surface:
    darkened = surf.copy()
    shade = max(0.0, min(1.0, strength))
    darkened.fill((int(255 * shade), int(255 * shade), int(255 * shade)), special_flags=pygame.BLEND_MULT)
    return darkened


def _shift_surface(surf: pygame.Surface, dx: int, dy: int) -> pygame.Surface:
    shifted = pygame.Surface(surf.get_size(), pygame.SRCALPHA)
    shifted.blit(surf, (dx, dy))
    return shifted


def _brick_texture(size: int) -> pygame.Surface:
    surf = pygame.Surface((size, size))
    surf.fill((140, 40, 40))
    mortar = (80, 20, 20)

    for y in range(0, size, 8):
        pygame.draw.line(surf, mortar, (0, y), (size, y), 1)

    for y in range(0, size, 16):
        offset = 0 if (y // 16) % 2 == 0 else 8
        for x in range(offset, size, 16):
            pygame.draw.line(surf, mortar, (x, y), (x, y + 8), 1)

    return surf


def _metal_texture(size: int) -> pygame.Surface:
    surf = pygame.Surface((size, size))
    surf.fill((130, 130, 150))
    dark = (100, 100, 120)
    light = (170, 170, 190)

    for y in range(0, size, 6):
        pygame.draw.line(surf, dark, (0, y), (size, y), 1)
    for x in range(0, size, 12):
        pygame.draw.line(surf, light, (x, 0), (x, size), 1)

    return surf


def _tech_texture(size: int) -> pygame.Surface:
    surf = pygame.Surface((size, size))
    surf.fill((40, 110, 110))
    edge = (20, 70, 70)
    glow = (90, 180, 170)

    for y in range(0, size, 16):
        for x in range(0, size, 16):
            rect = pygame.Rect(x + 1, y + 1, 14, 14)
            pygame.draw.rect(surf, edge, rect, 1)
            if (x + y) % 32 == 0:
                pygame.draw.rect(surf, glow, rect.inflate(-8, -8), 0)

    return surf


def _imp_sprite(size: int, variant: int = 0, hurt: bool = False) -> pygame.Surface:
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    body = (170, 40, 40) if not hurt else (230, 90, 90)
    shadow = (120, 25, 25)
    outline = (60, 10, 10)
    eye = (255, 90, 90)
    pupil = (10, 0, 0)
    horn = (230, 220, 200)

    wobble = 2 if variant == 1 else 0
    cx = size // 2
    cy = size // 2 + 4 + wobble

    silhouette = [
        (cx, cy - 18),
        (cx + 16, cy - 10),
        (cx + 22, cy + 2),
        (cx + 14, cy + 16),
        (cx + 6, cy + 22),
        (cx - 6, cy + 22),
        (cx - 14, cy + 16),
        (cx - 22, cy + 2),
        (cx - 16, cy - 10),
    ]
    pygame.draw.polygon(surf, outline, silhouette)
    pygame.draw.polygon(surf, body, [(x, y + 1) for x, y in silhouette])

    pygame.draw.circle(surf, shadow, (cx, cy + 6), 18)
    pygame.draw.circle(surf, body, (cx, cy + 2), 16)
    pygame.draw.circle(surf, body, (cx, cy - 10), 12)

    pygame.draw.polygon(
        surf,
        horn,
        [(cx - 12, cy - 18), (cx - 22, cy - 26), (cx - 8, cy - 20)],
    )
    pygame.draw.polygon(
        surf,
        horn,
        [(cx + 12, cy - 18), (cx + 22, cy - 26), (cx + 8, cy - 20)],
    )

    pygame.draw.circle(surf, eye, (cx - 6, cy - 6), 4)
    pygame.draw.circle(surf, eye, (cx + 6, cy - 6), 4)
    pygame.draw.circle(surf, pupil, (cx - 6, cy - 6), 2)
    pygame.draw.circle(surf, pupil, (cx + 6, cy - 6), 2)

    pygame.draw.rect(surf, outline, pygame.Rect(cx - 8, cy + 2, 16, 6))
    pygame.draw.polygon(surf, (230, 230, 230), [(cx - 6, cy + 2), (cx - 2, cy + 2), (cx - 4, cy + 6)])
    pygame.draw.polygon(surf, (230, 230, 230), [(cx + 2, cy + 2), (cx + 6, cy + 2), (cx + 4, cy + 6)])

    pygame.draw.polygon(surf, outline, [(cx - 18, cy + 14), (cx - 26, cy + 20), (cx - 12, cy + 18)])
    pygame.draw.polygon(surf, outline, [(cx + 18, cy + 14), (cx + 26, cy + 20), (cx + 12, cy + 18)])

    return surf


def _imp_dead(size: int) -> pygame.Surface:
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    body = (80, 20, 20)
    gore = (140, 0, 0)
    pygame.draw.ellipse(surf, body, pygame.Rect(size // 2 - 20, size // 2 + 6, 40, 16))
    pygame.draw.ellipse(surf, (50, 10, 10), pygame.Rect(size // 2 - 14, size // 2 + 10, 28, 10))
    pygame.draw.circle(surf, gore, (size // 2 + 10, size // 2 + 14), 5)
    return surf


def _lich_sprite(size: int, variant: int = 0, hurt: bool = False) -> pygame.Surface:
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    body = (50, 160, 80) if not hurt else (110, 210, 110)
    dark = (25, 90, 45)
    outline = (10, 50, 25)
    eye = (120, 255, 160)
    pupil = (10, 20, 10)

    wobble = 2 if variant == 1 else 0
    cx = size // 2
    cy = size // 2 + 3 + wobble

    silhouette = [
        (cx, cy - 20),
        (cx + 16, cy - 12),
        (cx + 22, cy + 4),
        (cx + 12, cy + 18),
        (cx, cy + 22),
        (cx - 12, cy + 18),
        (cx - 22, cy + 4),
        (cx - 16, cy - 12),
    ]
    pygame.draw.polygon(surf, outline, silhouette)
    pygame.draw.polygon(surf, body, [(x, y + 1) for x, y in silhouette])

    pygame.draw.circle(surf, dark, (cx, cy + 6), 18)
    pygame.draw.circle(surf, body, (cx, cy + 2), 16)
    pygame.draw.ellipse(surf, body, pygame.Rect(cx - 12, cy - 18, 24, 16))

    pygame.draw.polygon(
        surf,
        outline,
        [(cx - 18, cy - 6), (cx - 26, cy - 2), (cx - 18, cy + 2)],
    )
    pygame.draw.polygon(
        surf,
        outline,
        [(cx + 18, cy - 6), (cx + 26, cy - 2), (cx + 18, cy + 2)],
    )

    pygame.draw.circle(surf, eye, (cx - 7, cy - 6), 4)
    pygame.draw.circle(surf, eye, (cx + 7, cy - 6), 4)
    pygame.draw.circle(surf, pupil, (cx - 7, cy - 6), 2)
    pygame.draw.circle(surf, pupil, (cx + 7, cy - 6), 2)

    jaw = pygame.Rect(cx - 12, cy + 4, 24, 8)
    pygame.draw.rect(surf, outline, jaw)
    pygame.draw.rect(surf, (200, 220, 210), pygame.Rect(cx - 10, cy + 4, 4, 6))
    pygame.draw.rect(surf, (200, 220, 210), pygame.Rect(cx + 6, cy + 4, 4, 6))

    for i in range(4):
        pygame.draw.line(
            surf,
            outline,
            (cx - 12 + i * 6, cy + 18),
            (cx - 8 + i * 6, cy + 24),
            2,
        )

    return surf


def _lich_dead(size: int) -> pygame.Surface:
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    body = (30, 80, 40)
    gore = (0, 80, 0)
    pygame.draw.ellipse(surf, body, pygame.Rect(size // 2 - 22, size // 2 + 8, 44, 16))
    pygame.draw.ellipse(surf, (20, 60, 30), pygame.Rect(size // 2 - 14, size // 2 + 12, 28, 10))
    pygame.draw.circle(surf, gore, (size // 2 - 12, size // 2 + 14), 5)
    return surf


def _fireball_sprite(size: int) -> pygame.Surface:
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    center = (size // 2, size // 2)
    for r, color in [
        (size // 3, (255, 140, 40, 120)),
        (size // 4, (255, 180, 60, 160)),
        (size // 6, (255, 220, 100, 210)),
    ]:
        pygame.draw.circle(surf, color, center, r)
    return surf


def _plasma_sprite(size: int) -> pygame.Surface:
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    center = (size // 2, size // 2)
    for r, color in [
        (size // 3, (40, 120, 220, 110)),
        (size // 4, (70, 170, 255, 160)),
        (size // 6, (130, 230, 255, 220)),
    ]:
        pygame.draw.circle(surf, color, center, r)
    pygame.draw.circle(surf, (200, 250, 255, 240), center, size // 10)
    return surf


def _ammo_bullets(size: int) -> pygame.Surface:
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    color = (220, 200, 70)
    pygame.draw.rect(surf, color, pygame.Rect(size // 2 - 6, size // 2 - 10, 6, 20), 0)
    pygame.draw.rect(surf, color, pygame.Rect(size // 2 + 2, size // 2 - 12, 6, 22), 0)
    return surf


def _ammo_shells(size: int) -> pygame.Surface:
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    shell = (200, 60, 40)
    cap = (240, 200, 80)
    pygame.draw.rect(surf, shell, pygame.Rect(size // 2 - 10, size // 2 - 10, 20, 20), 0)
    pygame.draw.rect(surf, cap, pygame.Rect(size // 2 - 10, size // 2 - 12, 20, 6), 0)
    return surf


def _ammo_cells(size: int) -> pygame.Surface:
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    body = (30, 80, 140)
    glow = (100, 200, 255)
    core = (180, 240, 255)
    pygame.draw.rect(surf, body, pygame.Rect(size // 2 - 10, size // 2 - 14, 20, 28), border_radius=3)
    pygame.draw.rect(surf, glow, pygame.Rect(size // 2 - 8, size // 2 - 10, 16, 20), border_radius=2)
    pygame.draw.rect(surf, core, pygame.Rect(size // 2 - 4, size // 2 - 4, 8, 8), border_radius=2)
    return surf


def _medkit(size: int) -> pygame.Surface:
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    base = (200, 40, 40)
    white = (240, 240, 240)
    pygame.draw.rect(surf, base, pygame.Rect(size // 2 - 14, size // 2 - 10, 28, 20), 0)
    pygame.draw.rect(surf, white, pygame.Rect(size // 2 - 4, size // 2 - 8, 8, 16), 0)
    pygame.draw.rect(surf, white, pygame.Rect(size // 2 - 10, size // 2 - 2, 20, 4), 0)
    return surf


def _armor(size: int) -> pygame.Surface:
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    base = (60, 90, 180)
    edge = (30, 60, 140)
    pygame.draw.polygon(
        surf,
        base,
        [
            (size // 2, size // 2 - 14),
            (size // 2 + 16, size // 2 - 2),
            (size // 2 + 10, size // 2 + 14),
            (size // 2 - 10, size // 2 + 14),
            (size // 2 - 16, size // 2 - 2),
        ],
    )
    pygame.draw.polygon(
        surf,
        edge,
        [
            (size // 2, size // 2 - 14),
            (size // 2 + 16, size // 2 - 2),
            (size // 2 + 10, size // 2 + 14),
            (size // 2 - 10, size // 2 + 14),
            (size // 2 - 16, size // 2 - 2),
        ],
        2,
    )
    return surf


def _weapon_pistol(width: int, height: int) -> pygame.Surface:
    return _weapon_pistol_sprite(width, height, variant="idle")


def _weapon_pistol_sprite(width: int, height: int, variant: str = "idle") -> pygame.Surface:
    surf = pygame.Surface((width, height), pygame.SRCALPHA)
    outline = (18, 18, 20)
    metal_dark = (42, 44, 50)
    metal_mid = (76, 80, 90)
    metal_light = (132, 118, 92)
    barrel_dark = (28, 30, 34)
    grip_dark = (54, 34, 24)
    grip_mid = (92, 60, 42)
    glove = (130, 95, 62)
    glove_shadow = (88, 58, 40)

    slide_shift = 0
    raise_y = 0
    if variant == "fire_1":
        slide_shift = -9
        raise_y = -3
    elif variant == "fire_2":
        slide_shift = -5
        raise_y = -1
    elif variant == "switch_in":
        raise_y = 10
    elif variant == "switch_out":
        raise_y = 16

    base_x = width // 2 + 10
    base_y = height - 26 + raise_y

    pygame.draw.ellipse(surf, (0, 0, 0, 90), pygame.Rect(base_x - 48, base_y - 10, 88, 18))

    hand_points = [
        (base_x - 4, base_y - 4),
        (base_x + 16, base_y - 2),
        (base_x + 22, base_y + 14),
        (base_x + 8, base_y + 20),
        (base_x - 14, base_y + 12),
        (base_x - 18, base_y + 2),
    ]
    pygame.draw.polygon(surf, glove_shadow, [(x + 2, y + 3) for x, y in hand_points])
    pygame.draw.polygon(surf, glove, hand_points)

    grip_points = [
        (base_x - 12, base_y - 30),
        (base_x + 6, base_y - 28),
        (base_x + 12, base_y + 6),
        (base_x - 8, base_y + 8),
        (base_x - 18, base_y - 8),
    ]
    pygame.draw.polygon(surf, outline, [(x - 1, y - 1) for x, y in grip_points])
    pygame.draw.polygon(surf, grip_mid, grip_points)
    pygame.draw.polygon(
        surf,
        grip_dark,
        [(base_x - 10, base_y - 20), (base_x + 2, base_y - 18), (base_x + 6, base_y + 2), (base_x - 6, base_y + 3)],
    )

    trigger_guard = [(base_x - 6, base_y - 26), (base_x + 8, base_y - 25), (base_x + 10, base_y - 14), (base_x + 2, base_y - 10)]
    pygame.draw.polygon(surf, outline, trigger_guard, 2)

    slide_rect = pygame.Rect(base_x - 88 + slide_shift, base_y - 54, 110, 22)
    barrel_rect = pygame.Rect(base_x + 12, base_y - 50, 30, 14)
    frame_rect = pygame.Rect(base_x - 48, base_y - 36, 70, 16)
    muzzle_rect = pygame.Rect(base_x + 38, base_y - 48, 10, 10)

    pygame.draw.rect(surf, outline, slide_rect.inflate(4, 4), border_radius=2)
    pygame.draw.rect(surf, metal_mid, slide_rect, border_radius=2)
    pygame.draw.line(surf, metal_light, slide_rect.topleft, (slide_rect.right - 12, slide_rect.top), 2)
    pygame.draw.rect(surf, metal_dark, pygame.Rect(slide_rect.x + 10, slide_rect.y + 8, 28, 5))
    pygame.draw.rect(surf, barrel_dark, barrel_rect, border_radius=2)
    pygame.draw.rect(surf, outline, frame_rect.inflate(4, 4), border_radius=2)
    pygame.draw.rect(surf, metal_dark, frame_rect, border_radius=2)
    pygame.draw.line(surf, metal_light, (frame_rect.x + 8, frame_rect.y + 2), (frame_rect.right - 8, frame_rect.y + 2), 1)
    pygame.draw.rect(surf, outline, muzzle_rect.inflate(2, 2))
    pygame.draw.rect(surf, barrel_dark, muzzle_rect)
    pygame.draw.rect(surf, (20, 20, 22), pygame.Rect(muzzle_rect.x + 2, muzzle_rect.y + 2, 4, 4))

    sight_color = (170, 150, 120)
    pygame.draw.rect(surf, sight_color, pygame.Rect(slide_rect.x + 10, slide_rect.y - 4, 8, 4))
    pygame.draw.rect(surf, sight_color, pygame.Rect(slide_rect.right - 14, slide_rect.y - 5, 6, 5))

    if variant.startswith("fire"):
        pygame.draw.rect(surf, (180, 140, 70), pygame.Rect(slide_rect.x + 36, slide_rect.y + 5, 16, 4))
        pygame.draw.rect(surf, (255, 220, 130), pygame.Rect(muzzle_rect.right + 2, muzzle_rect.y + 2, 4, 2))
    return surf


def _weapon_shotgun(width: int, height: int) -> pygame.Surface:
    return _weapon_shotgun_sprite(width, height, variant="idle")


def _weapon_shotgun_sprite(width: int, height: int, variant: str = "idle") -> pygame.Surface:
    surf = pygame.Surface((width, height), pygame.SRCALPHA)
    outline = (18, 18, 20)
    metal_dark = (42, 44, 48)
    metal_mid = (78, 80, 84)
    metal_light = (132, 120, 94)
    wood_dark = (66, 50, 30)
    wood_mid = (98, 76, 44)
    wood_high = (128, 104, 62)
    glove = (114, 84, 58)
    glove_shadow = (76, 54, 38)

    body_shift = 0
    recoil_raise = 0
    pump_shift = 0
    switch_drop = 0
    if variant == "fire_1":
        body_shift = -10
        recoil_raise = -7
    elif variant == "fire_2":
        body_shift = -5
        recoil_raise = -3
    elif variant == "pump_1":
        pump_shift = -16
        recoil_raise = 2
    elif variant == "pump_2":
        pump_shift = -26
        recoil_raise = 4
    elif variant == "switch_in":
        switch_drop = 16
    elif variant == "switch_out":
        switch_drop = 24

    base_x = width // 2 - 10
    base_y = height - 30 + recoil_raise + switch_drop

    pygame.draw.ellipse(surf, (0, 0, 0, 95), pygame.Rect(base_x - 112, base_y - 4, 224, 22))

    hand_left = [
        (base_x - 20, base_y + 2),
        (base_x + 14, base_y + 4),
        (base_x + 22, base_y + 22),
        (base_x - 8, base_y + 26),
        (base_x - 28, base_y + 14),
    ]
    pygame.draw.polygon(surf, glove_shadow, [(x + 3, y + 3) for x, y in hand_left])
    pygame.draw.polygon(surf, glove, hand_left)

    stock_points = [
        (base_x - 90, base_y - 18),
        (base_x - 30, base_y - 28),
        (base_x - 14, base_y - 8),
        (base_x - 38, base_y + 8),
        (base_x - 84, base_y + 2),
    ]
    pygame.draw.polygon(surf, outline, [(x - 1, y - 1) for x, y in stock_points])
    pygame.draw.polygon(surf, wood_mid, stock_points)
    pygame.draw.line(surf, wood_high, (base_x - 82, base_y - 12), (base_x - 40, base_y - 20), 2)
    pygame.draw.line(surf, wood_dark, (base_x - 74, base_y - 4), (base_x - 42, base_y + 1), 2)

    receiver = pygame.Rect(base_x - 26 + body_shift, base_y - 34, 76, 28)
    top_line = pygame.Rect(base_x - 8 + body_shift, base_y - 40, 86, 6)
    barrel = pygame.Rect(base_x + 36 + body_shift, base_y - 26, 118, 12)
    mag_tube = pygame.Rect(base_x + 34 + body_shift, base_y - 12, 124, 8)
    muzzle = pygame.Rect(base_x + 150 + body_shift, base_y - 28, 12, 16)

    pygame.draw.rect(surf, outline, receiver.inflate(6, 6), border_radius=3)
    pygame.draw.rect(surf, metal_mid, receiver, border_radius=3)
    pygame.draw.line(surf, metal_light, (receiver.x + 8, receiver.y + 3), (receiver.right - 8, receiver.y + 3), 2)
    pygame.draw.rect(surf, metal_dark, pygame.Rect(receiver.x + 14, receiver.y + 9, 18, 8))
    pygame.draw.rect(surf, metal_dark, pygame.Rect(receiver.x + 44, receiver.y + 8, 20, 10))

    pygame.draw.rect(surf, outline, top_line.inflate(4, 4), border_radius=2)
    pygame.draw.rect(surf, metal_dark, top_line, border_radius=2)
    pygame.draw.rect(surf, outline, barrel.inflate(3, 3), border_radius=2)
    pygame.draw.rect(surf, metal_dark, barrel, border_radius=2)
    pygame.draw.line(surf, metal_light, (barrel.x + 10, barrel.y + 1), (barrel.right - 10, barrel.y + 1), 1)
    pygame.draw.rect(surf, outline, mag_tube.inflate(2, 2), border_radius=2)
    pygame.draw.rect(surf, metal_mid, mag_tube, border_radius=2)
    pygame.draw.rect(surf, outline, muzzle.inflate(2, 2))
    pygame.draw.rect(surf, metal_dark, muzzle)
    pygame.draw.rect(surf, (18, 18, 22), pygame.Rect(muzzle.x + 3, muzzle.y + 4, 5, 6))

    pump = pygame.Rect(base_x + 50 + body_shift + pump_shift, base_y - 8, 58, 16)
    pygame.draw.rect(surf, outline, pump.inflate(4, 4), border_radius=3)
    pygame.draw.rect(surf, wood_mid, pump, border_radius=3)
    pygame.draw.line(surf, wood_high, (pump.x + 6, pump.y + 3), (pump.right - 6, pump.y + 3), 2)
    pygame.draw.line(surf, wood_dark, (pump.x + 7, pump.bottom - 4), (pump.right - 7, pump.bottom - 4), 2)
    for offset in range(8, pump.width - 8, 10):
        pygame.draw.line(surf, wood_dark, (pump.x + offset, pump.y + 2), (pump.x + offset, pump.bottom - 3), 1)

    grip_points = [
        (base_x - 6, base_y - 6),
        (base_x + 12, base_y - 6),
        (base_x + 18, base_y + 24),
        (base_x - 2, base_y + 26),
        (base_x - 10, base_y + 6),
    ]
    pygame.draw.polygon(surf, outline, [(x - 1, y - 1) for x, y in grip_points])
    pygame.draw.polygon(surf, wood_mid, grip_points)
    pygame.draw.polygon(
        surf,
        wood_dark,
        [(base_x - 3, base_y - 1), (base_x + 10, base_y - 1), (base_x + 12, base_y + 19), (base_x + 2, base_y + 20)],
    )

    front_sight = pygame.Rect(barrel.right - 20, barrel.y - 6, 8, 6)
    rear_sight = pygame.Rect(receiver.x + 18, top_line.y - 4, 10, 4)
    pygame.draw.rect(surf, metal_light, front_sight)
    pygame.draw.rect(surf, metal_light, rear_sight)

    if variant.startswith("fire"):
        pygame.draw.rect(surf, (176, 136, 72), pygame.Rect(receiver.x + 18, receiver.y + 8, 18, 6))
        pygame.draw.rect(surf, (255, 220, 120), pygame.Rect(receiver.x + 42, receiver.y + 6, 8, 3))
    return surf


def _weapon_plasma(width: int, height: int) -> pygame.Surface:
    return _weapon_plasma_sprite(width, height, variant="idle_0")


def _weapon_plasma_sprite(width: int, height: int, variant: str = "idle_0") -> pygame.Surface:
    surf = pygame.Surface((width, height), pygame.SRCALPHA)
    outline = (10, 16, 24)
    shell_dark = (20, 28, 42)
    shell_mid = (34, 50, 72)
    shell_light = (66, 86, 112)
    coil_dark = (24, 96, 136)
    coil_mid = (48, 160, 220)
    coil_bright = (155, 235, 255)
    grip_dark = (42, 30, 20)
    grip_mid = (70, 50, 34)
    glow_shift = 0
    body_raise = 0
    if variant == "idle_1":
        glow_shift = 1
    elif variant == "idle_2":
        glow_shift = 2
    elif variant == "idle_3":
        glow_shift = 1
    elif variant == "fire_0":
        glow_shift = 3
        body_raise = -2
    elif variant == "fire_1":
        glow_shift = 5
        body_raise = -4
    elif variant == "fire_2":
        glow_shift = 4
        body_raise = -2
    elif variant == "fire_3":
        glow_shift = 2
        body_raise = -1
    elif variant == "switch_in":
        body_raise = 12
    elif variant == "switch_out":
        body_raise = 18

    base_x = width // 2 + 2
    base_y = height - 30 + body_raise

    pygame.draw.ellipse(surf, (0, 0, 0, 92), pygame.Rect(base_x - 80, base_y - 6, 168, 20))

    body = pygame.Rect(base_x - 82, base_y - 48, 156, 34)
    spine = pygame.Rect(base_x - 36, base_y - 62, 100, 14)
    chamber = pygame.Rect(base_x + 28, base_y - 42, 40, 28)
    barrel = pygame.Rect(base_x + 68, base_y - 36, 46, 16)
    grip = pygame.Rect(base_x - 18, base_y - 14, 40, 28)

    pygame.draw.rect(surf, outline, body.inflate(6, 6), border_radius=8)
    pygame.draw.rect(surf, shell_mid, body, border_radius=8)
    pygame.draw.line(surf, shell_light, (body.x + 12, body.y + 4), (body.right - 12, body.y + 4), 2)
    pygame.draw.rect(surf, outline, spine.inflate(4, 4), border_radius=5)
    pygame.draw.rect(surf, shell_dark, spine, border_radius=5)
    pygame.draw.rect(surf, outline, chamber.inflate(4, 4), border_radius=5)
    pygame.draw.rect(surf, shell_dark, chamber, border_radius=5)
    pygame.draw.rect(surf, outline, barrel.inflate(3, 3), border_radius=4)
    pygame.draw.rect(surf, shell_dark, barrel, border_radius=4)
    pygame.draw.rect(surf, outline, grip.inflate(4, 4), border_radius=5)
    pygame.draw.rect(surf, grip_mid, grip, border_radius=5)
    pygame.draw.line(surf, grip_dark, (grip.x + 8, grip.y + 4), (grip.x + 8, grip.bottom - 4), 2)
    pygame.draw.line(surf, grip_dark, (grip.right - 10, grip.y + 4), (grip.right - 10, grip.bottom - 4), 2)

    coil_y = base_y - 32
    for i in range(4):
        cx = base_x - 42 + i * 26
        pygame.draw.rect(surf, outline, pygame.Rect(cx - 10, coil_y - 12, 20, 24), border_radius=4)
        pygame.draw.rect(surf, coil_dark, pygame.Rect(cx - 8, coil_y - 10, 16, 20), border_radius=4)
        glow_h = 8 + glow_shift
        pygame.draw.rect(
            surf,
            coil_mid,
            pygame.Rect(cx - 6, coil_y - glow_h // 2, 12, glow_h),
            border_radius=3,
        )
        pygame.draw.rect(
            surf,
            coil_bright,
            pygame.Rect(cx - 3, coil_y - max(4, glow_h // 3), 6, max(6, glow_h // 2)),
            border_radius=2,
        )

    energy_channel = pygame.Rect(base_x - 46, base_y - 27, 118, 6)
    pygame.draw.rect(surf, (26, 80, 118), energy_channel, border_radius=3)
    pygame.draw.rect(
        surf,
        (90, 200, 245),
        pygame.Rect(energy_channel.x + 6, energy_channel.y + 1, energy_channel.width - 12, energy_channel.height - 2),
        border_radius=2,
    )
    pygame.draw.rect(
        surf,
        (180, 244, 255),
        pygame.Rect(energy_channel.x + 28, energy_channel.y + 2, energy_channel.width - 56, energy_channel.height - 4),
        border_radius=2,
    )

    sight = pygame.Rect(spine.x + 18, spine.y - 5, 18, 5)
    rear = pygame.Rect(spine.right - 26, spine.y - 4, 12, 4)
    pygame.draw.rect(surf, coil_bright, sight)
    pygame.draw.rect(surf, coil_bright, rear)
    pygame.draw.rect(surf, (150, 230, 255), pygame.Rect(chamber.x + 8, chamber.y + 8, 20, 12), border_radius=4)

    if variant.startswith("fire"):
        pygame.draw.rect(surf, (190, 250, 255), pygame.Rect(chamber.x + 6, chamber.y + 6, 24, 16), border_radius=4)
        pygame.draw.rect(surf, (120, 220, 255), pygame.Rect(barrel.right - 6, barrel.y + 2, 8, 8), border_radius=3)
    return surf


def _weapon_plasma_glow_mask(width: int, height: int) -> pygame.Surface:
    surf = pygame.Surface((width, height), pygame.SRCALPHA)
    cyan_outer = (20, 120, 170, 36)
    cyan_mid = (40, 190, 240, 64)
    cyan_core = (130, 240, 255, 90)
    base_x = width // 2 + 2
    base_y = height - 30
    for i in range(4):
        cx = base_x - 42 + i * 26
        pygame.draw.circle(surf, cyan_outer, (cx, base_y - 32), 18)
        pygame.draw.circle(surf, cyan_mid, (cx, base_y - 32), 12)
        pygame.draw.circle(surf, cyan_core, (cx, base_y - 32), 7)
    pygame.draw.rect(surf, cyan_outer, pygame.Rect(base_x - 54, base_y - 34, 136, 22), border_radius=9)
    pygame.draw.rect(surf, cyan_mid, pygame.Rect(base_x - 44, base_y - 29, 112, 12), border_radius=6)
    pygame.draw.rect(surf, cyan_core, pygame.Rect(base_x - 20, base_y - 27, 56, 8), border_radius=4)
    pygame.draw.circle(surf, cyan_mid, (base_x + 48, base_y - 28), 18)
    pygame.draw.circle(surf, cyan_core, (base_x + 48, base_y - 28), 10)
    return surf


def _muzzle_flash(width: int, height: int) -> pygame.Surface:
    surf = pygame.Surface((width, height), pygame.SRCALPHA)
    core = (255, 240, 170, 220)
    glow = (255, 200, 70, 140)
    points = [
        (width // 2, 0),
        (width * 3 // 4, height // 3),
        (width, height // 2),
        (width * 3 // 4, height * 2 // 3),
        (width // 2, height),
        (width // 4, height * 2 // 3),
        (0, height // 2),
        (width // 4, height // 3),
    ]
    pygame.draw.polygon(surf, glow, points)
    pygame.draw.circle(surf, core, (width // 2, height // 2), min(width, height) // 4)
    return surf


def _muzzle_flash_large(width: int, height: int) -> pygame.Surface:
    surf = pygame.Surface((width, height), pygame.SRCALPHA)
    outer = (255, 140, 40, 96)
    glow = (255, 186, 90, 148)
    core = (255, 244, 190, 230)
    points = [
        (width // 2, 0),
        (width * 3 // 4, height // 4),
        (width - 4, height // 2),
        (width * 4 // 5, height * 3 // 4),
        (width // 2, height - 4),
        (width // 5, height * 3 // 4),
        (4, height // 2),
        (width // 4, height // 4),
    ]
    pygame.draw.polygon(surf, outer, points)
    pygame.draw.polygon(surf, glow, [(x * 9 // 10 + width // 20, y * 9 // 10 + height // 20) for x, y in points])
    pygame.draw.circle(surf, core, (width // 2, height // 2), min(width, height) // 4)
    pygame.draw.circle(surf, (255, 250, 220, 240), (width // 2, height // 2), min(width, height) // 7)
    return surf


def _muzzle_flash_small(width: int, height: int) -> pygame.Surface:
    surf = pygame.Surface((width, height), pygame.SRCALPHA)
    glow = (255, 170, 80, 130)
    core = (255, 240, 170, 220)
    points = [
        (width // 2, 0),
        (width * 3 // 4, height // 3),
        (width - 4, height // 2),
        (width * 3 // 4, height * 2 // 3),
        (width // 2, height - 2),
        (width // 4, height * 2 // 3),
        (4, height // 2),
        (width // 4, height // 3),
    ]
    pygame.draw.polygon(surf, glow, points)
    pygame.draw.circle(surf, core, (width // 2, height // 2), min(width, height) // 5)
    return surf


def _blood_blob(size: int) -> pygame.Surface:
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    for r, color in [
        (size // 6, (180, 10, 10, 200)),
        (size // 8, (120, 0, 0, 220)),
    ]:
        pygame.draw.circle(surf, color, (size // 2, size // 2), r)
    return surf


def _blood_pool(size: int) -> pygame.Surface:
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    pygame.draw.ellipse(surf, (120, 0, 0, 160), pygame.Rect(size // 2 - 14, size // 2 - 4, 28, 10))
    pygame.draw.ellipse(surf, (90, 0, 0, 200), pygame.Rect(size // 2 - 10, size // 2 - 2, 20, 8))
    return surf


def _poison_pool(size: int) -> pygame.Surface:
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    pygame.draw.ellipse(surf, (40, 140, 60, 160), pygame.Rect(size // 2 - 16, size // 2 - 4, 32, 12))
    pygame.draw.ellipse(surf, (20, 90, 40, 200), pygame.Rect(size // 2 - 10, size // 2 - 2, 20, 8))
    pygame.draw.circle(surf, (90, 200, 120, 180), (size // 2 + 6, size // 2 - 1), 2)
    return surf


def _hourglass_sprite(size: int) -> pygame.Surface:
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    center = size // 2
    glow = pygame.Rect(center - size // 4, center - size // 4, size // 2, size // 2)
    pygame.draw.ellipse(surf, (40, 110, 170, 70), glow)
    pygame.draw.ellipse(surf, (120, 210, 255, 90), glow.inflate(-8, -8))

    frame = (174, 134, 74)
    frame_dark = (88, 58, 28)
    sand = (236, 212, 142)
    sand_dark = (186, 148, 78)
    glass = (170, 230, 255, 80)

    top = pygame.Rect(center - 12, center - 18, 24, 5)
    bottom = pygame.Rect(center - 12, center + 13, 24, 5)
    pygame.draw.rect(surf, frame_dark, top.inflate(2, 2), border_radius=2)
    pygame.draw.rect(surf, frame_dark, bottom.inflate(2, 2), border_radius=2)
    pygame.draw.rect(surf, frame, top, border_radius=2)
    pygame.draw.rect(surf, frame, bottom, border_radius=2)
    pygame.draw.line(surf, frame, (center - 10, center - 15), (center - 8, center + 15), 2)
    pygame.draw.line(surf, frame, (center + 10, center - 15), (center + 8, center + 15), 2)

    upper = [(center - 8, center - 14), (center + 8, center - 14), (center + 3, center - 2), (center - 3, center - 2)]
    lower = [(center - 3, center + 2), (center + 3, center + 2), (center + 8, center + 14), (center - 8, center + 14)]
    pygame.draw.polygon(surf, glass, upper)
    pygame.draw.polygon(surf, glass, lower)
    pygame.draw.polygon(surf, sand, [(center - 7, center - 13), (center + 7, center - 13), (center + 2, center - 6), (center - 2, center - 6)])
    pygame.draw.polygon(surf, sand_dark, [(center - 5, center + 9), (center + 5, center + 9), (center + 7, center + 13), (center - 7, center + 13)])
    pygame.draw.line(surf, sand, (center, center - 2), (center, center + 8), 1)
    return surf


def _exit_sprite(size: int) -> pygame.Surface:
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    core = (80, 220, 255, 200)
    glow = (30, 120, 160, 120)
    pygame.draw.circle(surf, glow, (size // 2, size // 2), size // 2 - 4)
    pygame.draw.circle(surf, core, (size // 2, size // 2), size // 4)
    pygame.draw.circle(surf, (240, 240, 255, 220), (size // 2, size // 2), size // 8)
    _draw_pixel_text(surf, "EXIT", size // 2 - 14, size // 2 + 10, 2, (10, 10, 10))
    _draw_pixel_text(surf, "EXIT", size // 2 - 13, size // 2 + 9, 2, (230, 230, 230))
    return surf


def _trooper_sprite(size: int, variant: int = 0, hurt: bool = False, attack: bool = False) -> pygame.Surface:
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    body = (90, 70, 60) if not hurt else (160, 110, 100)
    armor = (110, 110, 120)
    blood = (120, 20, 20)
    eye = (255, 220, 200)
    wobble = 2 if variant == 1 else 0
    cx = size // 2
    cy = size // 2 + wobble

    pygame.draw.rect(surf, body, pygame.Rect(cx - 8, cy - 18, 16, 16))
    pygame.draw.rect(surf, armor, pygame.Rect(cx - 12, cy - 6, 24, 16))
    pygame.draw.rect(surf, armor, pygame.Rect(cx - 10, cy + 8, 20, 10))
    pygame.draw.rect(surf, body, pygame.Rect(cx - 6, cy + 18, 12, 8))
    pygame.draw.circle(surf, blood, (cx - 8, cy + 2), 3)
    pygame.draw.circle(surf, blood, (cx + 6, cy + 4), 2)

    pygame.draw.rect(surf, eye, pygame.Rect(cx - 5, cy - 14, 4, 4))
    pygame.draw.rect(surf, eye, pygame.Rect(cx + 1, cy - 14, 4, 4))
    pygame.draw.rect(surf, (20, 20, 20), pygame.Rect(cx - 8, cy - 2, 16, 3))
    pygame.draw.rect(surf, (30, 30, 30), pygame.Rect(cx + 4, cy + 2, 12, 4))
    if attack:
        pygame.draw.circle(surf, (255, 220, 120), (cx + 18, cy + 4), 4)
        pygame.draw.circle(surf, (255, 160, 60), (cx + 18, cy + 4), 6, 2)
    return surf


def _trooper_dead(size: int) -> pygame.Surface:
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    pygame.draw.ellipse(surf, (60, 40, 30), pygame.Rect(size // 2 - 18, size // 2 + 10, 36, 12))
    pygame.draw.ellipse(surf, (120, 20, 20), pygame.Rect(size // 2 - 10, size // 2 + 12, 20, 8))
    return surf


def _spider_sprite(size: int, variant: int = 0, hurt: bool = False, attack: bool = False) -> pygame.Surface:
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    metal = (90, 90, 95) if not hurt else (140, 90, 90)
    dark = (50, 50, 55)
    plate = (120, 120, 130)
    red = (200, 40, 40)
    glow = (255, 120, 80)
    gun = (110, 110, 120)
    cx = size // 2
    cy = size // 2 + (2 if variant == 1 else 0)

    # Main chassis
    pygame.draw.ellipse(surf, dark, pygame.Rect(cx - 18, cy - 6, 36, 20))
    pygame.draw.ellipse(surf, metal, pygame.Rect(cx - 16, cy - 10, 32, 22))
    pygame.draw.ellipse(surf, plate, pygame.Rect(cx - 12, cy - 18, 24, 14))

    # Skull-like face
    pygame.draw.rect(surf, (170, 160, 150), pygame.Rect(cx - 8, cy - 18, 16, 10))
    pygame.draw.rect(surf, (110, 100, 90), pygame.Rect(cx - 8, cy - 12, 16, 6))
    pygame.draw.circle(surf, red, (cx - 4, cy - 14), 2)
    pygame.draw.circle(surf, red, (cx + 4, cy - 14), 2)
    pygame.draw.rect(surf, (30, 30, 30), pygame.Rect(cx - 6, cy - 8, 12, 3))

    # Gun arms
    pygame.draw.rect(surf, gun, pygame.Rect(cx - 26, cy - 2, 10, 6))
    pygame.draw.rect(surf, gun, pygame.Rect(cx + 16, cy - 2, 10, 6))
    pygame.draw.rect(surf, dark, pygame.Rect(cx - 30, cy - 1, 6, 4))
    pygame.draw.rect(surf, dark, pygame.Rect(cx + 24, cy - 1, 6, 4))

    # Legs
    for i in range(-2, 3):
        pygame.draw.line(surf, dark, (cx - 14, cy + i * 3), (cx - 28, cy + 8 + i * 2), 2)
        pygame.draw.line(surf, dark, (cx + 14, cy + i * 3), (cx + 28, cy + 8 + i * 2), 2)

    if attack:
        pygame.draw.circle(surf, glow, (cx - 30, cy), 4)
        pygame.draw.circle(surf, glow, (cx + 30, cy), 4)
        pygame.draw.circle(surf, (255, 200, 120), (cx - 30, cy), 2)
        pygame.draw.circle(surf, (255, 200, 120), (cx + 30, cy), 2)
    return surf


def _spider_dead(size: int) -> pygame.Surface:
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    pygame.draw.ellipse(surf, (40, 40, 45), pygame.Rect(size // 2 - 20, size // 2 + 8, 40, 16))
    pygame.draw.rect(surf, (80, 80, 90), pygame.Rect(size // 2 - 10, size // 2 + 2, 20, 8))
    pygame.draw.circle(surf, (120, 20, 20), (size // 2 + 8, size // 2 + 12), 4)
    pygame.draw.line(surf, (30, 30, 30), (size // 2 - 6, size // 2 + 10), (size // 2 - 18, size // 2 + 16), 2)
    pygame.draw.line(surf, (30, 30, 30), (size // 2 + 6, size // 2 + 10), (size // 2 + 18, size // 2 + 16), 2)
    return surf


def _bullet_sprite(size: int) -> pygame.Surface:
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    pygame.draw.circle(surf, (240, 220, 120), (size // 2, size // 2), 4)
    pygame.draw.circle(surf, (200, 160, 80), (size // 2, size // 2), 6, 1)
    return surf


def _player_bullet_sprite(size: int, variant: str = "pistol") -> pygame.Surface:
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    center = size // 2
    if variant == "machinegun":
        outer = (255, 210, 110, 90)
        core = (255, 236, 170, 220)
        ring = (240, 184, 88, 170)
        trail = (255, 180, 90, 120)
        radius = max(2, size // 10)
        length = max(10, size // 4)
    else:
        outer = (255, 184, 96, 100)
        core = (255, 246, 188, 230)
        ring = (220, 150, 76, 180)
        trail = (255, 158, 78, 130)
        radius = max(3, size // 9)
        length = max(14, size // 3)
    pygame.draw.ellipse(surf, outer, pygame.Rect(center - length // 2, center - radius - 2, length, radius * 2 + 4))
    pygame.draw.ellipse(surf, trail, pygame.Rect(center - length // 2 - 4, center - radius, length, radius * 2))
    pygame.draw.circle(surf, ring, (center + length // 3, center), radius + 1)
    pygame.draw.circle(surf, core, (center + length // 3, center), radius)
    pygame.draw.rect(
        surf,
        core,
        pygame.Rect(center - length // 2 + 2, center - max(1, radius // 2), length - 2, max(2, radius)),
        border_radius=max(1, radius // 2),
    )
    return surf


def _spit_sprite(size: int) -> pygame.Surface:
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    pygame.draw.circle(surf, (80, 200, 80, 200), (size // 2, size // 2), 6)
    pygame.draw.circle(surf, (40, 120, 40, 220), (size // 2, size // 2), 8, 2)
    return surf


def _inkbolt_sprite(size: int) -> pygame.Surface:
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    center = size // 2
    pygame.draw.circle(surf, (18, 10, 28, 90), (center, center), size // 3)
    pygame.draw.circle(surf, (40, 18, 56, 170), (center, center), size // 5)
    pygame.draw.circle(surf, (78, 160, 132, 220), (center, center), size // 9)
    pygame.draw.circle(surf, (190, 240, 225, 230), (center + size // 18, center - size // 18), size // 18)
    for angle in range(0, 360, 45):
        rad = math.radians(angle)
        x = center + int(math.cos(rad) * size * 0.2)
        y = center + int(math.sin(rad) * size * 0.2)
        pygame.draw.circle(surf, (46, 18, 60, 110), (x, y), size // 12)
    return surf


def _draw_pixel_text(
    surf: pygame.Surface,
    text: str,
    x: int,
    y: int,
    scale: int,
    color: tuple[int, int, int],
) -> None:
    glyphs = {
        "E": ["111", "100", "111", "100", "111"],
        "X": ["101", "010", "010", "010", "101"],
        "I": ["111", "010", "010", "010", "111"],
        "T": ["111", "010", "010", "010", "010"],
        "A": ["111", "101", "111", "101", "101"],
        "R": ["110", "101", "110", "101", "101"],
        "O": ["111", "101", "101", "101", "111"],
        "S": ["111", "100", "111", "001", "111"],
        "P": ["111", "101", "111", "100", "100"],
    }
    cursor = x
    for ch in text:
        rows = glyphs.get(ch)
        if rows is None:
            cursor += 4 * scale
            continue
        for ry, row in enumerate(rows):
            for rx, bit in enumerate(row):
                if bit == "1":
                    pygame.draw.rect(
                        surf,
                        color,
                        pygame.Rect(cursor + rx * scale, y + ry * scale, scale, scale),
                    )
        cursor += (len(rows[0]) + 1) * scale
