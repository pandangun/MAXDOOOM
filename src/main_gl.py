from __future__ import annotations

import math
import random
from pathlib import Path

import pygame

from .combat import apply_shot
from .bullet_time import BulletTimeController
from .effects import spawn_blood
from .enemy import Enemy, Octopus, Spider, SpiderBoss, Trooper
from .hud import (
    HudFaceController,
    draw_bullet_time_overlay,
    draw_character_select,
    draw_crosshair,
    draw_debug_overlay,
    draw_hit_marker,
    draw_hud,
    draw_loading,
    draw_menu,
    draw_message,
    draw_options_menu,
    draw_weapon_view,
    get_character_select_layout,
    get_menu_layout,
)
from .items import Item, within_pickup_range
from .particles import ParticleManager
from .player import Player
from .projectiles import PlasmaBall, PlayerBullet
from .raycast import compute_z_buffer
from .renderer_gl import RendererGL
from .settings import FPS, MAX_PARTICLES, PARTICLES_ENABLED, SCREEN_HEIGHT, SCREEN_WIDTH, TEXTURE_SIZE
from .settings import DEBUG_OVERLAY_DEFAULT
from .sound import init_sounds
from .sprites import Sprite
from .textures import (
    create_ceiling_texture,
    create_floor_texture,
    create_sprite_textures,
    create_weapon_sprite_sets,
    create_wall_textures,
)
from .weapons import FirstPersonWeaponView, WeaponSystem
from .world import LEVELS, World, build_campaign_level, describe_campaign_level


def main() -> None:
    pygame.init()
    fullscreen = False

    try:
        pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MAJOR_VERSION, 3)
        pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MINOR_VERSION, 3)
        pygame.display.gl_set_attribute(
            pygame.GL_CONTEXT_PROFILE_MASK,
            pygame.GL_CONTEXT_PROFILE_CORE,
        )
    except Exception:
        pass

    def set_display(fullscreen_enabled: bool) -> pygame.Surface:
        pygame.display.gl_set_attribute(pygame.GL_DEPTH_SIZE, 24)
        flags = pygame.OPENGL | pygame.DOUBLEBUF
        if fullscreen_enabled:
            flags |= pygame.FULLSCREEN
        return pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT), flags)

    def set_input_capture(captured: bool) -> None:
        pygame.event.set_grab(captured)
        pygame.mouse.set_visible(not captured)

    def toggle_fullscreen() -> bool:
        nonlocal screen, renderer, fullscreen, current_level_theme
        next_state = not fullscreen
        try:
            screen = set_display(next_state)
            fullscreen = next_state
        except pygame.error:
            try:
                screen = set_display(fullscreen)
            except pygame.error:
                pass
            return False

        renderer = RendererGL(
            SCREEN_WIDTH,
            SCREEN_HEIGHT,
            wall_textures,
            floor_texture,
            ceiling_texture,
            sprite_textures,
            theme=current_level_theme,
        )
        if world is not None:
            renderer.build_world(world.map, getattr(world.level, "light_sources", None))
        set_input_capture(game_state == "game")
        return True

    try:
        screen = set_display(fullscreen)
    except pygame.error:
        fullscreen = False
        screen = set_display(fullscreen)
    pygame.display.set_caption("MAX DOOOM")
    clock = pygame.time.Clock()

    game_state = "menu"
    set_input_capture(False)

    font = pygame.font.SysFont("Consolas", 18)
    menu_title_font = pygame.font.SysFont("Consolas", 64, bold=True)
    menu_text_font = pygame.font.SysFont("Consolas", 22)
    player = Player(0.0, 0.0, angle=0.0)
    save_slot_path = Path(__file__).resolve().parent.parent / "savegame.json"
    character_profiles = [
        {
            "name": "RAVEN",
            "role": "UAC RANGER",
            "summary": "Balanced field operative for first deployment into the breach.",
            "accent": (214, 112, 86),
        },
        {
            "name": "EMBER",
            "role": "HELLBREACH MARINE",
            "summary": "Aggressive assault profile with hotter visual palette and heavier presence.",
            "accent": (234, 142, 72),
        },
        {
            "name": "SABLE",
            "role": "BLACKSITE SCOUT",
            "summary": "Low-signature recon profile with colder styling and cleaner telemetry.",
            "accent": (112, 166, 224),
        },
    ]
    menu_items = [
        {"id": "new_game", "label": "NEW GAME"},
        {"id": "load_game", "label": "LOAD GAME"},
        {"id": "operative", "label": "SELECT OPERATIVE"},
        {"id": "options", "label": "OPTIONS"},
        {"id": "controls", "label": "CONTROLS"},
        {"id": "fullscreen", "label": "FULLSCREEN"},
        {"id": "exit", "label": "EXIT"},
    ]
    option_items = [
        {"id": "display_mode", "label": "DISPLAY"},
        {"id": "music", "label": "MUSIC"},
        {"id": "sfx", "label": "SFX"},
        {"id": "look_speed", "label": "LOOK SPEED"},
        {"id": "back", "label": "BACK"},
    ]

    wall_textures = create_wall_textures(LEVELS[0].theme, LEVELS[0].material_seed)
    sprite_textures = create_sprite_textures()
    weapon_sprite_sets = create_weapon_sprite_sets()
    current_level_theme = getattr(LEVELS[0], "theme", "techbase")
    floor_texture = create_floor_texture(TEXTURE_SIZE, LEVELS[0].theme, LEVELS[0].material_seed)
    ceiling_texture = create_ceiling_texture(TEXTURE_SIZE, LEVELS[0].theme, LEVELS[0].material_seed)

    renderer = RendererGL(
        SCREEN_WIDTH,
        SCREEN_HEIGHT,
        wall_textures,
        floor_texture,
        ceiling_texture,
        sprite_textures,
        theme=current_level_theme,
    )
    hud_surface = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
    particle_mgr = ParticleManager(MAX_PARTICLES) if PARTICLES_ENABLED else None

    enemies = []
    items = []
    projectiles = []
    effects = []
    exit_sprite: Sprite | None = None
    world: World | None = None
    weapon_system = WeaponSystem()
    weapon_view = FirstPersonWeaponView(weapon_system.current_weapon().name)
    face_controller = HudFaceController()
    bullet_time = BulletTimeController()
    sounds = init_sounds()
    campaign_seed = random.randint(100_000, 999_999)
    campaign_level_number = 0
    current_level_name = LEVELS[0].name
    selected_character_index = 0
    menu_index = 0
    options_index = 0
    menu_notice = ""
    menu_notice_timer = 0.0
    look_speed_choices = [0.75, 1.0, 1.25, 1.5]
    look_speed_labels = ["0.75X", "1.00X", "1.25X", "1.50X"]
    look_speed_index = 1
    debug_overlay_enabled = DEBUG_OVERLAY_DEFAULT

    def current_character() -> dict[str, object]:
        return character_profiles[selected_character_index]

    def set_menu_notice(text: str, timer: float = 1.35) -> None:
        nonlocal menu_notice, menu_notice_timer
        menu_notice = text
        menu_notice_timer = timer

    def current_options_menu() -> list[dict[str, str]]:
        return [
            {"id": "display_mode", "label": "DISPLAY", "value": "FULLSCREEN" if fullscreen else "WINDOWED"},
            {"id": "music", "label": "MUSIC", "value": "ON" if sounds.music_enabled else "OFF"},
            {"id": "sfx", "label": "SFX", "value": "ON" if sounds.sfx_enabled else "OFF"},
            {"id": "look_speed", "label": "LOOK SPEED", "value": look_speed_labels[look_speed_index]},
            {"id": "back", "label": "BACK", "value": ""},
        ]

    def start_new_game() -> None:
        nonlocal weapon_system, weapon_view, face_controller
        begin_level_load(0, restart_campaign=True)
        player.health = player.max_health
        player.armor = 0
        weapon_system = WeaponSystem()
        weapon_view = FirstPersonWeaponView(weapon_system.current_weapon().name)
        face_controller = HudFaceController()
        bullet_time.reset()
        set_input_capture(False)

    def activate_menu_item() -> bool:
        nonlocal running, game_state, menu_index
        item_id = menu_items[menu_index]["id"]
        if item_id == "new_game":
            start_new_game()
            return True
        if item_id == "load_game":
            if save_slot_path.exists():
                set_menu_notice("SAVE LOADING NOT WIRED YET", 1.5)
            else:
                set_menu_notice("NO SAVE DATA", 1.2)
            return False
        if item_id == "operative":
            game_state = "character_select"
            set_menu_notice(f"OPERATIVE: {current_character()['name']}", 1.0)
            return False
        if item_id == "options":
            game_state = "options"
            return False
        if item_id == "controls":
            set_menu_notice("CHECK RIGHT PANEL FOR CONTROLS", 1.15)
            return False
        if item_id == "fullscreen":
            if toggle_fullscreen():
                set_menu_notice(f"DISPLAY: {'FULLSCREEN' if fullscreen else 'WINDOWED'}", 1.0)
            return False
        if item_id == "exit":
            running = False
            return True
        return False

    def cycle_character(direction: int) -> None:
        nonlocal selected_character_index
        selected_character_index = (selected_character_index + direction) % len(character_profiles)
        set_menu_notice(f"OPERATIVE: {current_character()['name']}", 0.9)

    def change_option(direction: int = 0, activate: bool = False) -> bool:
        nonlocal game_state, look_speed_index
        option_id = option_items[options_index]["id"]
        if option_id == "display_mode":
            if activate or direction != 0:
                if toggle_fullscreen():
                    set_menu_notice(f"DISPLAY: {'FULLSCREEN' if fullscreen else 'WINDOWED'}", 1.0)
            return False
        if option_id == "music":
            if activate or direction != 0:
                sounds.set_music_enabled(not sounds.music_enabled)
                set_menu_notice(f"MUSIC: {'ON' if sounds.music_enabled else 'OFF'}", 0.9)
            return False
        if option_id == "sfx":
            if activate or direction != 0:
                next_state = not sounds.sfx_enabled
                sounds.set_sfx_enabled(next_state)
                if next_state:
                    sounds.play("pickup", 0.45)
                set_menu_notice(f"SFX: {'ON' if sounds.sfx_enabled else 'OFF'}", 0.9)
            return False
        if option_id == "look_speed":
            if direction != 0:
                look_speed_index = max(0, min(len(look_speed_choices) - 1, look_speed_index + direction))
                set_menu_notice(f"LOOK SPEED: {look_speed_labels[look_speed_index]}", 0.9)
            elif activate:
                look_speed_index = (look_speed_index + 1) % len(look_speed_choices)
                set_menu_notice(f"LOOK SPEED: {look_speed_labels[look_speed_index]}", 0.9)
            return False
        if option_id == "back" and activate:
            game_state = "menu"
            return True
        return False

    def handle_menu_pointer(pos: tuple[int, int], activate: bool) -> bool:
        nonlocal menu_index
        layout = get_menu_layout(SCREEN_WIDTH, SCREEN_HEIGHT, len(menu_items))
        for idx, rect in enumerate(layout["option_rects"]):
            if rect.collidepoint(pos):
                menu_index = idx
                if activate:
                    return activate_menu_item()
                return False
        return False

    def handle_character_pointer(pos: tuple[int, int], activate: bool) -> bool:
        nonlocal game_state, selected_character_index
        layout = get_character_select_layout(SCREEN_WIDTH, SCREEN_HEIGHT, len(character_profiles))
        for idx, rect in enumerate(layout["cards"]):
            if rect.collidepoint(pos):
                if selected_character_index != idx:
                    selected_character_index = idx
                    set_menu_notice(f"OPERATIVE: {current_character()['name']}", 0.9)
                return False
        if activate and layout["deploy_button"].collidepoint(pos):
            start_new_game()
            return True
        if activate and layout["back_button"].collidepoint(pos):
            game_state = "menu"
            return True
        return False

    def handle_options_pointer(pos: tuple[int, int], activate: bool) -> bool:
        nonlocal options_index
        layout = get_menu_layout(SCREEN_WIDTH, SCREEN_HEIGHT, len(option_items))
        for idx, rect in enumerate(layout["option_rects"]):
            if rect.collidepoint(pos):
                options_index = idx
                if activate:
                    return change_option(activate=True)
                return False
        return False

    def load_runtime_level(level) -> None:
        nonlocal enemies, items, projectiles, effects, exit_sprite, world
        nonlocal wall_textures, floor_texture, ceiling_texture, current_level_theme
        world = World(level)
        bullet_time.active = False
        bullet_time.cooldown = 0.0
        current_level_theme = getattr(level, "theme", "techbase")
        wall_textures = create_wall_textures(current_level_theme, getattr(level, "material_seed", 0))
        floor_texture = create_floor_texture(
            TEXTURE_SIZE,
            current_level_theme,
            getattr(level, "material_seed", 0),
        )
        ceiling_texture = create_ceiling_texture(
            TEXTURE_SIZE,
            current_level_theme,
            getattr(level, "material_seed", 0),
        )
        renderer.update_materials(wall_textures, floor_texture, ceiling_texture, theme=current_level_theme)
        player.x, player.y = level.player_start
        player.angle = 0.0
        enemies = []
        for enemy_type, x, y in level.enemies:
            if enemy_type == "lich":
                enemies.append(Octopus(x, y))
            elif enemy_type == "trooper":
                enemies.append(Trooper(x, y))
            elif enemy_type == "spider":
                enemies.append(Spider(x, y))
            elif enemy_type == "octo":
                enemies.append(Octopus(x, y))
            elif enemy_type == "spider_boss" or enemy_type == "enemy_spider_boss":
                enemies.append(SpiderBoss(x, y))
            else:
                enemies.append(Enemy(x, y, texture_id=enemy_type))
        items = [Item(x, y, item_type, amount) for item_type, x, y, amount in level.items]
        projectiles = []
        effects = []
        exit_sprite = Sprite(level.exit_pos[0], level.exit_pos[1], "exit", 0.9)
        renderer.build_world(world.map, getattr(level, "light_sources", None))
        sounds.play_music_random()

    load_runtime_level(LEVELS[0])

    message_text = ""
    message_timer = 0.0
    hit_marker_timer = 0.0
    step_timer = 0.0
    prev_health = player.health

    menu_blink = 0.0
    loading_level_name = LEVELS[0].name
    loading_status = "STANDBY"
    loading_tip = ""
    loading_plan: list[tuple[str, callable]] = []
    loading_step_index = 0
    loading_step_timer = 0.0
    loading_step_delay = 0.12
    pending_level = None
    tips = [
        "TIP: KEEP MOVING TO AVOID PROJECTILES",
        "TIP: SHOTGUN CLOSE, PISTOL MID",
        "TIP: KILL ALL DEMONS TO UNLOCK EXIT",
        "TIP: ARMOR CUTS DAMAGE",
    ]

    def begin_level_load(level_number: int, restart_campaign: bool = False) -> None:
        nonlocal game_state, campaign_seed, campaign_level_number, loading_plan
        nonlocal loading_level_name, loading_status, loading_tip, loading_step_index
        nonlocal loading_step_timer, pending_level, current_level_name
        nonlocal message_text, message_timer

        if restart_campaign:
            campaign_seed = random.randint(100_000, 999_999)
            campaign_level_number = 0
        else:
            campaign_level_number = level_number

        pending_level = None
        loading_level_name, loading_tip = describe_campaign_level(level_number, campaign_seed)
        loading_tip = f"{current_character()['role']} // {loading_tip}"
        current_level_name = loading_level_name
        loading_status = "PREPARING SECTOR"
        loading_step_index = 0
        loading_step_timer = 0.0
        game_state = "loading"

        def step_bootstrap() -> None:
            nonlocal loading_status
            loading_status = "SYNCING SYSTEMS"

        def step_generate() -> None:
            nonlocal pending_level, loading_status
            loading_status = "GENERATING LAYOUT"
            try:
                pending_level = build_campaign_level(level_number, campaign_seed)
            except Exception:
                fallback_index = max(0, min(level_number, len(LEVELS) - 1))
                pending_level = LEVELS[fallback_index]
                loading_status = "GENERATOR FAILED - USING FALLBACK"

        def step_materialize() -> None:
            nonlocal loading_status
            loading_status = "SPAWNING DEMONS"

        def step_finalize() -> None:
            nonlocal pending_level, current_level_name, loading_status
            loading_status = "INITIALIZING RENDER GRID"
            if pending_level is None:
                pending_level = build_campaign_level(level_number, campaign_seed)
            load_runtime_level(pending_level)
            current_level_name = pending_level.name
            message_text = f"OPERATIVE {current_character()['name']} DEPLOYED"
            message_timer = 1.35

        loading_plan = [
            ("SYNCING SYSTEMS", step_bootstrap),
            ("GENERATING LAYOUT", step_generate),
            ("SPAWNING DEMONS", step_materialize),
            ("INITIALIZING RENDER GRID", step_finalize),
        ]

    running = True
    while running:
        dt = clock.tick(FPS) / 1000.0
        mouse_dx = 0.0
        menu_blink += dt
        menu_notice_timer = max(0.0, menu_notice_timer - dt)
        if menu_notice_timer <= 0.0:
            menu_notice = ""

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                if game_state == "menu":
                    running = False
                elif game_state == "character_select":
                    game_state = "menu"
                    set_input_capture(False)
                elif game_state == "options":
                    game_state = "menu"
                    set_input_capture(False)
                elif game_state == "loading":
                    game_state = "menu"
                    set_input_capture(False)
                    set_menu_notice("LOAD CANCELLED", 0.9)
                else:
                    game_state = "menu"
                    set_input_capture(False)
                    set_menu_notice("RETURNED TO COMMAND", 0.9)
            elif event.type == pygame.KEYDOWN and (
                event.key == pygame.K_F11
                or (event.key == pygame.K_RETURN and (event.mod & pygame.KMOD_ALT))
            ):
                if toggle_fullscreen() and game_state in {"menu", "character_select", "options"}:
                    set_menu_notice(f"DISPLAY: {'FULLSCREEN' if fullscreen else 'WINDOWED'}", 1.0)
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_F3:
                debug_overlay_enabled = not debug_overlay_enabled
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN:
                if game_state == "menu":
                    activate_menu_item()
                elif game_state == "character_select":
                    start_new_game()
                elif game_state == "options":
                    change_option(activate=True)
            elif event.type == pygame.KEYDOWN and game_state == "menu":
                if event.key == pygame.K_UP:
                    menu_index = (menu_index - 1) % len(menu_items)
                elif event.key == pygame.K_DOWN:
                    menu_index = (menu_index + 1) % len(menu_items)
                elif event.key == pygame.K_LEFT and menu_items[menu_index]["id"] == "operative":
                    cycle_character(-1)
                elif event.key == pygame.K_RIGHT and menu_items[menu_index]["id"] == "operative":
                    cycle_character(1)
            elif event.type == pygame.KEYDOWN and game_state == "options":
                if event.key == pygame.K_UP:
                    options_index = (options_index - 1) % len(option_items)
                elif event.key == pygame.K_DOWN:
                    options_index = (options_index + 1) % len(option_items)
                elif event.key in {pygame.K_LEFT, pygame.K_a}:
                    change_option(-1)
                elif event.key in {pygame.K_RIGHT, pygame.K_d}:
                    change_option(1)
            elif event.type == pygame.KEYDOWN and game_state == "character_select":
                if event.key in {pygame.K_LEFT, pygame.K_a}:
                    cycle_character(-1)
                elif event.key in {pygame.K_RIGHT, pygame.K_d}:
                    cycle_character(1)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if game_state == "menu":
                    handle_menu_pointer(event.pos, True)
                elif game_state == "character_select":
                    handle_character_pointer(event.pos, True)
                elif game_state == "options":
                    handle_options_pointer(event.pos, True)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 3:
                if game_state == "game":
                    state = bullet_time.toggle()
                    if state == "on":
                        sounds.play("bullet_time_on", 0.6)
                        message_text = "BULLET TIME ENGAGED"
                        message_timer = 0.8
                    elif state == "off":
                        sounds.play("bullet_time_off", 0.5)
                        message_text = "BULLET TIME OFF"
                        message_timer = 0.55
                    elif state == "low":
                        message_text = "FOCUS TOO LOW"
                        message_timer = 0.55
                    elif state == "cooldown":
                        message_text = "FOCUS RECHARGING"
                        message_timer = 0.55
            elif event.type == pygame.MOUSEWHEEL:
                if game_state == "game":
                    if weapon_system.cycle(1 if event.y < 0 else -1):
                        weapon_view.switch_to(weapon_system.current_weapon().name)
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_q:
                if game_state == "game":
                    if weapon_system.cycle(-1):
                        weapon_view.switch_to(weapon_system.current_weapon().name)
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_e:
                if game_state == "game":
                    if weapon_system.cycle(1):
                        weapon_view.switch_to(weapon_system.current_weapon().name)
            elif event.type == pygame.MOUSEMOTION:
                if game_state == "menu":
                    handle_menu_pointer(event.pos, False)
                elif game_state == "character_select":
                    handle_character_pointer(event.pos, False)
                elif game_state == "options":
                    handle_options_pointer(event.pos, False)
                else:
                    mouse_dx += event.rel[0]

        if game_state == "menu":
            hud_surface.fill((0, 0, 0, 0))
            draw_menu(
                hud_surface,
                menu_title_font,
                menu_text_font,
                menu_blink,
                {
                    "options": menu_items,
                    "selected_index": menu_index,
                    "selected_character": current_character(),
                    "save_available": save_slot_path.exists(),
                    "fullscreen": fullscreen,
                    "notice": menu_notice,
                },
            )
            renderer.clear_frame()
            renderer.draw_overlay(hud_surface)
            pygame.display.flip()
            continue

        if game_state == "character_select":
            hud_surface.fill((0, 0, 0, 0))
            draw_character_select(
                hud_surface,
                menu_title_font,
                menu_text_font,
                menu_blink,
                {
                    "profiles": character_profiles,
                    "selected_index": selected_character_index,
                    "notice": menu_notice,
                },
            )
            renderer.clear_frame()
            renderer.draw_overlay(hud_surface)
            pygame.display.flip()
            continue

        if game_state == "options":
            hud_surface.fill((0, 0, 0, 0))
            draw_options_menu(
                hud_surface,
                menu_title_font,
                menu_text_font,
                menu_blink,
                {
                    "options": current_options_menu(),
                    "selected_index": options_index,
                    "notice": menu_notice,
                },
            )
            renderer.clear_frame()
            renderer.draw_overlay(hud_surface)
            pygame.display.flip()
            continue

        if game_state == "loading":
            loading_step_timer += dt
            if loading_step_index < len(loading_plan) and loading_step_timer >= loading_step_delay:
                _, step_fn = loading_plan[loading_step_index]
                step_fn()
                loading_step_index += 1
                loading_step_timer = 0.0
            progress = 1.0
            if loading_plan:
                partial = min(1.0, loading_step_timer / max(0.001, loading_step_delay))
                progress = min(1.0, (loading_step_index + partial) / len(loading_plan))
            hud_surface.fill((0, 0, 0, 0))
            draw_loading(
                hud_surface,
                menu_title_font,
                menu_text_font,
                loading_level_name,
                loading_tip,
                progress,
                loading_status,
            )
            renderer.clear_frame()
            renderer.draw_overlay(hud_surface)
            pygame.display.flip()
            if loading_step_index >= len(loading_plan):
                game_state = "game"
                set_input_capture(True)
            continue

        bullet_was_active = bullet_time.active
        bullet_time.update(dt)
        game_dt = dt * bullet_time.world_scale
        player_dt = dt * bullet_time.player_scale
        mouse_scale = look_speed_choices[look_speed_index]
        if bullet_was_active and not bullet_time.active and bullet_time.charge <= 0.01:
            sounds.play("bullet_time_off", 0.55)
            message_text = "FOCUS EMPTY"
            message_timer = 0.65

        keys = pygame.key.get_pressed()
        player.update(player_dt, keys, mouse_dx * mouse_scale, world.is_wall)

        if keys[pygame.K_1]:
            if weapon_system.switch(0):
                weapon_view.switch_to(weapon_system.current_weapon().name)
        if keys[pygame.K_2]:
            if weapon_system.switch(1):
                weapon_view.switch_to(weapon_system.current_weapon().name)
        if keys[pygame.K_3]:
            if weapon_system.switch(2):
                weapon_view.switch_to(weapon_system.current_weapon().name)
        if keys[pygame.K_4]:
            if weapon_system.switch(3):
                weapon_view.switch_to(weapon_system.current_weapon().name)

        moving = keys[pygame.K_w] or keys[pygame.K_a] or keys[pygame.K_s] or keys[pygame.K_d]

        if moving:
            step_timer -= player_dt
            if step_timer <= 0.0:
                sounds.play("step", 0.45)
                step_timer = 0.42
        else:
            step_timer = 0.0

        hit_marker_timer = max(0.0, hit_marker_timer - dt)
        message_timer = max(0.0, message_timer - dt)
        if message_timer <= 0:
            message_text = ""

        weapon_system.update(player_dt)
        weapon_view.update(player_dt, moving, mouse_dx)

        for enemy in enemies:
            if not enemy.alive:
                continue
            projectile = enemy.update(game_dt, player, world.is_wall)
            if projectile:
                projectiles.append(projectile)
                kind = getattr(enemy, "base_texture", "imp")
                if kind == "lich":
                    sounds.play("fireball", 0.7)
                elif kind == "trooper":
                    sounds.play("trooper_attack", 0.6)
                elif kind == "spider":
                    sounds.play("spider_attack", 0.65)
                elif kind == "octo":
                    sounds.play("octo_attack", 0.72)
                else:
                    sounds.play("imp_attack", 0.6)

        for projectile in projectiles:
            if hasattr(projectile, "update_with_enemies"):
                spawned = projectile.update_with_enemies(game_dt, player, enemies, world.is_wall)
            else:
                spawned = projectile.update(game_dt, player, world.is_wall)
            hit_enemy = getattr(projectile, "just_hit_enemy", None)
            if hit_enemy is not None:
                hit_marker_timer = 0.12
                sounds.play("hit_flesh", 0.7)
                dir_x, dir_y = getattr(projectile, "impact_dir", (0.0, 0.0))
                heavy = hit_enemy.just_died or weapon_system.current_weapon().name == "SHOTGUN"
                effects.extend(spawn_blood(hit_enemy.x, hit_enemy.y, dir_x, dir_y, heavy))
                if particle_mgr:
                    particle_mgr.emit_hit(hit_enemy.x, hit_enemy.y)
                    particle_mgr.emit_blood(hit_enemy.x, hit_enemy.y, dir_x, dir_y)
                    if hit_enemy.just_died:
                        particle_mgr.emit_sparks(hit_enemy.x, hit_enemy.y, dir_x, dir_y)
                if hit_enemy.just_died:
                    kind = getattr(hit_enemy, "base_texture", "imp")
                    if kind == "trooper":
                        sounds.play("trooper_die", 0.8)
                    elif kind == "spider":
                        sounds.play("spider_die", 0.85)
                    elif kind == "octo":
                        sounds.play("octo_die", 0.85)
                    else:
                        sounds.play("demon_die", 0.8)
            elif getattr(projectile, "just_hit_wall", False):
                if particle_mgr:
                    particle_mgr.emit_impact(projectile.x, projectile.y)
            if spawned:
                if isinstance(spawned, list):
                    effects.extend(spawned)
                else:
                    effects.append(spawned)
        projectiles = [p for p in projectiles if getattr(p, "alive", True)]

        for effect in effects:
            if hasattr(effect, "update_with_player"):
                effect.update_with_player(game_dt, world.is_wall, player)
            else:
                effect.update(game_dt, world.is_wall)
        effects = [e for e in effects if getattr(e, "alive", True)]

        for item in items:
            if item.alive and within_pickup_range(item, player.x, player.y):
                previous_weapon = weapon_system.current_weapon().name
                msg = item.try_pickup(player, weapon_system, bullet_time)
                if msg:
                    current_weapon = weapon_system.current_weapon().name
                    if current_weapon != previous_weapon:
                        weapon_view.switch_to(current_weapon)
                    message_text = msg
                    message_timer = 1.2
                    if particle_mgr:
                        color = (0.7, 0.6, 0.2)
                        if "armor" in msg.lower():
                            color = (0.2, 0.5, 0.9)
                        elif "medkit" in msg.lower():
                            color = (0.9, 0.2, 0.2)
                        elif "hourglass" in msg.lower() or "focus" in msg.lower():
                            color = (0.35, 0.72, 0.98)
                        particle_mgr.emit_pickup(item.x, item.y, color)
                    if "armor" in msg.lower():
                        sounds.play("pickup_armor", 0.6)
                    elif "medkit" in msg.lower():
                        sounds.play("pickup_medkit", 0.6)
                    else:
                        sounds.play("pickup", 0.6)
        items = [i for i in items if i.alive]

        damage_taken = max(0, prev_health - player.health)
        if damage_taken > 0:
            sounds.play("hurt", 0.7)
        face_controller.update(dt, player.health, player.max_health, damage_taken)
        prev_health = player.health

        z_buffer = compute_z_buffer(
            player.x,
            player.y,
            player.angle,
            world.is_wall,
        )

        mouse_buttons = pygame.mouse.get_pressed()
        if mouse_buttons[0]:
            weapon = weapon_system.try_fire()
            if weapon:
                if weapon.name == "PLASMA":
                    dir_x = math.cos(player.angle)
                    dir_y = math.sin(player.angle)
                    projectiles.append(
                        PlasmaBall(
                            player.x + dir_x * 0.4,
                            player.y + dir_y * 0.4,
                            dir_x,
                            dir_y,
                            3.2,
                            weapon.damage,
                        )
                    )
                    weapon_view.trigger_fire(weapon.name)
                    if particle_mgr:
                        particle_mgr.emit_muzzle(player.x + dir_x * 0.45, player.y + dir_y * 0.45, player.angle)
                    sounds.play("plasma", 0.8)
                elif bullet_time.active and weapon.bullet_time_projectile_speed > 0.0:
                    shot_angle = player.angle + random.uniform(-weapon.spread / 2, weapon.spread / 2)
                    dir_x = math.cos(shot_angle)
                    dir_y = math.sin(shot_angle)
                    projectiles.append(
                        PlayerBullet(
                            player.x + dir_x * 0.42,
                            player.y + dir_y * 0.42,
                            dir_x,
                            dir_y,
                            weapon.bullet_time_projectile_speed,
                            weapon.damage,
                            texture_id=weapon.bullet_time_projectile_texture,
                            scale=weapon.bullet_time_projectile_scale,
                            ttl=weapon.bullet_time_projectile_ttl,
                        )
                    )
                    weapon_view.trigger_fire(weapon.name)
                    if particle_mgr:
                        particle_mgr.emit_muzzle(
                            player.x + math.cos(player.angle) * 0.45,
                            player.y + math.sin(player.angle) * 0.45,
                            player.angle,
                        )
                    if weapon.name == "MACHINEGUN":
                        sounds.play("machinegun", 0.72)
                    else:
                        sounds.play("pistol", 0.8)
                else:
                    hits = apply_shot(weapon, player, enemies, z_buffer)
                    if hits:
                        hit_marker_timer = 0.12
                        sounds.play("hit_flesh", 0.7)
                        for enemy, dir_x, dir_y in hits:
                            heavy = enemy.just_died or weapon.name == "SHOTGUN"
                            effects.extend(spawn_blood(enemy.x, enemy.y, dir_x, dir_y, heavy))
                            if particle_mgr:
                                particle_mgr.emit_hit(enemy.x, enemy.y)
                                particle_mgr.emit_blood(enemy.x, enemy.y, dir_x, dir_y)
                                if enemy.just_died:
                                    particle_mgr.emit_sparks(enemy.x, enemy.y, dir_x, dir_y)
                            if enemy.just_died:
                                kind = getattr(enemy, "base_texture", "imp")
                                if kind == "trooper":
                                    sounds.play("trooper_die", 0.8)
                                elif kind == "spider":
                                    sounds.play("spider_die", 0.85)
                                elif kind == "octo":
                                    sounds.play("octo_die", 0.85)
                                else:
                                    sounds.play("demon_die", 0.8)
                    else:
                        if particle_mgr:
                            dist = z_buffer[SCREEN_WIDTH // 2]
                            hit_x = player.x + math.cos(player.angle) * dist
                            hit_y = player.y + math.sin(player.angle) * dist
                            particle_mgr.emit_impact(hit_x, hit_y)
                    weapon_view.trigger_fire(weapon.name)
                    if particle_mgr:
                        particle_mgr.emit_muzzle(
                            player.x + math.cos(player.angle) * 0.45,
                            player.y + math.sin(player.angle) * 0.45,
                            player.angle,
                        )
                    if weapon.name == "SHOTGUN":
                        sounds.play("shotgun", 0.9)
                    elif weapon.name == "MACHINEGUN":
                        sounds.play("machinegun", 0.72)
                    else:
                        sounds.play("pistol", 0.8)

        sprite_draw_list = [*items, *projectiles, *effects, *enemies]
        if exit_sprite is not None:
            sprite_draw_list.append(exit_sprite)

        renderer.render_scene(player.x, player.y, player.angle, sprite_draw_list)
        if particle_mgr:
            particle_mgr.update(game_dt)
            renderer.draw_particles(particle_mgr.particles, (player.x, 0.65, player.y), player.angle)
        renderer.draw_postfx(0.0, bullet_time_strength=bullet_time.visual_strength)

        hud_surface.fill((0, 0, 0, 0))
        draw_weapon_view(hud_surface, weapon_view.snapshot(), weapon_sprite_sets)
        draw_bullet_time_overlay(hud_surface, bullet_time.visual_strength)
        draw_crosshair(hud_surface)
        draw_hit_marker(hud_surface, hit_marker_timer)
        draw_hud(
            hud_surface,
            font,
            player.health,
            player.armor,
            weapon_system.ammo.get("bullets", 0),
            weapon_system.ammo.get("shells", 0),
            weapon_system.ammo.get("cells", 0),
            weapon_system.current_weapon().name,
            face_controller.state,
            bullet_time.ratio,
            bullet_time.active,
        )
        if message_text:
            draw_message(hud_surface, font, message_text)
        if debug_overlay_enabled:
            debug = renderer.get_debug_snapshot()
            draw_debug_overlay(
                hud_surface,
                font,
                [
                    f"STATE {game_state.upper()}",
                    f"LEVEL {current_level_name}",
                    f"THEME {debug['theme']}",
                    f"RES {debug['resolution']}",
                    f"LIGHTS {debug['lights']}",
                    f"FOG {debug['fog']}",
                    f"PIPE {debug['spider_pipeline']}",
                    f"FBO S:{'OK' if debug['fbo_scene'] else 'FAIL'} B:{'OK' if debug['fbo_bloom'] else 'FAIL'}",
                    f"ENEMIES {len(enemies)} ITEMS {len(items)} FX {len(effects)} PROJ {len(projectiles)}",
                ],
            )
        renderer.draw_overlay(hud_surface)

        enemies_alive = any(e.alive for e in enemies)
        if exit_sprite is not None:
            dx = player.x - exit_sprite.x
            dy = player.y - exit_sprite.y
            if (dx * dx + dy * dy) < 0.45:
                if enemies_alive:
                    message_text = "Exit locked: kill all demons"
                    message_timer = 0.7
                else:
                    next_level_number = campaign_level_number + 1
                    message_text = f"Sector clear: {current_level_name}"
                    message_timer = 1.0
                    begin_level_load(next_level_number)

        if player.health <= 0:
            game_state = "menu"
            menu_blink = 0.0
            bullet_time.reset()
            set_input_capture(False)
            pygame.display.flip()
            continue

        pygame.display.flip()


if __name__ == "__main__":
    main()
