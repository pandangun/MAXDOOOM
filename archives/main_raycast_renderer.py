from __future__ import annotations

import math
import random
import pygame

from .combat import apply_shot
from .effects import spawn_blood
from .enemy import Enemy, Octopus, Spider, SpiderBoss, Trooper
from .hud import (
    HudFaceController,
    draw_crosshair,
    draw_hit_marker,
    draw_hud,
    draw_loading,
    draw_menu,
    draw_message,
    draw_weapon,
)
from .items import Item, within_pickup_range
from .player import Player
from .projectiles import PlasmaBall
from .raycast import cast_rays
from .settings import FPS, SCREEN_HEIGHT, SCREEN_WIDTH
from .sprites import Sprite, render_sprites
from .sound import init_sounds
from .textures import create_sprite_textures, create_wall_textures, create_weapon_textures
from .weapons import WeaponSystem
from .world import LEVELS, World


def main() -> None:
    pygame.init()
    fullscreen = False

    def set_display(fullscreen_enabled: bool) -> pygame.Surface:
        flags = pygame.SCALED
        if fullscreen_enabled:
            flags |= pygame.FULLSCREEN
        return pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT), flags)

    def set_input_capture(captured: bool) -> None:
        pygame.event.set_grab(captured)
        pygame.mouse.set_visible(not captured)

    def toggle_fullscreen() -> bool:
        nonlocal screen, fullscreen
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
        set_input_capture(game_state != "menu")
        return True

    screen = set_display(fullscreen)
    pygame.display.set_caption("DOOOOOM")
    clock = pygame.time.Clock()

    game_state = "menu"
    set_input_capture(False)

    font = pygame.font.SysFont("Consolas", 18)
    menu_title_font = pygame.font.SysFont("Consolas", 64, bold=True)
    menu_text_font = pygame.font.SysFont("Consolas", 22)
    player = Player(0.0, 0.0, angle=0.0)

    wall_textures = create_wall_textures()
    sprite_textures = create_sprite_textures()
    weapon_textures = create_weapon_textures()

    enemies = []
    items = []
    projectiles = []
    effects = []
    exit_sprite: Sprite | None = None
    world: World | None = None
    weapon_system = WeaponSystem()
    face_controller = HudFaceController()
    sounds = init_sounds()

    def load_level(index: int) -> None:
        nonlocal enemies, items, projectiles, effects, exit_sprite, world
        level = LEVELS[index]
        world = World(level)
        player.x, player.y = level.player_start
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
        sounds.play_music_random()

    level_index = 0
    load_level(level_index)

    message_text = ""
    message_timer = 0.0
    bob_phase = 0.0
    bob_strength = 0.0
    recoil = 0.0
    flash_timer = 0.0
    hit_marker_timer = 0.0
    step_timer = 0.0
    prev_health = player.health

    menu_blink = 0.0
    loading_timer = 0.0
    loading_total = 0.9
    loading_level = 0
    loading_tip = ""
    tips = [
        "TIP: KEEP MOVING TO AVOID PROJECTILES",
        "TIP: SHOTGUN CLOSE, PISTOL MID",
        "TIP: KILL ALL DEMONS TO UNLOCK EXIT",
        "TIP: ARMOR CUTS DAMAGE",
    ]
    running = True
    while running:
        dt = clock.tick(FPS) / 1000.0
        mouse_dx = 0.0
        menu_blink += dt

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                if game_state == "menu":
                    running = False
                else:
                    running = False
            elif event.type == pygame.KEYDOWN and (
                event.key == pygame.K_F11
                or (event.key == pygame.K_RETURN and (event.mod & pygame.KMOD_ALT))
            ):
                toggle_fullscreen()
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN:
                if game_state == "menu":
                    game_state = "loading"
                    level_index = 0
                    load_level(level_index)
                    player.health = player.max_health
                    player.armor = 0
                    weapon_system = WeaponSystem()
                    face_controller = HudFaceController()
                    loading_level = level_index
                    loading_tip = random.choice(tips)
                    loading_timer = loading_total
                    set_input_capture(True)
            elif event.type == pygame.MOUSEWHEEL:
                if game_state == "game":
                    weapon_system.cycle(1 if event.y < 0 else -1)
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_q:
                if game_state == "game":
                    weapon_system.cycle(-1)
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_e:
                if game_state == "game":
                    weapon_system.cycle(1)
            elif event.type == pygame.MOUSEMOTION:
                mouse_dx += event.rel[0]

        if game_state == "menu":
            draw_menu(screen, menu_title_font, menu_text_font, menu_blink)
            pygame.display.flip()
            continue
        if game_state == "loading":
            loading_timer -= dt
            progress = 1.0 - max(0.0, loading_timer) / loading_total
            draw_loading(
                screen,
                menu_title_font,
                menu_text_font,
                LEVELS[loading_level].name,
                loading_tip,
                progress,
            )
            pygame.display.flip()
            if loading_timer <= 0.0:
                game_state = "game"
            continue

        keys = pygame.key.get_pressed()
        player.update(dt, keys, mouse_dx, world.is_wall)

        if keys[pygame.K_1]:
            weapon_system.switch(0)
        if keys[pygame.K_2]:
            weapon_system.switch(1)
        if keys[pygame.K_3]:
            weapon_system.switch(2)
        if keys[pygame.K_4]:
            weapon_system.switch(3)

        moving = keys[pygame.K_w] or keys[pygame.K_a] or keys[pygame.K_s] or keys[pygame.K_d]
        bob_phase += dt * 10.0
        if moving:
            bob_strength = min(1.0, bob_strength + dt * 4.0)
        else:
            bob_strength = max(0.0, bob_strength - dt * 4.0)

        if moving:
            step_timer -= dt
            if step_timer <= 0.0:
                sounds.play("step", 0.45)
                step_timer = 0.42
        else:
            step_timer = 0.0

        recoil = max(0.0, recoil - dt * 6.0)
        flash_timer = max(0.0, flash_timer - dt)
        hit_marker_timer = max(0.0, hit_marker_timer - dt)
        if message_timer > 0.0:
            message_timer = max(0.0, message_timer - dt)
            if message_timer == 0.0:
                message_text = ""

        weapon_system.update(dt)
        for enemy in enemies:
            projectile = enemy.update(dt, player, world.is_wall)
            if projectile:
                projectiles.append(projectile)
                sounds.play("fireball", 0.7)
            if enemy.just_attacked:
                kind = getattr(enemy, "base_texture", "imp")
                if kind == "trooper":
                    sounds.play("trooper_attack", 0.6)
                elif kind == "spider":
                    sounds.play("spider_attack", 0.6)
                elif kind == "octo":
                    sounds.play("octo_attack", 0.72)
                elif kind == "imp":
                    sounds.play("imp_attack", 0.6)

        for projectile in projectiles:
            if hasattr(projectile, "update_with_enemies"):
                spawned = projectile.update_with_enemies(dt, player, enemies, world.is_wall)
            else:
                spawned = projectile.update(dt, player, world.is_wall)
            if spawned:
                if isinstance(spawned, list):
                    effects.extend(spawned)
                else:
                    effects.append(spawned)
        projectiles = [p for p in projectiles if getattr(p, "alive", True)]

        for effect in effects:
            if hasattr(effect, "update_with_player"):
                effect.update_with_player(dt, world.is_wall, player)
            else:
                effect.update(dt, world.is_wall)
        effects = [e for e in effects if getattr(e, "alive", True)]

        for item in items:
            if item.alive and within_pickup_range(item, player.x, player.y):
                msg = item.try_pickup(player, weapon_system)
                if msg:
                    message_text = msg
                    message_timer = 1.2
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

        z_buffer = cast_rays(
            screen,
            player.x,
            player.y,
            player.angle,
            world.is_wall,
            world.get_wall_id,
            wall_textures,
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
                    recoil = 0.7
                    flash_timer = 0.05
                    sounds.play("plasma", 0.8)
                else:
                    hits = apply_shot(weapon, player, enemies, z_buffer)
                    if hits:
                        hit_marker_timer = 0.12
                        sounds.play("hit_flesh", 0.7)
                        died = any(enemy.just_died for enemy, _, _ in hits)
                        for enemy, dir_x, dir_y in hits:
                            heavy = enemy.just_died or weapon.name == "SHOTGUN"
                            effects.extend(spawn_blood(enemy.x, enemy.y, dir_x, dir_y, heavy))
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
                    recoil = 0.55 if weapon.name == "MACHINEGUN" else 1.0
                    flash_timer = 0.035 if weapon.name == "MACHINEGUN" else 0.06
                    if weapon.name == "SHOTGUN":
                        sounds.play("shotgun", 0.9)
                    elif weapon.name == "MACHINEGUN":
                        sounds.play("machinegun", 0.72)
                    else:
                        sounds.play("pistol", 0.8)

        sprite_draw_list = [*items, *projectiles, *effects, *enemies]
        if exit_sprite is not None:
            sprite_draw_list.append(exit_sprite)

        render_sprites(
            screen,
            sprite_draw_list,
            player.x,
            player.y,
            player.angle,
            z_buffer,
            sprite_textures,
        )
        draw_weapon(
            screen,
            weapon_system.current_weapon().name,
            weapon_textures,
            bob_phase,
            bob_strength,
            recoil,
            flash_timer,
        )
        draw_crosshair(screen)
        draw_hit_marker(screen, hit_marker_timer)
        draw_hud(
            screen,
            font,
            player.health,
            player.armor,
            weapon_system.ammo.get("bullets", 0),
            weapon_system.ammo.get("shells", 0),
            weapon_system.ammo.get("cells", 0),
            weapon_system.current_weapon().name,
            face_controller.state,
        )
        if message_text:
            draw_message(screen, font, message_text)

        if player.health <= 0:
            game_state = "menu"
            menu_blink = 0.0
            set_input_capture(False)
            continue

        enemies_alive = any(e.alive for e in enemies)
        if exit_sprite is not None:
            dx = player.x - exit_sprite.x
            dy = player.y - exit_sprite.y
            if (dx * dx + dy * dy) < 0.45:
                if enemies_alive:
                    message_text = "Exit locked: kill all demons"
                    message_timer = 0.7
                else:
                    prev_name = LEVELS[level_index].name
                    level_index += 1
                    if level_index >= len(LEVELS):
                        level_index = 0
                        message_text = "All levels clear! Restarting..."
                        message_timer = 1.0
                    else:
                        message_text = f"Level complete: {prev_name}"
                        message_timer = 1.0
                    load_level(level_index)
                    loading_level = level_index
                    loading_tip = random.choice(tips)
                    loading_timer = loading_total
                    game_state = "loading"

        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()
