from __future__ import annotations

from random import Random

from .types import Entity, GeneratedMap, Room


def populate_map(generated_map: GeneratedMap, rng: Random) -> list[Entity]:
    room_lookup = {room.id: room for room in generated_map.rooms}
    main_index = {room_id: index for index, room_id in enumerate(generated_map.main_path)}
    entities: list[Entity] = []

    for room in generated_map.rooms:
        stage = main_index.get(room.id, max(main_index.values(), default=0))
        if room.tag == "start":
            entities.extend(place_pickups(room, rng, ["ammo_bullets", "medkit"]))
            continue
        if room.tag == "secret":
            entities.extend(place_secret_rewards(room, rng))
            continue
        if room.tag == "key":
            key_x, key_y = special_point(room, "key_markers")
            entities.append(Entity(kind="red_key", x=key_x, y=key_y, room_id=room.id, tags=["objective"]))
        if room.tag == "exit":
            entities.extend(spawn_enemies(room, generated_map.config.difficulty, stage, rng, pressure_bias=0.6))
            continue

        pressure = pressure_for_room(room, stage, generated_map.config.difficulty)
        entities.extend(spawn_enemies(room, generated_map.config.difficulty, stage, rng, pressure_bias=pressure))
        entities.extend(place_support_items(room, generated_map.config.difficulty, stage, rng))

    add_progression_supplies(generated_map, entities, rng, room_lookup)
    return entities


def pressure_for_room(room: Room, stage: int, difficulty: int) -> float:
    base = 1.0 + difficulty * 0.22 + stage * 0.15
    if room.tag == "arena":
        return base + 1.15
    if room.tag == "lock":
        return base + 0.65
    if room.tag == "key":
        return base + 0.45
    return base


def spawn_enemies(
    room: Room, difficulty: int, stage: int, rng: Random, pressure_bias: float
) -> list[Entity]:
    area = int(room.metadata.get("room_floor_area", room.w * room.h))
    if room.tag not in {"combat", "arena", "key", "lock", "exit"}:
        return []
    base_count = max(1, int(area / 58 * pressure_bias))
    if room.tag == "arena":
        base_count += 2

    roster: list[str] = []
    for _ in range(base_count):
        roster.append(pick_enemy_type(room.tag, stage, difficulty, rng))

    positions = sample_positions(
        room,
        len(roster),
        rng,
        marker_names=["spawn_markers"],
        margin=3,
        avoid_center=True,
    )
    return [
        Entity(kind=enemy, x=px, y=py, room_id=room.id, tags=["enemy", room.tag], metadata={"stage": stage})
        for enemy, (px, py) in zip(roster, positions)
    ]


def pick_enemy_type(room_tag: str, stage: int, difficulty: int, rng: Random) -> str:
    roll = rng.random() + stage * 0.08 + difficulty * 0.06
    if room_tag == "arena" and roll > 1.45:
        return "spider"
    if roll > 1.22 and stage >= 3:
        return "octo"
    if roll > 1.12:
        return "octo"
    if roll > 0.8:
        return "trooper"
    return "imp"


def place_support_items(room: Room, difficulty: int, stage: int, rng: Random) -> list[Entity]:
    items: list[str] = []
    if room.tag in {"combat", "lock"}:
        items.append("ammo_bullets")
    if room.tag == "arena":
        items.extend(["ammo_shells", "medkit"])
        if difficulty >= 3 or stage % 2 == 0:
            items.append("hourglass")
    if room.tag == "key" and stage >= 3:
        items.append("armor")
    if room.tag == "lock" and difficulty >= 4 and stage >= 4:
        items.append("hourglass")
    if difficulty >= 3 and room.tag in {"lock", "arena"}:
        items.append("medkit")
    return place_pickups(room, rng, items)


def place_secret_rewards(room: Room, rng: Random) -> list[Entity]:
    reward_sets = [
        ["weapon_machinegun", "ammo_bullets", "hourglass"],
        ["weapon_plasma", "ammo_cells", "armor"],
        ["armor", "medkit", "ammo_bullets"],
        ["hourglass", "ammo_cells", "medkit"],
    ]
    reward_kinds = reward_sets[rng.randrange(len(reward_sets))]
    return place_pickups(room, rng, reward_kinds, marker_names=["secret_markers", "pickup_markers"])


def add_progression_supplies(
    generated_map: GeneratedMap,
    entities: list[Entity],
    rng: Random,
    room_lookup: dict[str, Room],
) -> None:
    main_rooms = [room_lookup[room_id] for room_id in generated_map.main_path if room_id in room_lookup]
    for current, upcoming in zip(main_rooms, main_rooms[1:]):
        if upcoming.tag in {"lock", "arena"}:
            entities.extend(place_pickups(current, rng, ["ammo_shells", "medkit"]))
        if upcoming.tag == "key":
            entities.extend(place_pickups(current, rng, ["ammo_bullets"]))


def place_pickups(
    room: Room,
    rng: Random,
    kinds: list[str],
    marker_names: list[str] | None = None,
) -> list[Entity]:
    if not kinds:
        return []
    positions = sample_positions(
        room,
        len(kinds),
        rng,
        marker_names=marker_names or ["pickup_markers"],
        margin=2,
        avoid_center=False,
    )
    return [
        Entity(kind=kind, x=px, y=py, room_id=room.id, tags=["pickup", room.tag])
        for kind, (px, py) in zip(kinds, positions)
    ]


def sample_positions(
    room: Room,
    count: int,
    rng: Random,
    marker_names: list[str] | None = None,
    margin: int = 2,
    avoid_center: bool = False,
) -> list[tuple[int, int]]:
    if count <= 0:
        return []

    positions: list[tuple[int, int]] = []
    center = special_point(room, "key_markers")
    attempts = 0
    marker_pool = marker_points(room, marker_names or [])
    floor_pool = floor_points(room, margin=margin)

    for point in marker_pool:
        if len(positions) >= count:
            break
        if avoid_center and abs(point[0] - center[0]) + abs(point[1] - center[1]) < 4:
            continue
        if any(abs(point[0] - px) + abs(point[1] - py) < 3 for px, py in positions):
            continue
        positions.append(point)

    while len(positions) < count and attempts < count * 60 and floor_pool:
        attempts += 1
        x, y = floor_pool[rng.randrange(len(floor_pool))]
        if avoid_center and abs(x - center[0]) + abs(y - center[1]) < 4:
            continue
        if any(abs(x - px) + abs(y - py) < 4 for px, py in positions):
            continue
        positions.append((x, y))

    while len(positions) < count:
        positions.append(center)

    return positions


def floor_points(room: Room, margin: int = 0) -> list[tuple[int, int]]:
    raw_points = room.metadata.get("floor_tiles", [])
    points = [
        (int(point[0]), int(point[1]))
        for point in raw_points
        if room.x + margin <= int(point[0]) < room.x + room.w - margin
        and room.y + margin <= int(point[1]) < room.y + room.h - margin
    ]
    return points or [(room.center[0], room.center[1])]


def marker_points(room: Room, marker_names: list[str]) -> list[tuple[int, int]]:
    marker_map = room.metadata.get("marker_points", {})
    if not isinstance(marker_map, dict):
        return []
    points: list[tuple[int, int]] = []
    for marker_name in marker_names:
        for point in marker_map.get(marker_name, []):
            points.append((int(point[0]), int(point[1])))
    return points


def special_point(room: Room, marker_name: str) -> tuple[int, int]:
    points = marker_points(room, [marker_name])
    if points:
        return points[0]
    nav_point = room.metadata.get("nav_point")
    if isinstance(nav_point, list) and len(nav_point) == 2:
        return int(nav_point[0]), int(nav_point[1])
    return room.center
