from __future__ import annotations

import math
import random
from pathlib import Path

import pygame

HUD_HEIGHT = 90
HUD_FACE_SIZE = 64
HUD_FACE_BOX_SIZE = (100, 72)
HUD_FACE_OFFSET = (0, 16)
WEAPON_VIEW_Y_OFFSET = 34
_MENU_LOGO: pygame.Surface | None = None
_MENU_BG: pygame.Surface | None = None
_MENU_BG_MISSING = False
_PLAYER_FACE_CACHE: dict[str, pygame.Surface | None] | None = None
_MENU_CHARACTER_CACHE: dict[str, pygame.Surface | None] = {}


def _get_menu_bg() -> pygame.Surface | None:
    global _MENU_BG, _MENU_BG_MISSING
    if _MENU_BG is None and not _MENU_BG_MISSING:
        path = Path(__file__).resolve().parent.parent / "assets" / "menu_bg.png"
        try:
            _MENU_BG = pygame.image.load(str(path)).convert()
        except Exception:
            _MENU_BG_MISSING = True
    return _MENU_BG


def _draw_menu_background(screen: pygame.Surface) -> None:
    width = screen.get_width()
    height = screen.get_height()

    bg = _get_menu_bg()
    if bg is not None:
        screen.blit(pygame.transform.scale(bg, (width, height)), (0, 0))
        overlay = pygame.Surface((width, height), pygame.SRCALPHA)
        overlay.fill((20, 4, 4, 120))
        screen.blit(overlay, (0, 0))
    else:
        screen.fill((18, 6, 6))

    for y in range(0, height, 2):
        shade = 10 + int(6 * math.sin(y * 0.15))
        pygame.draw.line(screen, (shade + 6, 4, 4), (0, y), (width, y))
    for y in range(0, height, 3):
        pygame.draw.line(screen, (12, 6, 6), (0, y), (width, y))


def _draw_menu_glass(
    screen: pygame.Surface,
    rect: pygame.Rect,
    fill: tuple[int, int, int, int] = (12, 8, 8, 124),
    border: tuple[int, int, int, int] = (132, 72, 52, 190),
) -> None:
    panel = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
    pygame.draw.rect(panel, fill, panel.get_rect(), border_radius=6)
    pygame.draw.rect(panel, border, panel.get_rect(), 2, border_radius=6)
    shine = pygame.Surface((rect.width, max(10, rect.height // 5)), pygame.SRCALPHA)
    pygame.draw.rect(shine, (255, 180, 120, 18), shine.get_rect(), border_radius=6)
    panel.blit(shine, (0, 0))
    screen.blit(panel, rect.topleft)


def get_menu_layout(width: int, height: int, option_count: int) -> dict[str, object]:
    left_panel = pygame.Rect(width // 2 - 170, 188, 340, 308)
    right_panel = pygame.Rect(width // 2 - 220, 512, 440, 56)
    footer = pygame.Rect(width // 2 - 220, height - 52, 440, 1)
    header_pos = (left_panel.centerx - 74, left_panel.y - 28)
    option_y = left_panel.y + 28
    option_h = 38
    option_rects = [
        pygame.Rect(left_panel.x + 18, option_y + idx * option_h, left_panel.width - 36, option_h - 6)
        for idx in range(option_count)
    ]
    return {
        "left_panel": left_panel,
        "right_panel": right_panel,
        "footer": footer,
        "header_pos": header_pos,
        "option_rects": option_rects,
    }


def get_character_select_layout(width: int, height: int, profile_count: int) -> dict[str, object]:
    content_top = 164
    card_height = 214
    gap = 22
    usable_width = width - 140
    count = max(1, profile_count)
    card_width = max(170, min(220, (usable_width - gap * (count - 1)) // count))
    total_width = card_width * count + gap * (count - 1)
    start_x = width // 2 - total_width // 2
    cards = [
        pygame.Rect(start_x + idx * (card_width + gap), content_top, card_width, card_height)
        for idx in range(profile_count)
    ]
    detail = pygame.Rect(74, content_top + card_height + 18, width - 148, 96)
    footer = pygame.Rect(74, height - 72, width - 148, 36)
    back_button = pygame.Rect(74, height - 118, 164, 34)
    deploy_button = pygame.Rect(width - 238, height - 118, 164, 34)
    return {
        "cards": cards,
        "detail": detail,
        "footer": footer,
        "back_button": back_button,
        "deploy_button": deploy_button,
    }


def _draw_panel(screen: pygame.Surface, rect: pygame.Rect) -> None:
    pygame.draw.rect(screen, (28, 20, 18), rect)
    pygame.draw.rect(screen, (70, 50, 45), rect, 3)
    inner = rect.inflate(-6, -6)
    pygame.draw.rect(screen, (20, 14, 12), inner)


def _draw_label(
    screen: pygame.Surface,
    font: pygame.font.Font,
    text: str,
    x: int,
    y: int,
    color: tuple[int, int, int],
) -> None:
    shadow = font.render(text, True, (5, 5, 5))
    screen.blit(shadow, (x + 1, y + 1))
    surface = font.render(text, True, color)
    screen.blit(surface, (x, y))


def _draw_bar(
    screen: pygame.Surface,
    rect: pygame.Rect,
    value: int,
    max_value: int,
    fill: tuple[int, int, int],
) -> None:
    pygame.draw.rect(screen, (10, 10, 10), rect)
    pygame.draw.rect(screen, (70, 70, 70), rect, 2)
    if max_value <= 0:
        return
    ratio = max(0.0, min(1.0, value / max_value))
    fill_rect = rect.inflate(-4, -4)
    fill_rect.width = int(fill_rect.width * ratio)
    pygame.draw.rect(screen, fill, fill_rect)


class HudFaceController:
    def __init__(self) -> None:
        self.state = "idle"
        self._blink_cooldown = self._next_blink_delay()
        self._blink_timer = 0.0
        self._pain_timer = 0.0
        self._pain_state = "idle"

    def reset(self) -> None:
        self.state = "idle"
        self._blink_cooldown = self._next_blink_delay()
        self._blink_timer = 0.0
        self._pain_timer = 0.0
        self._pain_state = "idle"

    def update(self, dt: float, health: int, max_health: int, damage_taken: int) -> str:
        if health <= 0:
            self.state = "dead"
            return self.state

        if damage_taken >= 26 or (damage_taken >= 12 and health <= max(30, int(max_health * 0.4))):
            self._pain_state = "pain_heavy"
            self._pain_timer = 0.46
        elif damage_taken > 0:
            self._pain_state = "pain_light"
            self._pain_timer = 0.28

        self._pain_timer = max(0.0, self._pain_timer - dt)

        if self._blink_timer > 0.0:
            self._blink_timer = max(0.0, self._blink_timer - dt)
        else:
            self._blink_cooldown -= dt
            if self._blink_cooldown <= 0.0 and self._pain_timer <= 0.0:
                self._blink_timer = 0.09
                self._blink_cooldown = self._next_blink_delay()

        critical_threshold = max(18, int(max_health * 0.28))
        if self._pain_timer > 0.0:
            self.state = self._pain_state
        elif health <= critical_threshold:
            self.state = "critical"
        elif self._blink_timer > 0.0:
            self.state = "blink"
        else:
            self.state = "idle"
        return self.state

    @staticmethod
    def _next_blink_delay() -> float:
        return random.uniform(2.4, 5.6)


def draw_hud(
    screen: pygame.Surface,
    font: pygame.font.Font,
    health: int,
    armor: int,
    bullets: int,
    shells: int,
    cells: int,
    weapon_name: str,
    face_state: str | None = None,
    focus_ratio: float | None = None,
    focus_active: bool = False,
) -> None:
    width = screen.get_width()
    height = screen.get_height()
    panel_rect = pygame.Rect(0, height - HUD_HEIGHT, width, HUD_HEIGHT)
    _draw_panel(screen, panel_rect)

    # Health / Armor (left)
    _draw_label(screen, font, "HEALTH", 16, height - HUD_HEIGHT + 8, (210, 50, 50))
    _draw_bar(screen, pygame.Rect(16, height - HUD_HEIGHT + 28, 200, 16), health, 100, (180, 40, 40))
    _draw_label(screen, font, f"{health:03d}", 224, height - HUD_HEIGHT + 24, (220, 220, 220))

    _draw_label(screen, font, "ARMOR", 16, height - HUD_HEIGHT + 50, (50, 120, 210))
    _draw_bar(screen, pygame.Rect(16, height - HUD_HEIGHT + 70, 200, 16), armor, 100, (40, 90, 180))
    _draw_label(screen, font, f"{armor:03d}", 224, height - HUD_HEIGHT + 66, (220, 220, 220))

    _draw_focus_panel(screen, font, focus_ratio, focus_active)
    _draw_player_face(screen, font, face_state)

    # Ammo (right) for current weapon
    if weapon_name == "SHOTGUN":
        ammo_label = "SHELLS"
        ammo_value = shells
        ammo_color = (230, 160, 90)
    elif weapon_name == "PLASMA":
        ammo_label = "CELLS"
        ammo_value = cells
        ammo_color = (140, 210, 255)
    else:
        ammo_label = "BULLETS"
        ammo_value = bullets
        ammo_color = (230, 200, 120)

    ammo_box = pygame.Rect(width - 220, height - HUD_HEIGHT + 16, 200, 58)
    pygame.draw.rect(screen, (35, 28, 24), ammo_box)
    pygame.draw.rect(screen, (90, 70, 55), ammo_box, 2)
    _draw_label(screen, font, ammo_label, ammo_box.x + 12, ammo_box.y + 6, ammo_color)
    _draw_label(screen, font, f"{ammo_value:03d}", ammo_box.x + 12, ammo_box.y + 28, (235, 225, 210))

    # Weapon name (center-right)
    weapon_box = pygame.Rect(width - 220, height - HUD_HEIGHT + 74, 200, 14)
    pygame.draw.rect(screen, (32, 26, 22), weapon_box)
    pygame.draw.rect(screen, (90, 70, 55), weapon_box, 1)
    _draw_label(screen, font, weapon_name, weapon_box.x + 6, weapon_box.y - 2, (230, 200, 120))


def _draw_focus_panel(
    screen: pygame.Surface,
    font: pygame.font.Font,
    ratio: float | None,
    active: bool,
) -> None:
    if ratio is None:
        return

    width = screen.get_width()
    height = screen.get_height()
    panel = pygame.Rect(width // 2 - 116, height - HUD_HEIGHT + 8, 232, 18)
    fill_ratio = max(0.0, min(1.0, ratio))
    if active:
        accent = (96, 196, 255)
        accent_dark = (26, 88, 130)
        state_text = "SLOW"
    elif fill_ratio < 0.2:
        accent = (205, 118, 76)
        accent_dark = (110, 52, 34)
        state_text = "LOW"
    else:
        accent = (122, 164, 208)
        accent_dark = (56, 76, 102)
        state_text = "READY"

    pygame.draw.rect(screen, (12, 10, 12), panel, border_radius=3)
    pygame.draw.rect(screen, (70, 54, 42), panel, 2, border_radius=3)
    pygame.draw.line(screen, (128, 98, 72), (panel.x + 4, panel.y + 2), (panel.right - 4, panel.y + 2), 1)
    for bolt_x in (panel.x + 8, panel.right - 9):
        pygame.draw.rect(screen, (82, 62, 46), pygame.Rect(bolt_x, panel.y + 6, 3, 6))

    _draw_label(screen, font, "FOCUS", panel.x + 10, panel.y - 1, (222, 192, 120))
    _draw_label(screen, font, state_text, panel.right - 58, panel.y - 1, accent)

    bar = pygame.Rect(panel.x + 60, panel.y + 5, 104, 8)
    pygame.draw.rect(screen, (8, 8, 10), bar)
    pygame.draw.rect(screen, (48, 40, 38), bar, 1)
    fill = bar.inflate(-2, -2)
    fill.width = int(fill.width * fill_ratio)
    if fill.width > 0:
        pygame.draw.rect(screen, accent_dark, fill, border_radius=2)
        bright = fill.copy()
        bright.height = max(2, bright.height // 2)
        pygame.draw.rect(screen, accent, bright, border_radius=2)

    glass_x = panel.x + 36
    glass_y = panel.y + 4
    glass = pygame.Surface((18, 10), pygame.SRCALPHA)
    pygame.draw.rect(glass, (150, 120, 74), pygame.Rect(2, 0, 14, 2), border_radius=1)
    pygame.draw.rect(glass, (150, 120, 74), pygame.Rect(2, 8, 14, 2), border_radius=1)
    pygame.draw.line(glass, (160, 132, 80), (4, 2), (6, 8), 1)
    pygame.draw.line(glass, (160, 132, 80), (14, 2), (12, 8), 1)
    pygame.draw.polygon(glass, (220, 196, 118), [(5, 2), (13, 2), (10, 5), (8, 5)])
    pygame.draw.polygon(glass, (194, 156, 84), [(8, 6), (10, 6), (13, 8), (5, 8)])
    screen.blit(glass, (glass_x, glass_y))


def draw_crosshair(screen: pygame.Surface) -> None:
    cx = screen.get_width() // 2
    cy = screen.get_height() // 2
    color = (240, 240, 240)
    pygame.draw.line(screen, color, (cx - 6, cy), (cx + 6, cy), 1)
    pygame.draw.line(screen, color, (cx, cy - 6), (cx, cy + 6), 1)


def draw_message(screen: pygame.Surface, font: pygame.font.Font, text: str) -> None:
    width = screen.get_width()
    height = screen.get_height()
    msg_surface = font.render(text, True, (240, 220, 80))
    padding = 6
    box = pygame.Rect(12, height - HUD_HEIGHT - 30, msg_surface.get_width() + padding * 2, 22)
    pygame.draw.rect(screen, (10, 10, 10), box)
    pygame.draw.rect(screen, (90, 70, 40), box, 2)
    screen.blit(msg_surface, (box.x + padding, box.y + 2))


def draw_debug_overlay(
    screen: pygame.Surface,
    font: pygame.font.Font,
    lines: list[str],
) -> None:
    if not lines:
        return
    width = max(font.size(line)[0] for line in lines) + 16
    height = len(lines) * 18 + 12
    box = pygame.Rect(10, 10, width, height)
    panel = pygame.Surface((box.width, box.height), pygame.SRCALPHA)
    panel.fill((8, 10, 12, 180))
    pygame.draw.rect(panel, (88, 110, 128, 220), panel.get_rect(), 1)
    screen.blit(panel, box.topleft)
    y = box.y + 6
    for line in lines:
        text = font.render(line, True, (190, 214, 228))
        screen.blit(text, (box.x + 8, y))
        y += 18


def draw_bullet_time_status(
    screen: pygame.Surface,
    font: pygame.font.Font,
    ratio: float,
    active: bool,
) -> None:
    width = screen.get_width()
    height = screen.get_height()
    box = pygame.Rect(width // 2 - 102, height - HUD_HEIGHT - 30, 204, 22)
    fill_ratio = max(0.0, min(1.0, ratio))

    if active:
        accent = (110, 190, 255)
        state_text = "SLOW"
    elif fill_ratio < 0.2:
        accent = (210, 120, 80)
        state_text = "LOW"
    else:
        accent = (110, 160, 210)
        state_text = "READY"

    pygame.draw.rect(screen, (10, 12, 16), box)
    pygame.draw.rect(screen, (52, 72, 92), box, 2)
    _draw_label(screen, font, "FOCUS", box.x + 8, box.y + 1, accent)
    _draw_label(screen, font, state_text, box.right - 58, box.y + 1, accent)

    bar = pygame.Rect(box.x + 62, box.y + 6, 84, 10)
    pygame.draw.rect(screen, (8, 8, 10), bar)
    pygame.draw.rect(screen, (50, 56, 66), bar, 1)
    fill = bar.inflate(-2, -2)
    fill.width = int(fill.width * fill_ratio)
    if fill.width > 0:
        pygame.draw.rect(screen, accent, fill)


def draw_bullet_time_overlay(screen: pygame.Surface, strength: float) -> None:
    if strength <= 0.01:
        return

    width = screen.get_width()
    height = screen.get_height()
    overlay = pygame.Surface((width, height), pygame.SRCALPHA)
    edge_alpha = int(48 * max(0.0, min(1.0, strength)))
    glow_alpha = int(30 * max(0.0, min(1.0, strength)))

    pygame.draw.rect(overlay, (80, 170, 255, edge_alpha), overlay.get_rect(), 6)
    pygame.draw.rect(overlay, (24, 50, 80, glow_alpha), pygame.Rect(0, 0, width, 34))
    pygame.draw.rect(overlay, (18, 38, 64, glow_alpha), pygame.Rect(0, 0, 26, height))
    pygame.draw.rect(overlay, (18, 38, 64, glow_alpha), pygame.Rect(width - 26, 0, 26, height))
    screen.blit(overlay, (0, 0))


def draw_hit_marker(screen: pygame.Surface, timer: float) -> None:
    if timer <= 0.0:
        return
    alpha = int(255 * min(1.0, timer / 0.1))
    overlay = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
    cx = screen.get_width() // 2
    cy = screen.get_height() // 2
    color = (255, 80, 80, alpha)
    pygame.draw.line(overlay, color, (cx - 8, cy - 8), (cx - 2, cy - 2), 2)
    pygame.draw.line(overlay, color, (cx + 8, cy - 8), (cx + 2, cy - 2), 2)
    pygame.draw.line(overlay, color, (cx - 8, cy + 8), (cx - 2, cy + 2), 2)
    pygame.draw.line(overlay, color, (cx + 8, cy + 8), (cx + 2, cy + 2), 2)
    screen.blit(overlay, (0, 0))


def _draw_player_face(screen: pygame.Surface, font: pygame.font.Font, face_state: str | None) -> None:
    if not face_state:
        return
    face = _get_player_face(face_state)
    if face is None:
        return

    width = screen.get_width()
    height = screen.get_height()
    box_w, box_h = HUD_FACE_BOX_SIZE
    box_x = width // 2 - box_w // 2 + HUD_FACE_OFFSET[0]
    box_y = height - HUD_HEIGHT + HUD_FACE_OFFSET[1]
    frame_rect = pygame.Rect(box_x, box_y, box_w, box_h)

    frame_main, frame_edge, frame_glow = _face_frame_colors(face_state)
    pygame.draw.rect(screen, (18, 12, 10), frame_rect)
    pygame.draw.rect(screen, frame_edge, frame_rect, 2)
    top_trim = pygame.Rect(frame_rect.x + 4, frame_rect.y + 4, frame_rect.width - 8, 6)
    bot_trim = pygame.Rect(frame_rect.x + 4, frame_rect.bottom - 10, frame_rect.width - 8, 6)
    pygame.draw.rect(screen, frame_main, top_trim)
    pygame.draw.rect(screen, frame_main, bot_trim)
    pygame.draw.line(screen, frame_glow, (top_trim.x + 6, top_trim.y + 1), (top_trim.right - 6, top_trim.y + 1), 1)
    pygame.draw.line(screen, frame_glow, (bot_trim.x + 8, bot_trim.y + 1), (bot_trim.right - 8, bot_trim.y + 1), 1)

    side_w = 8
    left_col = pygame.Rect(frame_rect.x + 4, frame_rect.y + 10, side_w, frame_rect.height - 20)
    right_col = pygame.Rect(frame_rect.right - 12, frame_rect.y + 10, side_w, frame_rect.height - 20)
    pygame.draw.rect(screen, frame_main, left_col)
    pygame.draw.rect(screen, frame_main, right_col)
    for rail in (left_col, right_col):
        pygame.draw.line(screen, frame_glow, (rail.x + 1, rail.y + 4), (rail.x + 1, rail.bottom - 4), 1)
        for notch_y in range(rail.y + 8, rail.bottom - 4, 10):
            pygame.draw.line(screen, (30, 20, 18), (rail.x + 2, notch_y), (rail.right - 2, notch_y), 1)

    inner = frame_rect.inflate(-20, -18)
    pygame.draw.rect(screen, (7, 7, 8), inner)
    pygame.draw.rect(screen, (44, 34, 28), inner, 1)

    plate = pygame.Rect(frame_rect.centerx - 16, frame_rect.bottom - 9, 32, 5)
    pygame.draw.rect(screen, frame_main, plate)
    pygame.draw.line(screen, frame_glow, (plate.x + 4, plate.y + 1), (plate.right - 4, plate.y + 1), 1)

    scaled = _fit_surface(face, (HUD_FACE_SIZE, HUD_FACE_SIZE))
    if scaled is None:
        return
    fx = inner.centerx - scaled.get_width() // 2
    fy = inner.centery - scaled.get_height() // 2
    shadow = scaled.copy()
    shadow.fill((0, 0, 0, 110), special_flags=pygame.BLEND_RGBA_MULT)
    screen.blit(shadow, (fx + 3, fy + 3))
    screen.blit(scaled, (fx, fy))

    vignette = pygame.Surface((inner.width, inner.height), pygame.SRCALPHA)
    pygame.draw.rect(vignette, (0, 0, 0, 0), vignette.get_rect())
    pygame.draw.rect(vignette, (0, 0, 0, 28), vignette.get_rect(), 8)
    screen.blit(vignette, inner.topleft)


def _face_frame_colors(face_state: str) -> tuple[tuple[int, int, int], tuple[int, int, int], tuple[int, int, int]]:
    if face_state == "dead":
        return (58, 48, 48), (122, 112, 112), (156, 138, 138)
    if face_state == "critical":
        return (90, 28, 24), (154, 66, 56), (206, 108, 88)
    if face_state == "pain_heavy":
        return (96, 36, 28), (162, 80, 62), (214, 132, 92)
    if face_state == "pain_light":
        return (86, 52, 34), (148, 102, 68), (196, 154, 102)
    return (72, 56, 38), (126, 98, 70), (184, 154, 112)


def _get_player_face(face_state: str) -> pygame.Surface | None:
    global _PLAYER_FACE_CACHE
    if _PLAYER_FACE_CACHE is None:
        _PLAYER_FACE_CACHE = _build_player_face_cache()
    return _PLAYER_FACE_CACHE.get(face_state) or _PLAYER_FACE_CACHE.get("idle")


def _get_menu_character_portrait(profile: dict) -> pygame.Surface | None:
    accent = tuple(profile.get("accent", (214, 112, 86)))
    key = f"{profile.get('name', 'RAVEN')}:{accent}"
    cached = _MENU_CHARACTER_CACHE.get(key)
    if cached is not None:
        return cached
    base = _get_player_face("idle")
    if base is None:
        _MENU_CHARACTER_CACHE[key] = None
        return None
    portrait = _derive_tinted_face(base, accent, 0.10)
    shade = pygame.Surface(portrait.get_size(), pygame.SRCALPHA)
    shade.fill((12, 12, 16, 36))
    portrait.blit(shade, (0, 0), special_flags=pygame.BLEND_RGBA_SUB)
    _MENU_CHARACTER_CACHE[key] = portrait
    return portrait


def _build_player_face_cache() -> dict[str, pygame.Surface | None]:
    root = Path(__file__).resolve().parent.parent / "assets"
    ui_root = root / "ui" / "player_face"
    player_root = root / "Player"

    expected = {
        "idle": ui_root / "face_idle.png",
        "blink": ui_root / "face_blink.png",
        "pain_light": ui_root / "face_pain_light.png",
        "pain_heavy": ui_root / "face_pain_heavy.png",
        "critical": ui_root / "face_critical.png",
        "dead": ui_root / "face_dead.png",
    }
    cache: dict[str, pygame.Surface | None] = {state: _load_face_surface(path) for state, path in expected.items()}

    idle_base = cache["idle"] or _load_face_surface(player_root / "Gena1.png", black_key=True)
    injured_base = cache["pain_light"] or _load_face_surface(player_root / "Gena2.png", black_key=True)
    critical_base = cache["critical"] or _load_face_surface(player_root / "Gena3.png", black_key=True)

    if cache["idle"] is None:
        cache["idle"] = idle_base
    if cache["blink"] is None and idle_base is not None:
        cache["blink"] = _derive_blink_face(idle_base)
    if cache["pain_light"] is None:
        cache["pain_light"] = injured_base or idle_base
    if cache["pain_heavy"] is None:
        source = injured_base or idle_base
        cache["pain_heavy"] = _derive_tinted_face(source, (110, 25, 25), 0.18) if source is not None else None
    if cache["critical"] is None:
        source = critical_base or injured_base or idle_base
        cache["critical"] = _derive_tinted_face(source, (70, 15, 15), 0.22) if source is not None else None
    if cache["dead"] is None:
        source = injured_base or critical_base or idle_base
        cache["dead"] = _derive_dead_face(source) if source is not None else None
    return cache


def _load_face_surface(path: Path, black_key: bool = False) -> pygame.Surface | None:
    if not path.exists():
        return None
    try:
        surf = pygame.image.load(str(path)).convert_alpha()
    except Exception:
        return None
    if black_key:
        surf = surf.copy()
        surf.set_colorkey((0, 0, 0))
    return surf


def _fit_surface(surf: pygame.Surface, size: tuple[int, int]) -> pygame.Surface | None:
    width, height = surf.get_size()
    if width <= 0 or height <= 0:
        return None
    max_w, max_h = size
    scale = min(max_w / width, max_h / height)
    out_w = max(1, int(width * scale))
    out_h = max(1, int(height * scale))
    return pygame.transform.smoothscale(surf, (out_w, out_h))


def _derive_blink_face(base: pygame.Surface) -> pygame.Surface:
    surf = base.copy()
    w, h = surf.get_size()
    lid_color = (54, 34, 34, 180)
    overlay = pygame.Surface((w, h), pygame.SRCALPHA)
    left_eye = pygame.Rect(int(w * 0.33), int(h * 0.42), int(w * 0.11), max(2, int(h * 0.015)))
    right_eye = pygame.Rect(int(w * 0.57), int(h * 0.42), int(w * 0.11), max(2, int(h * 0.015)))
    pygame.draw.rect(overlay, lid_color, left_eye, border_radius=2)
    pygame.draw.rect(overlay, lid_color, right_eye, border_radius=2)
    pygame.draw.line(overlay, (180, 130, 110, 180), left_eye.topleft, left_eye.topright, 1)
    pygame.draw.line(overlay, (180, 130, 110, 180), right_eye.topleft, right_eye.topright, 1)
    surf.blit(overlay, (0, 0))
    return surf


def _derive_tinted_face(base: pygame.Surface, color: tuple[int, int, int], strength: float) -> pygame.Surface:
    surf = base.copy()
    overlay = pygame.Surface(surf.get_size(), pygame.SRCALPHA)
    overlay.fill((*color, int(255 * max(0.0, min(1.0, strength)))))
    surf.blit(overlay, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)
    shade = pygame.Surface(surf.get_size(), pygame.SRCALPHA)
    shade.fill((30, 20, 20, 42))
    surf.blit(shade, (0, 0), special_flags=pygame.BLEND_RGBA_SUB)
    return surf


def _derive_dead_face(base: pygame.Surface) -> pygame.Surface:
    surf = base.copy()
    surf.fill((120, 120, 120, 255), special_flags=pygame.BLEND_RGBA_MULT)
    overlay = pygame.Surface(surf.get_size(), pygame.SRCALPHA)
    overlay.fill((30, 12, 12, 70))
    surf.blit(overlay, (0, 0), special_flags=pygame.BLEND_RGBA_SUB)
    return surf


def _draw_fog_overlay(screen: pygame.Surface) -> None:
    try:
        from . import raycast

        overlay = raycast.get_fog_overlay()
        if overlay is not None:
            screen.blit(overlay, (0, 0))
    except Exception:
        pass


def draw_weapon_view(
    screen: pygame.Surface,
    weapon_view,
    weapon_sprite_sets,
) -> None:
    _draw_fog_overlay(screen)
    if weapon_view is None:
        return

    sprite_set = weapon_sprite_sets.get(weapon_view.weapon_name)
    if sprite_set is None:
        return

    config = sprite_set.config
    frame = _weapon_frame_for_view(sprite_set, weapon_view)
    if frame is None:
        return

    w, h = frame.get_size()
    scale = config.base_scale + max(0.0, -weapon_view.recoil_y) * 0.0025
    draw_w = max(1, int(w * scale))
    draw_h = max(1, int(h * scale))
    frame = pygame.transform.scale(frame, (draw_w, draw_h))

    x = int(screen.get_width() / 2 - draw_w / 2 + config.anchor_offset[0] + weapon_view.bob_x + weapon_view.sway_x)
    base_y = screen.get_height() - HUD_HEIGHT - draw_h + config.anchor_offset[1] + WEAPON_VIEW_Y_OFFSET
    y = int(base_y + weapon_view.bob_y + weapon_view.sway_y + weapon_view.recoil_y + weapon_view.transition_y)

    shadow = frame.copy()
    shadow.fill((0, 0, 0, 150), special_flags=pygame.BLEND_RGBA_MULT)
    screen.blit(shadow, (x + 8, y + 10))
    screen.blit(frame, (x, y))
    _draw_weapon_glow(screen, sprite_set, weapon_view, x, y, draw_w, draw_h)

    if weapon_view.flash_ratio > 0.0 and sprite_set.frames.get("flash"):
        flash = sprite_set.frames["flash"][0]
        fw, fh = flash.get_size()
        flash_scale = scale * config.flash_scale * (0.9 + weapon_view.flash_ratio * 0.15)
        flash = pygame.transform.scale(flash, (max(1, int(fw * flash_scale)), max(1, int(fh * flash_scale))))
        flash.set_alpha(int(255 * weapon_view.flash_ratio))
        flash_x = x + int(draw_w * config.muzzle_anchor[0]) - flash.get_width() // 2
        flash_y = y + int(draw_h * config.muzzle_anchor[1]) - flash.get_height() // 2
        screen.blit(flash, (flash_x, flash_y))


def _draw_weapon_glow(screen: pygame.Surface, sprite_set, weapon_view, x: int, y: int, draw_w: int, draw_h: int) -> None:
    glow_frames = sprite_set.frames.get("glow_mask") or []
    if not glow_frames:
        return
    config = sprite_set.config
    if config.glow_strength <= 0.0:
        return

    glow = glow_frames[0]
    glow = pygame.transform.scale(glow, (draw_w, draw_h))
    pulse = 0.72 + 0.28 * math.sin(weapon_view.anim_time * config.glow_pulse_speed)
    alpha = config.glow_strength * pulse
    if weapon_view.state == "fire":
        alpha = min(1.0, alpha + 0.28)
    elif weapon_view.state in {"switch_in", "switch_out"}:
        alpha *= 0.8
    glow.set_alpha(int(255 * max(0.0, min(1.0, alpha))))
    screen.blit(glow, (x, y), special_flags=pygame.BLEND_RGBA_ADD)


def _weapon_frame_for_view(sprite_set, weapon_view) -> pygame.Surface | None:
    frames = sprite_set.frames.get(weapon_view.state) or sprite_set.frames.get("idle") or []
    if not frames:
        return None

    config = sprite_set.config
    if weapon_view.state == "fire":
        index = min(len(frames) - 1, int(weapon_view.state_elapsed * config.fire_anim_speed))
        return frames[index]
    if weapon_view.state in {"switch_in", "switch_out", "pump"}:
        if weapon_view.state == "pump":
            duration = max(0.001, config.pump_duration)
        else:
            duration = max(0.001, config.switch_duration)
        progress = max(0.0, min(1.0, weapon_view.state_elapsed / duration))
        index = min(len(frames) - 1, int(progress * len(frames)))
        return frames[index]

    if len(frames) == 1:
        return frames[0]
    index = int(weapon_view.anim_time * max(0.1, config.idle_anim_speed)) % len(frames)
    return frames[index]


def draw_weapon(
    screen: pygame.Surface,
    weapon_name: str,
    weapon_textures: dict[str, pygame.Surface],
    bob_phase: float,
    bob_strength: float,
    recoil: float,
    flash_timer: float,
) -> None:
    _draw_fog_overlay(screen)

    weapon = weapon_textures.get(weapon_name)
    if weapon is None:
        return

    w, h = weapon.get_size()
    scale = 1.75
    weapon = pygame.transform.scale(weapon, (int(w * scale), int(h * scale)))
    w, h = weapon.get_size()
    bob_x = math.sin(bob_phase) * 6 * bob_strength
    bob_y = abs(math.cos(bob_phase)) * 6 * bob_strength
    recoil_y = -recoil * 10

    x = int(screen.get_width() / 2 - w / 2 + bob_x)
    base_y = screen.get_height() - HUD_HEIGHT - h + 40 + WEAPON_VIEW_Y_OFFSET
    y = int(base_y + bob_y + recoil_y)
    shadow = weapon.copy()
    shadow.fill((0, 0, 0, 160), special_flags=pygame.BLEND_RGBA_MULT)
    screen.blit(shadow, (x + 6, y + 8))
    screen.blit(weapon, (x, y))

    if flash_timer > 0.0:
        flash = weapon_textures.get("FLASH")
        if flash:
            fw, fh = flash.get_size()
            flash = pygame.transform.scale(flash, (int(fw * scale), int(fh * scale)))
            fw, fh = flash.get_size()
            fx = int(screen.get_width() / 2 - fw / 2 + bob_x + 40)
            fy = int(y - fh / 2 + 10)
            screen.blit(flash, (fx, fy))


def draw_menu(
    screen: pygame.Surface,
    title_font: pygame.font.Font,
    text_font: pygame.font.Font,
    blink: float,
    menu_data: dict | None = None,
) -> None:
    width = screen.get_width()
    _draw_menu_background(screen)
    _draw_logo(screen, title_font, text_font)
    data = menu_data or {}
    options = data.get("options") or [{"id": "new_game", "label": "NEW GAME"}]
    selected_index = max(0, min(len(options) - 1, int(data.get("selected_index", 0))))
    selected_option = options[selected_index]
    selected_id = str(selected_option.get("id", "new_game"))
    selected_character = data.get("selected_character") or {
        "name": "RAVEN",
        "role": "UAC RANGER",
        "summary": "Balanced field operative for first deployment into the breach.",
        "accent": (214, 112, 86),
    }
    save_available = bool(data.get("save_available", False))
    fullscreen = bool(data.get("fullscreen", False))
    notice = str(data.get("notice", ""))
    layout = get_menu_layout(width, screen.get_height(), len(options))
    left_panel = layout["left_panel"]
    column = pygame.Rect(left_panel.x, left_panel.y - 10, left_panel.width, left_panel.height + 26)

    text_shadow = pygame.Surface((column.width + 24, column.height + 28), pygame.SRCALPHA)
    pygame.draw.rect(text_shadow, (0, 0, 0, 54), text_shadow.get_rect(), border_radius=24)
    inner_shadow = pygame.Surface((column.width - 48, column.height - 60), pygame.SRCALPHA)
    pygame.draw.rect(inner_shadow, (0, 0, 0, 34), inner_shadow.get_rect(), border_radius=18)
    text_shadow.blit(inner_shadow, (36, 34))
    screen.blit(text_shadow, (column.x - 12, column.y - 10))

    header = text_font.render("MAIN MENU", True, (236, 186, 132))
    screen.blit(header, (column.centerx - header.get_width() // 2, column.y + 12))

    operative_line = f"{selected_character['name']} // {selected_character['role']}"
    operative_surface = text_font.render(operative_line, True, tuple(selected_character.get("accent", (214, 112, 86))))
    screen.blit(operative_surface, (column.centerx - operative_surface.get_width() // 2, column.y + 34))

    top_sep_y = column.y + 60
    pygame.draw.line(screen, (110, 70, 52), (column.x + 48, top_sep_y), (column.right - 48, top_sep_y), 1)

    for idx, option in enumerate(options):
        item_id = str(option.get("id", "item"))
        label = str(option.get("label", item_id.upper()))
        suffix = ""
        disabled = False
        if item_id == "operative":
            suffix = f"  {selected_character['name']}"
        elif item_id == "fullscreen":
            suffix = "  ON" if fullscreen else "  OFF"
        elif item_id == "load_game" and not save_available:
            suffix = "  EMPTY"
            disabled = True

        row = layout["option_rects"][idx]
        row = pygame.Rect(row.x, row.y + 18, row.width, row.height)
        is_selected = idx == selected_index
        if is_selected:
            pulse = 0.68 + 0.32 * math.sin(blink * 5.2)
            glow = pygame.Surface((row.width + 36, row.height + 20), pygame.SRCALPHA)
            accent = tuple(selected_character.get("accent", (214, 112, 86)))
            pygame.draw.rect(glow, (*accent, int(34 * pulse)), glow.get_rect(), border_radius=18)
            core = pygame.Surface((row.width + 10, row.height + 4), pygame.SRCALPHA)
            pygame.draw.rect(core, (*accent, int(52 * pulse)), core.get_rect(), border_radius=10)
            glow.blit(core, (13, 8))
            screen.blit(glow, (row.x - 18, row.y - 10))
            pygame.draw.line(screen, accent, (row.x + 24, row.centery), (row.x + 48, row.centery), 2)
            pygame.draw.line(screen, accent, (row.right - 48, row.centery), (row.right - 24, row.centery), 2)
        else:
            shadow_row = pygame.Surface((row.width, row.height), pygame.SRCALPHA)
            pygame.draw.rect(shadow_row, (0, 0, 0, 18), shadow_row.get_rect(), border_radius=8)
            screen.blit(shadow_row, row.topleft)

        label_color = (236, 212, 182)
        suffix_color = (224, 180, 120)
        if disabled:
            label_color = (120, 104, 98)
            suffix_color = (108, 96, 92)
        elif is_selected:
            label_color = (255, 220, 186)
            suffix_color = tuple(selected_character.get("accent", (214, 112, 86)))
        label_surface = text_font.render(label, True, label_color)
        screen.blit(label_surface, (row.centerx - label_surface.get_width() // 2, row.y + 6))
        if suffix:
            suffix_surface = text_font.render(suffix, True, suffix_color)
            screen.blit(suffix_surface, (row.right - suffix_surface.get_width() - 12, row.y + 6))

    if notice:
        note_surface = text_font.render(notice, True, (250, 184, 100))
        note_rect = note_surface.get_rect(center=(width // 2, column.bottom + 34))
        note_box = note_rect.inflate(20, 10)
        _draw_menu_glass(screen, note_box, (16, 10, 8, 88), (140, 94, 54, 148))
        screen.blit(note_surface, note_rect)


def draw_character_select(
    screen: pygame.Surface,
    title_font: pygame.font.Font,
    text_font: pygame.font.Font,
    blink: float,
    menu_data: dict | None = None,
) -> None:
    width = screen.get_width()
    _draw_menu_background(screen)
    _draw_logo(screen, title_font, text_font)

    data = menu_data or {}
    profiles = list(data.get("profiles") or [])
    selected_index = max(0, min(len(profiles) - 1, int(data.get("selected_index", 0)))) if profiles else 0
    selected_profile = profiles[selected_index] if profiles else {
        "name": "RAVEN",
        "role": "UAC RANGER",
        "summary": "Balanced field operative for first deployment into the breach.",
        "accent": (214, 112, 86),
    }
    notice = str(data.get("notice", ""))
    layout = get_character_select_layout(width, screen.get_height(), len(profiles))

    title = text_font.render("OPERATIVE SELECT", True, (236, 186, 132))
    screen.blit(title, (74, 136))

    for idx, rect in enumerate(layout["cards"]):
        _draw_character_card(screen, text_font, rect, profiles[idx], idx == selected_index, blink)

    detail = layout["detail"]
    pygame.draw.rect(screen, (16, 10, 10), detail)
    pygame.draw.rect(screen, (92, 56, 40), detail, 2)
    accent = tuple(selected_profile.get("accent", (214, 112, 86)))
    _draw_label(screen, text_font, str(selected_profile.get("name", "RAVEN")), detail.x + 16, detail.y + 10, (242, 214, 184))
    _draw_label(screen, text_font, str(selected_profile.get("role", "UAC RANGER")), detail.x + 16, detail.y + 32, accent)
    for line_index, line in enumerate(_wrap_menu_text(str(selected_profile.get("summary", "")), 72)):
        _draw_label(screen, text_font, line, detail.x + 16, detail.y + 56 + line_index * 18, (220, 202, 182))

    back_rect = layout["back_button"]
    deploy_rect = layout["deploy_button"]
    _draw_menu_button(screen, text_font, back_rect, "BACK", (138, 102, 82), False)
    pulse = 0.82 + 0.18 * math.sin(blink * 4.5)
    deploy_accent = tuple(max(0, min(255, int(channel * pulse))) for channel in accent)
    _draw_menu_button(screen, text_font, deploy_rect, "DEPLOY", deploy_accent, True)

    footer = layout["footer"]
    pygame.draw.rect(screen, (18, 12, 10), footer)
    pygame.draw.rect(screen, (84, 64, 46), footer, 2)
    hint_color = (255, 200, 120) if int(blink * 2) % 2 == 0 else (186, 106, 78)
    hint = text_font.render("LEFT / RIGHT OR MOUSE   ENTER DEPLOY   ESC BACK", True, hint_color)
    screen.blit(hint, (footer.x + 14, footer.y + 7))

    if notice:
        note_surface = text_font.render(notice, True, (250, 184, 100))
        note_rect = note_surface.get_rect(center=(width // 2, footer.y - 18))
        note_box = note_rect.inflate(20, 10)
        pygame.draw.rect(screen, (18, 12, 10), note_box)
        pygame.draw.rect(screen, (108, 74, 40), note_box, 2)
        screen.blit(note_surface, note_rect)


def draw_options_menu(
    screen: pygame.Surface,
    title_font: pygame.font.Font,
    text_font: pygame.font.Font,
    blink: float,
    menu_data: dict | None = None,
) -> None:
    width = screen.get_width()
    height = screen.get_height()
    _draw_menu_background(screen)
    _draw_logo(screen, title_font, text_font)

    data = menu_data or {}
    options = list(data.get("options") or [])
    selected_index = max(0, min(len(options) - 1, int(data.get("selected_index", 0)))) if options else 0
    selected_option = options[selected_index] if options else {"id": "back", "label": "BACK", "value": ""}
    notice = str(data.get("notice", ""))
    layout = get_menu_layout(width, height, len(options))
    left_panel = layout["left_panel"]
    right_panel = layout["right_panel"]
    footer = layout["footer"]

    header = text_font.render("SYSTEM OPTIONS", True, (236, 186, 132))
    screen.blit(header, layout["header_pos"])

    pygame.draw.rect(screen, (18, 8, 8), left_panel)
    pygame.draw.rect(screen, (114, 44, 34), left_panel, 2)
    pygame.draw.rect(screen, (16, 9, 10), right_panel)
    pygame.draw.rect(screen, (114, 44, 34), right_panel, 2)
    pygame.draw.rect(screen, (18, 12, 10), footer)
    pygame.draw.rect(screen, (84, 64, 46), footer, 2)

    for idx, row in enumerate(layout["option_rects"]):
        option = options[idx]
        label = str(option.get("label", "OPTION"))
        value = str(option.get("value", ""))
        is_selected = idx == selected_index
        if is_selected:
            glow = pygame.Surface((row.width, row.height), pygame.SRCALPHA)
            glow.fill((218, 116, 84, 34))
            screen.blit(glow, row.topleft)
            pygame.draw.rect(screen, (214, 112, 86), row, 2)
        else:
            pygame.draw.rect(screen, (54, 30, 26), row, 1)
        _draw_label(screen, text_font, label, row.x + 12, row.y + 6, (236, 212, 182))
        if value:
            value_color = (236, 186, 132) if is_selected else (196, 170, 144)
            value_surface = text_font.render(value, True, value_color)
            screen.blit(value_surface, (row.right - value_surface.get_width() - 12, row.y + 6))

    _draw_options_detail_panel(screen, text_font, right_panel, selected_option)

    hint_color = (255, 200, 120) if int(blink * 2) % 2 == 0 else (186, 106, 78)
    hint = text_font.render("UP/DOWN OR MOUSE   LEFT/RIGHT ADJUST   ENTER TOGGLE   ESC BACK", True, hint_color)
    screen.blit(hint, (footer.x + 16, footer.y + 10))
    sub_hint = text_font.render("DISPLAY, AUDIO AND LOOK TUNING FOR THIS SESSION", True, (188, 154, 124))
    screen.blit(sub_hint, (footer.x + 16, footer.y + 24))

    if notice:
        note_surface = text_font.render(notice, True, (250, 184, 100))
        note_rect = note_surface.get_rect(center=(width // 2, footer.y - 18))
        note_box = note_rect.inflate(20, 10)
        pygame.draw.rect(screen, (18, 12, 10), note_box)
        pygame.draw.rect(screen, (108, 74, 40), note_box, 2)
        screen.blit(note_surface, note_rect)


def _draw_character_card(
    screen: pygame.Surface,
    font: pygame.font.Font,
    rect: pygame.Rect,
    profile: dict,
    selected: bool,
    blink: float,
) -> None:
    accent = tuple(profile.get("accent", (214, 112, 86)))
    base_fill = (16, 12, 14)
    border = accent if selected else (70, 50, 44)
    pygame.draw.rect(screen, base_fill, rect)
    pygame.draw.rect(screen, border, rect, 2)

    if selected:
        pulse = 24 + int(18 * (0.5 + 0.5 * math.sin(blink * 5.0)))
        glow = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
        glow.fill((*accent, pulse))
        screen.blit(glow, rect.topleft)

    portrait_rect = pygame.Rect(rect.x + 16, rect.y + 16, rect.width - 32, rect.height - 78)
    pygame.draw.rect(screen, (12, 12, 14), portrait_rect)
    pygame.draw.rect(screen, (48, 36, 32), portrait_rect, 1)

    portrait = _get_menu_character_portrait(profile)
    if portrait is not None:
        fitted = _fit_surface(portrait, (portrait_rect.width - 18, portrait_rect.height - 18))
        if fitted is not None:
            px = portrait_rect.centerx - fitted.get_width() // 2
            py = portrait_rect.centery - fitted.get_height() // 2
            screen.blit(fitted, (px, py))

    _draw_label(screen, font, str(profile.get("name", "RAVEN")), rect.x + 14, rect.bottom - 54, (240, 216, 188))
    _draw_label(screen, font, str(profile.get("role", "UAC RANGER")), rect.x + 14, rect.bottom - 32, accent if selected else (186, 154, 126))


def _draw_menu_button(
    screen: pygame.Surface,
    font: pygame.font.Font,
    rect: pygame.Rect,
    label: str,
    accent: tuple[int, int, int],
    primary: bool,
) -> None:
    fill = (24, 16, 14) if primary else (18, 12, 10)
    pygame.draw.rect(screen, fill, rect)
    pygame.draw.rect(screen, accent, rect, 2)
    label_surface = font.render(label, True, (250, 226, 198) if primary else (220, 206, 188))
    screen.blit(label_surface, (rect.centerx - label_surface.get_width() // 2, rect.y + 6))


def _draw_options_detail_panel(
    screen: pygame.Surface,
    font: pygame.font.Font,
    rect: pygame.Rect,
    option: dict,
) -> None:
    option_id = str(option.get("id", ""))
    title = "SYSTEM"
    body_lines: list[str] = []

    if option_id == "display_mode":
        title = "DISPLAY MODE"
        body_lines = [
            "TOGGLE BETWEEN",
            "WINDOWED AND",
            "FULLSCREEN MODE.",
            "",
            "FULLSCREEN LOOKS BETTER.",
            "WINDOWED IS SAFER FOR",
            "DEBUGGING AND CAPTURE.",
        ]
    elif option_id == "music":
        title = "MUSIC"
        body_lines = [
            "ENABLES OR MUTES",
            "BACKGROUND TRACKS.",
            "",
            "WHEN ENABLED, THE",
            "CURRENT TRACK RESUMES",
            "WITHOUT RESTARTING THE GAME.",
        ]
    elif option_id == "sfx":
        title = "SFX"
        body_lines = [
            "ENABLES OR MUTES",
            "WEAPON, PICKUP AND",
            "ENEMY SOUNDS.",
            "",
            "USE THIS IF YOU NEED",
            "A QUIETER TEST SESSION.",
        ]
    elif option_id == "look_speed":
        title = "LOOK SPEED"
        body_lines = [
            "ADJUSTS MOUSE LOOK",
            "MULTIPLIER FOR THIS",
            "RUNNING SESSION.",
            "",
            "HIGHER VALUES TURN",
            "FASTER. GAMEPLAY",
            "BALANCE STAYS THE SAME.",
        ]
    else:
        title = "RETURN"
        body_lines = [
            "LEAVE OPTIONS AND",
            "GO BACK TO MAIN MENU.",
        ]

    caption = font.render(title, True, (236, 186, 132))
    screen.blit(caption, (rect.x + 18, rect.y + 14))
    y = rect.y + 56
    for line in body_lines:
        if not line:
            y += 10
            continue
        line_surface = font.render(line, True, (226, 206, 184))
        screen.blit(line_surface, (rect.x + 22, y))
        y += 20


def _draw_menu_detail_panel(
    screen: pygame.Surface,
    font: pygame.font.Font,
    rect: pygame.Rect,
    selected_id: str,
    selected_character: dict,
    save_available: bool,
    fullscreen: bool,
) -> None:
    title = "DEPLOYMENT"
    body_lines: list[str] = []
    compact = rect.height < 180

    if selected_id == "operative":
        title = "OPERATIVE PROFILE"
        if not compact:
            portrait = _get_menu_character_portrait(selected_character)
            if portrait is not None:
                portrait_rect = pygame.Rect(rect.x + 26, rect.y + 34, rect.width - 52, 138)
                pygame.draw.rect(screen, (14, 14, 16), portrait_rect)
                pygame.draw.rect(screen, tuple(selected_character.get("accent", (214, 112, 86))), portrait_rect, 2)
                fitted = _fit_surface(portrait, (portrait_rect.width - 20, portrait_rect.height - 20))
                if fitted is not None:
                    px = portrait_rect.centerx - fitted.get_width() // 2
                    py = portrait_rect.centery - fitted.get_height() // 2
                    screen.blit(fitted, (px, py))
            _draw_label(screen, font, str(selected_character.get("name", "RAVEN")), rect.x + 22, rect.y + 184, (242, 214, 184))
            role = str(selected_character.get("role", "UAC RANGER"))
            _draw_label(screen, font, role, rect.x + 22, rect.y + 206, tuple(selected_character.get("accent", (214, 112, 86))))
            body_lines = _wrap_menu_text(str(selected_character.get("summary", "")), 32)
        else:
            body_lines = [
                str(selected_character.get("name", "RAVEN")),
                str(selected_character.get("role", "UAC RANGER")),
            ]
            body_lines.extend(_wrap_menu_text(str(selected_character.get("summary", "")), 52)[:2])
        body_lines.append("ENTER TO OPEN ROSTER")
        body_lines.append("LEFT / RIGHT QUICK CYCLE")
    elif selected_id == "controls":
        title = "FIELD CONTROLS"
        body_lines = [
            "WASD        MOVE",
            "MOUSE       LOOK",
            "LMB         FIRE",
            "RMB         BULLET TIME",
            "Q / E       CYCLE WEAPON",
            "1..4        DIRECT SELECT",
            "F11         FULLSCREEN",
            "ESC         RETURN TO MENU",
        ]
    elif selected_id == "options":
        title = "SYSTEM OPTIONS"
        body_lines = [
            "OPEN A DEDICATED",
            "SETTINGS SCREEN FOR",
            "DISPLAY, AUDIO AND",
            "LOOK TUNING.",
            "",
            "SAFE TO CHANGE DURING",
            "MENU NAVIGATION.",
        ]
    elif selected_id == "load_game":
        title = "LOAD RUN"
        if save_available:
            body_lines = [
                "SAVE SLOT DETECTED",
                "LOAD SYSTEM HOOK IS NOT",
                "WIRED YET IN RUNTIME.",
                "MENU ENTRY IS READY.",
            ]
        else:
            body_lines = [
                "NO SAVE DATA FOUND.",
                "START A NEW RUN FIRST.",
                "SAVE/LOAD HOOK CAN BE",
                "CONNECTED LATER.",
            ]
    elif selected_id == "fullscreen":
        title = "DISPLAY MODE"
        body_lines = [
            f"CURRENT: {'FULLSCREEN' if fullscreen else 'WINDOWED'}",
            "",
            "PRESS ENTER, F11 OR",
            "ALT+ENTER TO TOGGLE.",
            "",
            "WINDOWED MODE IS",
            "SAFER FOR DEBUGGING.",
        ]
    elif selected_id == "exit":
        title = "TERMINATE SESSION"
        body_lines = [
            "LEAVE THE PROGRAM",
            "AND RETURN TO DESKTOP.",
            "",
            "UNSAVED PROGRESS WILL",
            "BE LOST.",
        ]
    else:
        title = "NEW CAMPAIGN"
        body_lines = [
            "L01 IS HANDCRAFTED.",
            "ALL NEXT SECTORS ARE",
            "PROCEDURALLY GENERATED",
            "AND SCALE UP IN SIZE,",
            "THREAT AND COMPLEXITY.",
            "",
            f"SELECTED OPERATIVE: {selected_character.get('name', 'RAVEN')}",
        ]

    caption = font.render(title, True, (236, 186, 132))
    screen.blit(caption, (rect.x + 18, rect.y + 14))
    y = rect.y + (238 if selected_id == "operative" and not compact else 42)
    for line in body_lines:
        if not line:
            y += 10
            continue
        color = (226, 206, 184)
        if line in {"ENTER TO OPEN ROSTER", "LEFT / RIGHT QUICK CYCLE"}:
            color = tuple(selected_character.get("accent", (214, 112, 86)))
        line_surface = font.render(line, True, color)
        screen.blit(line_surface, (rect.x + 22, y))
        y += 20


def _wrap_menu_text(text: str, max_chars: int) -> list[str]:
    words = text.split()
    if not words:
        return []
    lines: list[str] = []
    current = words[0]
    for word in words[1:]:
        candidate = f"{current} {word}"
        if len(candidate) <= max_chars:
            current = candidate
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines


def draw_loading(
    screen: pygame.Surface,
    title_font: pygame.font.Font,
    text_font: pygame.font.Font,
    level_name: str,
    tip: str,
    progress: float,
    status_text: str = "",
) -> None:
    width = screen.get_width()
    height = screen.get_height()
    screen.fill((20, 6, 6))

    for y in range(0, height, 3):
        pygame.draw.line(screen, (12, 4, 4), (0, y), (width, y))

    header = title_font.render("LOADING MAX DOOOM", True, (230, 70, 40))
    shadow = title_font.render("LOADING MAX DOOOM", True, (20, 5, 5))
    screen.blit(shadow, (width // 2 - header.get_width() // 2 + 3, height // 3 - 30 + 3))
    screen.blit(header, (width // 2 - header.get_width() // 2, height // 3 - 30))

    level = text_font.render(f"LEVEL: {level_name}", True, (240, 210, 170))
    screen.blit(level, (width // 2 - level.get_width() // 2, height // 2 - 10))

    if status_text:
        status = text_font.render(status_text, True, (255, 132, 88))
        screen.blit(status, (width // 2 - status.get_width() // 2, height // 2 + 12))

    bar_w = 420
    bar_h = 22
    bar_x = width // 2 - bar_w // 2
    bar_y = height // 2 + 48
    pygame.draw.rect(screen, (10, 8, 8), pygame.Rect(bar_x, bar_y, bar_w, bar_h))
    pygame.draw.rect(screen, (150, 40, 30), pygame.Rect(bar_x - 2, bar_y - 2, bar_w + 4, bar_h + 4), 2)
    fill_w = int((bar_w - 6) * max(0.0, min(1.0, progress)))
    pygame.draw.rect(
        screen,
        (210, 60, 30),
        pygame.Rect(bar_x + 3, bar_y + 3, fill_w, bar_h - 6),
    )
    pygame.draw.rect(
        screen,
        (255, 120, 40),
        pygame.Rect(bar_x + 3, bar_y + 3, max(0, fill_w - 8), bar_h - 6),
        1,
    )

    tip_surf = text_font.render(tip, True, (220, 190, 150))
    screen.blit(tip_surf, (width // 2 - tip_surf.get_width() // 2, bar_y + 32))


def _draw_logo(screen: pygame.Surface, title_font: pygame.font.Font, text_font: pygame.font.Font) -> None:
    global _MENU_LOGO
    if _MENU_LOGO is None:
        text = "MAX DOOOM"
        subtitle = "MAX DOOOM - HELL RUN"
        base = title_font.render(text, True, (230, 40, 30))
        outline = title_font.render(text, True, (20, 5, 5))
        glow = title_font.render(text, True, (255, 120, 60))
        sub = text_font.render(subtitle, True, (230, 160, 120))
        w = max(base.get_width(), sub.get_width()) + 24
        h = base.get_height() + sub.get_height() + 28
        logo = pygame.Surface((w, h), pygame.SRCALPHA)
        for dx in (-2, -1, 1, 2):
            for dy in (-2, -1, 1, 2):
                logo.blit(outline, (10 + dx, 10 + dy))
        logo.blit(glow, (8, 8))
        logo.blit(base, (10, 10))
        logo.blit(sub, (w // 2 - sub.get_width() // 2, base.get_height() + 10))
        _MENU_LOGO = logo

    if _MENU_LOGO is None:
        return
    width = screen.get_width()
    height = screen.get_height()
    x = width // 2 - _MENU_LOGO.get_width() // 2
    y = height // 3 - _MENU_LOGO.get_height() // 2
    screen.blit(_MENU_LOGO, (x, y))
