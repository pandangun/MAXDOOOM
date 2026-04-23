from __future__ import annotations

from collections import deque

from .types import GeneratedMap, GraphEdge, Room


PASSABLE_ALWAYS = {".", "E", "R"}


def validate_map(generated_map: GeneratedMap) -> tuple[bool, list[str]]:
    messages: list[str] = []
    valid = True

    overlap_ok, overlap_messages = validate_room_overlap(generated_map.rooms)
    valid &= overlap_ok
    messages.extend(overlap_messages)

    graph_ok, graph_messages = validate_progression_graph(generated_map)
    valid &= graph_ok
    messages.extend(graph_messages)

    tile_ok, tile_messages = validate_tile_reachability(generated_map)
    valid &= tile_ok
    messages.extend(tile_messages)

    combat_ok, combat_messages = validate_combat_space(generated_map.rooms)
    valid &= combat_ok
    messages.extend(combat_messages)

    if valid:
        messages.append("Validation passed")
    return valid, messages


def validate_room_overlap(rooms: list[Room]) -> tuple[bool, list[str]]:
    messages: list[str] = []
    for index, room_a in enumerate(rooms):
        for room_b in rooms[index + 1 :]:
            separated = (
                room_a.x + room_a.w <= room_b.x
                or room_b.x + room_b.w <= room_a.x
                or room_a.y + room_a.h <= room_b.y
                or room_b.y + room_b.h <= room_a.y
            )
            if not separated:
                messages.append(f"Overlap detected between {room_a.id} and {room_b.id}")
                return False, messages
    return True, messages


def validate_progression_graph(generated_map: GeneratedMap) -> tuple[bool, list[str]]:
    room_lookup = {room.id: room for room in generated_map.rooms}
    start_id = next(room.id for room in generated_map.rooms if room.tag == "start")
    key_id = next(room.id for room in generated_map.rooms if room.tag == "key")
    lock_id = next(room.id for room in generated_map.rooms if room.tag == "lock")
    exit_id = next(room.id for room in generated_map.rooms if room.tag == "exit")
    secret_ids = {room.id for room in generated_map.rooms if room.tag == "secret"}

    messages: list[str] = []
    valid = True

    closed_reachable = graph_reachable(start_id, generated_map.edges, allow_locked=False, allow_secret=False)
    if key_id not in closed_reachable:
        valid = False
        messages.append("Progression error: start cannot reach key")
    if lock_id not in closed_reachable:
        valid = False
        messages.append("Progression error: key path does not lead back toward the lock room")
    if exit_id in closed_reachable:
        valid = False
        messages.append("Progression error: exit is reachable before the locked gate is opened")

    open_reachable = graph_reachable(start_id, generated_map.edges, allow_locked=True, allow_secret=False)
    required_ids = {room.id for room in generated_map.rooms if room.id not in secret_ids}
    if not required_ids.issubset(open_reachable):
        valid = False
        missing = sorted(required_ids - open_reachable)
        messages.append(f"Progression error: required rooms are unreachable after unlocking: {missing}")

    if secret_ids:
        secret_reachable = graph_reachable(
            start_id, generated_map.edges, allow_locked=True, allow_secret=True
        )
        if not secret_ids.issubset(secret_reachable):
            valid = False
            messages.append("Secret rooms were generated but cannot be reached through the secret path")

    return valid, messages


def graph_reachable(
    start_id: str,
    edges: list[GraphEdge],
    allow_locked: bool,
    allow_secret: bool,
) -> set[str]:
    adjacency: dict[str, list[str]] = {}
    for edge in edges:
        if edge.locked and not allow_locked:
            continue
        if edge.secret and not allow_secret:
            continue
        adjacency.setdefault(edge.a, []).append(edge.b)
        adjacency.setdefault(edge.b, []).append(edge.a)

    visited = {start_id}
    queue = deque([start_id])
    while queue:
        current = queue.popleft()
        for neighbor in adjacency.get(current, []):
            if neighbor in visited:
                continue
            visited.add(neighbor)
            queue.append(neighbor)
    return visited


def validate_tile_reachability(generated_map: GeneratedMap) -> tuple[bool, list[str]]:
    room_lookup = {room.id: room for room in generated_map.rooms}
    start_room = next(room for room in generated_map.rooms if room.tag == "start")
    key_room = next(room for room in generated_map.rooms if room.tag == "key")
    exit_room = next(room for room in generated_map.rooms if room.tag == "exit")
    secret_rooms = [room for room in generated_map.rooms if room.tag == "secret"]
    messages: list[str] = []
    valid = True

    start_point = room_nav_point(start_room)
    key_point = room_special_point(key_room, "key_markers")
    exit_point = room_special_point(exit_room, "exit_markers")

    closed = bfs_tiles(generated_map.tiles, start_point, allow_locked=False, allow_secret=False)
    if key_point not in closed:
        valid = False
        messages.append("Tile validation failed: key room is not walkable from the start")
    if exit_point in closed:
        valid = False
        messages.append("Tile validation failed: exit path bypasses the locked gate")

    opened = bfs_tiles(generated_map.tiles, start_point, allow_locked=True, allow_secret=False)
    for room in generated_map.rooms:
        if room.tag == "secret":
            continue
        if room_nav_point(room) not in opened:
            valid = False
            messages.append(f"Tile validation failed: room {room.id} is isolated on the walk mesh")

    if secret_rooms:
        secret_opened = bfs_tiles(
            generated_map.tiles, start_point, allow_locked=True, allow_secret=True
        )
        for room in secret_rooms:
            if room_nav_point(room) not in secret_opened:
                valid = False
                messages.append(f"Tile validation failed: secret room {room.id} has no real access path")

    return valid, messages


def bfs_tiles(
    tiles: list[list[str]],
    start: tuple[int, int],
    allow_locked: bool,
    allow_secret: bool,
) -> set[tuple[int, int]]:
    width = len(tiles[0])
    height = len(tiles)
    visited = {start}
    queue = deque([start])
    while queue:
        x, y = queue.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if not (0 <= nx < width and 0 <= ny < height):
                continue
            if (nx, ny) in visited:
                continue
            tile = tiles[ny][nx]
            if tile in {"#", "C"}:
                continue
            if tile == "D" and not allow_locked:
                continue
            if tile == "S" and not allow_secret:
                continue
            visited.add((nx, ny))
            queue.append((nx, ny))
    return visited


def validate_combat_space(rooms: list[Room]) -> tuple[bool, list[str]]:
    messages: list[str] = []
    for room in rooms:
        area = int(room.metadata.get("room_floor_area", room.w * room.h))
        if room.tag in {"combat", "key", "lock"} and area < 42:
            messages.append(f"Combat space too small in {room.id}")
            return False, messages
        if room.tag == "arena" and area < 80:
            messages.append(f"Arena room too small in {room.id}")
            return False, messages
    return True, messages


def room_nav_point(room: Room) -> tuple[int, int]:
    point = room.metadata.get("nav_point")
    if isinstance(point, list) and len(point) == 2:
        return int(point[0]), int(point[1])
    return room.center


def room_special_point(room: Room, marker_name: str) -> tuple[int, int]:
    marker_map = room.metadata.get("marker_points", {})
    if isinstance(marker_map, dict):
        points = marker_map.get(marker_name, [])
        if points:
            return int(points[0][0]), int(points[0][1])
    return room_nav_point(room)
