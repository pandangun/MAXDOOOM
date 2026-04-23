from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from typing import List, Tuple

from .settings import BULLET_TIME_PICKUP_CHARGE

# 0 = empty, 1..N = wall types


@dataclass(frozen=True)
class Level:
    name: str
    map_data: List[List[int]]
    player_start: Tuple[float, float]
    enemies: List[Tuple[str, float, float]]
    items: List[Tuple[str, float, float, int]]
    exit_pos: Tuple[float, float]
    theme: str = "techbase"
    material_seed: int = 0
    light_sources: List[Tuple[float, float, Tuple[float, float, float], float, float]] = field(default_factory=list)


@dataclass
class World:
    level: Level

    def __post_init__(self) -> None:
        self.map = self.level.map_data
        self.width = len(self.map[0])
        self.height = len(self.map)

    def get_wall_id(self, x: int, y: int) -> int:
        if x < 0 or y < 0 or x >= self.width or y >= self.height:
            return 1
        return self.map[y][x]

    def is_wall(self, x: int, y: int) -> bool:
        return self.get_wall_id(x, y) != 0


def _parse_map(rows: List[str]) -> List[List[int]]:
    return [[int(ch) for ch in row] for row in rows]


def _nearest_open(map_data: List[List[int]], ref_x: int, ref_y: int) -> Tuple[int, int]:
    best_x = 1
    best_y = 1
    best_dist = float("inf")
    for y, row in enumerate(map_data):
        for x, cell in enumerate(row):
            if cell != 0:
                continue
            dist = (x - ref_x) ** 2 + (y - ref_y) ** 2
            if dist < best_dist:
                best_dist = dist
                best_x = x
                best_y = y
    return best_x, best_y


def _widen_corridors(map_data: List[List[int]]) -> List[List[int]]:
    rows = len(map_data)
    cols = len(map_data[0]) if rows else 0
    widened = [row[:] for row in map_data]
    if rows < 3 or cols < 3:
        return widened
    # Conservative widening: remove only isolated decorative pillars (2/3) surrounded by floor.
    for y in range(1, rows - 1):
        for x in range(1, cols - 1):
            cell = map_data[y][x]
            if cell not in (2, 3):
                continue
            if (
                map_data[y - 1][x] == 0
                and map_data[y + 1][x] == 0
                and map_data[y][x - 1] == 0
                and map_data[y][x + 1] == 0
            ):
                widened[y][x] = 0
    return widened


def _template_theme(template_name: str) -> str:
    mapping = {
        "CATACOMBS": "hell",
        "CHAPEL": "hell",
        "PIT": "sewer",
        "BLOODHALL": "hell",
        "TRENCH": "industrial",
        "HELLGATE": "hell",
        "TECHBASE": "techbase",
    }
    return mapping.get(template_name.upper(), "techbase")


_TEMPLATES = [
    {
        "name": "CATACOMBS",
        "map": _parse_map(
            [
                "1111111111111111",
                "1000000000000001",
                "1020020200200201",
                "1000000000000001",
                "1000330033003301",
                "1000000000000001",
                "1020002000200001",
                "1000000000000001",
                "1000330000330001",
                "1000000000000001",
                "1020020200200201",
                "1000000000000001",
                "1000000000000001",
                "1000000000000001",
                "1111111111111111",
            ]
        ),
        "start": (2.5, 2.5),
        "exit": (13.5, 13.5),
        "enemy_slots": [
            (3.5, 3.5),
            (6.5, 5.5),
            (9.5, 3.5),
            (12.5, 6.5),
            (4.5, 8.5),
            (8.5, 9.5),
            (11.5, 11.5),
            (5.5, 12.5),
            (13.5, 9.5),
            (2.5, 10.5),
        ],
        "item_slots": [(3.5, 2.5), (5.5, 12.5), (11.5, 2.5), (12.5, 12.5)],
    },
    {
        "name": "CHAPEL",
        "map": _parse_map(
            [
                "1111111111111111",
                "1000100000000001",
                "1000333000330001",
                "1000300000030001",
                "1000303333030001",
                "1000303003030001",
                "1000303333030001",
                "1000300000030001",
                "1000333000330001",
                "1000000000000001",
                "1000030000300001",
                "1000000000000001",
                "1000003000000001",
                "1000000000000001",
                "1000000000000001",
                "1000000000000001",
                "1111111111111111",
            ]
        ),
        "start": (2.5, 2.5),
        "exit": (13.5, 12.5),
        "enemy_slots": [
            (3.5, 2.5),
            (6.5, 3.5),
            (9.5, 3.5),
            (12.5, 2.5),
            (5.5, 6.5),
            (11.5, 6.5),
            (3.5, 9.5),
            (12.5, 9.5),
            (7.5, 11.5),
            (10.5, 11.5),
        ],
        "item_slots": [(2.5, 1.5), (13.5, 1.5), (2.5, 12.5), (13.5, 12.5), (7.5, 9.5)],
    },
    {
        "name": "PIT",
        "map": _parse_map(
            [
                "1111111111111111",
                "1000000000000001",
                "1000002222000001",
                "1000002002000001",
                "1000002002000001",
                "1000002222000001",
                "1000000000000001",
                "1000033333300001",
                "1000030000300001",
                "1000030000300001",
                "1000033333300001",
                "1000000000000001",
                "1000000000000001",
                "1000000000000001",
                "1000000000000001",
                "1111111111111111",
            ]
        ),
        "start": (2.5, 12.5),
        "exit": (13.5, 2.5),
        "enemy_slots": [
            (5.5, 3.5),
            (10.5, 3.5),
            (7.5, 6.5),
            (8.5, 8.5),
            (12.5, 9.5),
            (3.5, 9.5),
            (9.5, 11.5),
            (5.5, 10.5),
        ],
        "item_slots": [(2.5, 11.5), (11.5, 12.5), (7.5, 2.5), (13.5, 6.5)],
    },
    {
        "name": "BLOODHALL",
        "map": _parse_map(
            [
                "1111111111111111",
                "1000000000000001",
                "1000110000110001",
                "1000010000100001",
                "1000010000100001",
                "1000110000110001",
                "1000000000000001",
                "1000033333330001",
                "1000030000030001",
                "1000030000030001",
                "1000033333330001",
                "1000000000000001",
                "1000000000000001",
                "1000000000000001",
                "1000000000000001",
                "1111111111111111",
            ]
        ),
        "start": (2.5, 12.5),
        "exit": (13.5, 2.5),
        "enemy_slots": [
            (4.5, 3.5),
            (9.5, 3.5),
            (6.5, 6.5),
            (11.5, 6.5),
            (7.5, 8.5),
            (3.5, 10.5),
            (12.5, 10.5),
            (8.5, 11.5),
        ],
        "item_slots": [(3.5, 3.5), (12.5, 12.5), (7.5, 9.5), (2.5, 8.5)],
    },
    {
        "name": "TRENCH",
        "map": _parse_map(
            [
                "1111111111111111",
                "1000000000000001",
                "1002222222220001",
                "1002000000020001",
                "1002000000020001",
                "1002000000020001",
                "1002000000020001",
                "1002222222220001",
                "1000000000000001",
                "1000333333330001",
                "1000300000030001",
                "1000300000030001",
                "1000333333330001",
                "1000000000000001",
                "1000000000000001",
                "1111111111111111",
            ]
        ),
        "start": (2.5, 12.5),
        "exit": (13.5, 2.5),
        "enemy_slots": [
            (3.5, 3.5),
            (6.5, 4.5),
            (9.5, 6.5),
            (12.5, 7.5),
            (5.5, 9.5),
            (8.5, 10.5),
            (11.5, 11.5),
            (2.5, 8.5),
        ],
        "item_slots": [(2.5, 3.5), (13.5, 12.5), (7.5, 8.5), (4.5, 9.5)],
    },
    {
        "name": "HELLGATE",
        "map": _parse_map(
            [
                "1111111111111111",
                "1000000000000001",
                "1003333333330001",
                "1003000000030001",
                "1003033333030001",
                "1003030003030001",
                "1003030003030001",
                "1003033333030001",
                "1003000000030001",
                "1003333333330001",
                "1000000000000001",
                "1000000000000001",
                "1000000000000001",
                "1000000000000001",
                "1000000000000001",
                "1111111111111111",
            ]
        ),
        "start": (2.5, 12.5),
        "exit": (13.5, 2.5),
        "enemy_slots": [
            (4.5, 4.5),
            (7.5, 4.5),
            (10.5, 4.5),
            (5.5, 7.5),
            (8.5, 7.5),
            (11.5, 7.5),
            (4.5, 10.5),
            (7.5, 10.5),
            (10.5, 10.5),
        ],
        "item_slots": [(3.5, 3.5), (12.5, 3.5), (3.5, 12.5), (12.5, 12.5)],
    },
    {
        "name": "TECHBASE",
        "map": _parse_map(
            [
                "1111111111111111",
                "1000000000000001",
                "1022222222222201",
                "1020000000000201",
                "1020333333330201",
                "1020300000030201",
                "1020300000030201",
                "1020333333330201",
                "1020000000000201",
                "1022222222222201",
                "1000000000000001",
                "1000000000000001",
                "1000000000000001",
                "1000000000000001",
                "1000000000000001",
                "1111111111111111",
            ]
        ),
        "start": (2.5, 2.5),
        "exit": (13.5, 12.5),
        "enemy_slots": [
            (4.5, 3.5),
            (7.5, 3.5),
            (10.5, 3.5),
            (5.5, 6.5),
            (8.5, 6.5),
            (11.5, 6.5),
            (4.5, 9.5),
            (7.5, 9.5),
            (10.5, 9.5),
        ],
        "item_slots": [(3.5, 4.5), (12.5, 4.5), (3.5, 11.5), (12.5, 11.5)],
    },
]


def _build_levels() -> List[Level]:
    levels: List[Level] = []
    for idx in range(20):
        template = _TEMPLATES[idx % len(_TEMPLATES)]
        tier = idx // len(_TEMPLATES)
        map_data = _widen_corridors([row[:] for row in template["map"]])
        enemy_slots = [
            (x, y)
            for (x, y) in template["enemy_slots"]
            if map_data[int(y)][int(x)] == 0
        ]
        item_slots = [
            (x, y)
            for (x, y) in template["item_slots"]
            if map_data[int(y)][int(x)] == 0
        ]
        if len(item_slots) < 5:
            occupied = {(int(x), int(y)) for x, y in enemy_slots + item_slots}
            for y, row in enumerate(map_data):
                for x, cell in enumerate(row):
                    if cell != 0:
                        continue
                    if (x, y) in occupied:
                        continue
                    item_slots.append((x + 0.5, y + 0.5))
                    occupied.add((x, y))
                    if len(item_slots) >= 5:
                        break
                if len(item_slots) >= 5:
                    break

        base_enemy_count = 5 + tier + (idx % 4)
        enemy_count = min(len(enemy_slots), base_enemy_count)
        enemies: List[Tuple[str, float, float]] = []
        for i in range(enemy_count):
            x, y = enemy_slots[i]
            if idx == 0:
                if i == 0:
                    enemies.append(("trooper", x, y))
                    continue
                if i == 1:
                    enemies.append(("spider", x, y))
                    continue
                if i == 2:
                    enemies.append(("octo", x, y))
                    continue
            elif idx == 1:
                if i == 0:
                    enemies.append(("trooper", x, y))
                    continue
                if i == 1:
                    enemies.append(("spider", x, y))
                    continue
                if i == 2:
                    enemies.append(("octo", x, y))
                    continue
            elif idx == 2 and i == 1:
                enemies.append(("octo", x, y))
                continue
            if idx >= 8 and i % 4 == 0:
                enemies.append(("spider", x, y))
            elif idx >= 6 and i % 5 == 1:
                enemies.append(("octo", x, y))
            elif idx >= 2 and i % 3 == 0:
                enemies.append(("trooper", x, y))
            elif idx >= 4 and i % 5 == 0:
                enemies.append(("octo", x, y))
            else:
                enemies.append(("imp", x, y))

        items: List[Tuple[str, float, float, int]] = []
        item_pack = [
            ("ammo_bullets", 20 + tier * 5),
            ("ammo_shells", 4 + tier),
            ("ammo_cells", 2 + tier),
            ("medkit", 20 + tier * 5),
            ("armor", 20 + tier * 5),
        ]
        for i, (kind, amount) in enumerate(item_pack):
            if i >= len(item_slots):
                break
            x, y = item_slots[i]
            items.append((kind, x, y, amount))
        if idx == 0:
            items.append(("weapon_machinegun", 8.5, 7.5, 36))

        start_x, start_y = template["start"]
        if map_data[int(start_y)][int(start_x)] != 0:
            nx, ny = _nearest_open(map_data, int(start_x), int(start_y))
            start_x, start_y = nx + 0.5, ny + 0.5
        name = f"L{idx + 1:02d} {template['name']}"
        theme = _template_theme(template["name"])
        exit_x, exit_y = template["exit"]
        if map_data[int(exit_y)][int(exit_x)] != 0:
            nx, ny = _nearest_open(map_data, int(exit_x), int(exit_y))
            exit_x, exit_y = nx + 0.5, ny + 0.5
        levels.append(
            Level(
                name=name,
                map_data=map_data,
                player_start=(start_x, start_y),
                enemies=enemies,
                items=items,
                exit_pos=(exit_x, exit_y),
                theme=theme,
                material_seed=idx,
            )
        )

    return levels


LEVELS: List[Level] = _build_levels()

PROCEDURAL_THEMES: Tuple[str, ...] = ("techbase", "industrial", "lab", "sewer", "hell")


def build_campaign_level(level_number: int, campaign_seed: int) -> Level:
    if level_number <= 0:
        return LEVELS[0]
    return _build_generated_level(level_number, campaign_seed)


def describe_campaign_level(level_number: int, campaign_seed: int) -> tuple[str, str]:
    if level_number <= 0:
        return LEVELS[0].name, "HANDCRAFTED ENTRY SECTOR"
    theme, width, height, room_count, difficulty, _ = _procedural_profile(level_number, campaign_seed)
    name = f"L{level_number + 1:02d} {theme.upper()} SECTOR"
    detail = f"SIZE {width}x{height}  ROOMS {room_count}  THREAT {difficulty}/5"
    return name, detail


def _procedural_profile(level_number: int, campaign_seed: int) -> tuple[str, int, int, int, int, int]:
    depth = max(0, level_number - 1)
    theme = PROCEDURAL_THEMES[min(len(PROCEDURAL_THEMES) - 1, depth // 2 % len(PROCEDURAL_THEMES))]
    # Generated maps used to sprawl too much. Keep the progression, but shrink
    # the footprint by roughly 30% so sectors stay readable and dense.
    width = min(84 + depth * 6, 124)
    height = min(62 + depth * 4, 90)
    room_count = min(7 + depth, 16)
    difficulty = min(2 + depth // 2, 5)
    seed = campaign_seed + level_number * 9973
    return theme, width, height, room_count, difficulty, seed


@lru_cache(maxsize=64)
def _build_generated_level(level_number: int, campaign_seed: int) -> Level:
    from .mapgen import MapGenConfig, generate_best_map

    theme, width, height, room_count, difficulty, seed = _procedural_profile(level_number, campaign_seed)
    config = MapGenConfig(
        seed=seed,
        width=width,
        height=height,
        theme=theme,
        difficulty=difficulty,
        room_count=room_count,
        candidate_count=4 + min(2, max(0, level_number - 1) // 4),
    )
    generated_map, _ = generate_best_map(config)
    return _generated_map_to_level(level_number, generated_map)


def _generated_theme_light_palette(theme: str) -> dict[str, tuple[tuple[float, float, float], float, float]]:
    palettes = {
        "techbase": {
            "start": ((0.22, 0.46, 0.62), 6.4, 0.78),
            "combat": ((0.58, 0.28, 0.18), 4.9, 0.58),
            "arena": ((0.68, 0.30, 0.18), 5.6, 0.72),
            "objective": ((0.66, 0.52, 0.16), 4.6, 0.64),
            "danger": ((0.66, 0.16, 0.13), 4.4, 0.66),
            "secret": ((0.34, 0.20, 0.50), 4.0, 0.56),
            "exit": ((0.16, 0.62, 0.54), 5.0, 0.68),
            "pickup": ((0.66, 0.46, 0.16), 3.4, 0.44),
        },
        "industrial": {
            "start": ((0.52, 0.42, 0.22), 8.0, 0.94),
            "combat": ((0.74, 0.34, 0.18), 6.2, 0.76),
            "arena": ((0.82, 0.38, 0.18), 7.1, 0.96),
            "objective": ((0.72, 0.56, 0.18), 5.6, 0.8),
            "danger": ((0.76, 0.22, 0.14), 5.3, 0.84),
            "secret": ((0.36, 0.30, 0.52), 4.8, 0.64),
            "exit": ((0.28, 0.70, 0.60), 6.0, 0.84),
            "pickup": ((0.78, 0.58, 0.22), 4.2, 0.52),
        },
        "lab": {
            "start": ((0.28, 0.56, 0.78), 8.8, 1.02),
            "combat": ((0.48, 0.32, 0.72), 6.2, 0.72),
            "arena": ((0.22, 0.66, 0.78), 7.1, 0.92),
            "objective": ((0.78, 0.68, 0.28), 5.6, 0.82),
            "danger": ((0.72, 0.24, 0.22), 5.2, 0.82),
            "secret": ((0.52, 0.34, 0.74), 5.1, 0.72),
            "exit": ((0.34, 0.84, 0.76), 6.4, 0.9),
            "pickup": ((0.72, 0.62, 0.26), 4.2, 0.52),
        },
        "sewer": {
            "start": ((0.34, 0.46, 0.24), 7.8, 0.9),
            "combat": ((0.48, 0.30, 0.14), 6.0, 0.7),
            "arena": ((0.60, 0.36, 0.16), 6.8, 0.86),
            "objective": ((0.62, 0.56, 0.18), 5.3, 0.76),
            "danger": ((0.66, 0.18, 0.14), 5.0, 0.78),
            "secret": ((0.28, 0.38, 0.30), 4.6, 0.58),
            "exit": ((0.28, 0.64, 0.52), 5.8, 0.78),
            "pickup": ((0.62, 0.58, 0.24), 4.0, 0.48),
        },
        "hell": {
            "start": ((0.56, 0.24, 0.12), 8.0, 0.94),
            "combat": ((0.78, 0.22, 0.12), 6.0, 0.8),
            "arena": ((0.88, 0.26, 0.10), 7.0, 1.0),
            "objective": ((0.80, 0.64, 0.16), 5.5, 0.84),
            "danger": ((0.86, 0.14, 0.10), 5.4, 0.9),
            "secret": ((0.46, 0.18, 0.32), 4.8, 0.64),
            "exit": ((0.94, 0.44, 0.14), 6.2, 0.9),
            "pickup": ((0.82, 0.58, 0.16), 4.0, 0.5),
        },
    }
    return palettes.get(theme.lower(), palettes["techbase"])


def _build_generated_wall_map(generated_map) -> List[List[int]]:
    rows = len(generated_map.tiles)
    cols = len(generated_map.tiles[0]) if rows else 0
    room_tag_grid: dict[tuple[int, int], str] = {}
    for room in generated_map.rooms:
        for y in range(room.y, room.y + room.h):
            for x in range(room.x, room.x + room.w):
                room_tag_grid[(x, y)] = room.tag

    def neighbor_tags(x: int, y: int) -> set[str]:
        tags: set[str] = set()
        for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            tag = room_tag_grid.get((nx, ny))
            if tag:
                tags.add(tag)
        return tags

    def wall_id_for(x: int, y: int, cell: str) -> int:
        if cell in {".", "R", "D", "S", "E"}:
            return 0
        tags = neighbor_tags(x, y)
        adjacent_special = False
        for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if 0 <= ny < rows and 0 <= nx < cols and generated_map.tiles[ny][nx] in {"D", "S", "E"}:
                adjacent_special = True
                break
        mix = ((x * 73856093) ^ (y * 19349663) ^ generated_map.seed) & 1023
        noise = mix / 1023.0
        theme = generated_map.config.theme.lower()

        if cell == "C":
            if adjacent_special:
                return 3 if noise > 0.62 else 2
            if theme in {"techbase", "lab"}:
                return 2 if noise > 0.30 else 1
            return 2

        if adjacent_special or tags & {"start", "exit", "key", "secret"}:
            if noise > 0.72:
                return 3
            return 2

        if tags & {"arena", "lock"}:
            if noise > 0.82:
                return 3
            return 2

        if theme == "techbase":
            return 3 if noise > 0.92 else 2 if noise > 0.44 else 1
        if theme == "lab":
            return 3 if noise > 0.68 else 2 if noise > 0.42 else 1
        if theme == "industrial":
            return 3 if noise > 0.88 else 2 if noise > 0.32 else 1
        if theme == "sewer":
            return 3 if noise > 0.90 else 2 if noise > 0.52 else 1
        if theme == "hell":
            return 3 if noise > 0.94 else 2 if noise > 0.66 else 1
        return 1

    return [[wall_id_for(x, y, cell) for x, cell in enumerate(row)] for y, row in enumerate(generated_map.tiles)]


def _build_generated_light_sources(generated_map, level_number: int) -> List[Tuple[float, float, Tuple[float, float, float], float, float]]:
    palette = _generated_theme_light_palette(generated_map.config.theme)
    lights: List[Tuple[float, float, Tuple[float, float, float], float, float]] = []
    used: set[tuple[float, float, str]] = set()

    def add_light(x: float, y: float, key: str, color: tuple[float, float, float], radius: float, strength: float) -> None:
        bucket = (round(x, 1), round(y, 1), key)
        if bucket in used:
            return
        used.add(bucket)
        lights.append((x, y, color, radius, strength))

    for room in generated_map.rooms:
        cx = room.center[0] + 0.5
        cy = room.center[1] + 0.5
        area = room.w * room.h
        if room.tag == "start":
            color, radius, strength = palette["start"]
            add_light(cx, cy, "start", color, radius, strength)
        elif room.tag == "combat":
            color, radius, strength = palette["combat"]
            add_light(cx, cy, "combat", color, radius, strength)
        elif room.tag == "arena":
            color, radius, strength = palette["arena"]
            offset = max(1.5, min(room.w, room.h) * 0.18)
            add_light(cx - offset, cy, "arena_l", color, radius, strength)
            add_light(cx + offset, cy, "arena_r", color, radius, strength)
        elif room.tag == "key":
            color, radius, strength = palette["objective"]
            add_light(cx, cy, "key", color, radius, strength)
        elif room.tag == "lock":
            color, radius, strength = palette["danger"]
            add_light(cx, cy, "lock", color, radius, strength)
        elif room.tag == "secret":
            color, radius, strength = palette["secret"]
            add_light(cx, cy, "secret", color, radius, strength)
        elif room.tag == "exit":
            color, radius, strength = palette["exit"]
            add_light(cx, cy, "exit", color, radius, strength)

        if area >= 120 and room.tag in {"combat", "arena"}:
            color, radius, strength = palette["combat" if room.tag == "combat" else "arena"]
            add_light(room.x + 2.5, room.y + 2.5, f"{room.id}_a", color, radius * 0.82, strength * 0.82)
            add_light(room.x + room.w - 2.5, room.y + room.h - 2.5, f"{room.id}_b", color, radius * 0.82, strength * 0.82)

    for door in generated_map.doors:
        if door.requires or door.kind == "locked":
            color, radius, strength = palette["danger"]
            add_light(door.x + 0.5, door.y + 0.5, f"door_{door.x}_{door.y}", color, radius * 0.9, strength * 0.8)
        elif door.kind == "secret":
            color, radius, strength = palette["secret"]
            add_light(door.x + 0.5, door.y + 0.5, f"secret_{door.x}_{door.y}", color, radius * 0.8, strength * 0.72)

    for entity in generated_map.entities:
        if entity.kind == "red_key":
            color, radius, strength = palette["objective"]
            add_light(entity.x + 0.5, entity.y + 0.5, f"key_{entity.x}_{entity.y}", color, radius * 0.82, strength * 0.76)
        elif entity.kind.startswith("weapon_"):
            color, radius, strength = palette["pickup"]
            add_light(entity.x + 0.5, entity.y + 0.5, f"pickup_{entity.x}_{entity.y}", color, radius * 0.72, strength * 0.64)
        elif entity.kind == "hourglass":
            add_light(entity.x + 0.5, entity.y + 0.5, f"focus_{entity.x}_{entity.y}", (0.42, 0.72, 0.96), 4.8, 0.68)

    start_room = next((room for room in generated_map.rooms if room.tag == "start"), None)
    if start_room is not None:
        color, radius, strength = palette["start"]
        add_light(start_room.center[0] + 0.5, start_room.center[1] + 0.5, "spawn_boost", color, radius * 1.1, strength * 1.08)

    max_lights = min(28, 10 + generated_map.config.room_count + level_number // 3)
    return lights[:max_lights]


def _generated_map_to_level(level_number, generated_map) -> Level:
    map_data = _build_generated_wall_map(generated_map)

    start_room = next((room for room in generated_map.rooms if room.tag == "start"), None)
    exit_room = next((room for room in generated_map.rooms if room.tag == "exit"), None)
    start_x, start_y = _room_nav_point(start_room) if start_room is not None else (1, 1)
    exit_x, exit_y = _room_special_point(exit_room, "exit_markers") if exit_room is not None else (start_x + 4, start_y + 4)

    raw_enemies: List[Tuple[str, float, float]] = []
    items: List[Tuple[str, float, float, int]] = []
    item_amounts = {
        "ammo_bullets": 22,
        "ammo_shells": 6,
        "ammo_cells": 4,
        "medkit": 25,
        "armor": 25,
        "hourglass": int(BULLET_TIME_PICKUP_CHARGE),
    }
    weapon_pickups = {
        "weapon_shotgun": 10,
        "weapon_machinegun": 30,
        "weapon_plasma": 8,
    }

    for entity in generated_map.entities:
        ex = float(entity.x) + 0.5
        ey = float(entity.y) + 0.5
        if "enemy" in entity.tags:
            raw_enemies.append((entity.kind, ex, ey))
            continue

        item_kind = entity.kind
        amount = item_amounts.get(item_kind)
        if item_kind in weapon_pickups:
            amount = weapon_pickups[item_kind]
        if item_kind == "red_key" or amount is None:
            continue
        items.append((item_kind, ex, ey, amount))

    enemy_cap = 16 + level_number * 6
    enemies = raw_enemies[:enemy_cap]
    light_sources = _build_generated_light_sources(generated_map, level_number)

    level_name = f"L{level_number + 1:02d} {generated_map.config.theme.upper()} SECTOR"
    return Level(
        name=level_name,
        map_data=map_data,
        player_start=(start_x + 0.5, start_y + 0.5),
        enemies=enemies,
        items=items,
        exit_pos=(exit_x + 0.5, exit_y + 0.5),
        theme=generated_map.config.theme,
        material_seed=generated_map.seed,
        light_sources=light_sources,
    )


def _room_nav_point(room) -> Tuple[int, int]:
    if room is None:
        return (1, 1)
    nav_point = room.metadata.get("nav_point")
    if isinstance(nav_point, list) and len(nav_point) == 2:
        return int(nav_point[0]), int(nav_point[1])
    return int(room.center[0]), int(room.center[1])


def _room_special_point(room, marker_name: str) -> Tuple[int, int]:
    if room is None:
        return (1, 1)
    marker_points = room.metadata.get("marker_points", {})
    if isinstance(marker_points, dict):
        points = marker_points.get(marker_name, [])
        if points:
            return int(points[0][0]), int(points[0][1])
    return _room_nav_point(room)
