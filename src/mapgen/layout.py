from __future__ import annotations

import math
from random import Random

from .templates import PASSABLE_CHARS, SIDES, choose_template_instance
from .types import Door, GraphEdge, GraphNode, MapGenConfig, Room


ROOM_PROFILES: dict[str, dict[str, float | str | int | tuple[float, float]]] = {
    "start": {"w": (0.56, 0.72), "h": (0.56, 0.72), "height": "mid", "min_w": 6, "min_h": 6},
    "combat": {"w": (0.58, 0.8), "h": (0.58, 0.8), "height": "mid", "min_w": 8, "min_h": 8},
    "arena": {"w": (0.74, 0.92), "h": (0.72, 0.9), "height": "high", "min_w": 10, "min_h": 10},
    "key": {"w": (0.58, 0.76), "h": (0.58, 0.76), "height": "mid", "min_w": 7, "min_h": 7},
    "lock": {"w": (0.58, 0.74), "h": (0.58, 0.74), "height": "mid", "min_w": 7, "min_h": 7},
    "secret": {"w": (0.5, 0.64), "h": (0.5, 0.64), "height": "low", "min_w": 6, "min_h": 6},
    "exit": {"w": (0.58, 0.74), "h": (0.58, 0.74), "height": "mid", "min_w": 6, "min_h": 6},
}


def build_layout(
    config: MapGenConfig,
    nodes: list[GraphNode],
    edges: list[GraphEdge],
    main_path: list[str],
    rng: Random,
) -> tuple[list[Room], list[Door], list[list[str]]]:
    total_rooms = len(nodes)
    cols, rows = estimate_sector_grid(config, total_rooms)
    sector_cells = assign_sector_cells(nodes, edges, main_path, cols, rows, rng)
    rooms = build_rooms(config, nodes, sector_cells, cols, rows, rng)
    tiles = [["#" for _ in range(config.width)] for _ in range(config.height)]

    for room in rooms:
        carve_room_from_template(tiles, room)

    room_lookup = {room.id: room for room in rooms}
    doors: list[Door] = []
    for edge in edges:
        room_a = room_lookup[edge.a]
        room_b = room_lookup[edge.b]
        carve_connection(tiles, room_a, room_b, edge, doors, rng)

    exit_room = next(room for room in rooms if room.tag == "exit")
    ex, ey = room_special_point(exit_room, "exit_markers")
    tiles[ey][ex] = "E"

    return rooms, doors, tiles


def estimate_sector_grid(config: MapGenConfig, total_rooms: int) -> tuple[int, int]:
    max_cols = max(5, config.width // 10)
    max_rows = max(4, config.height // 10)
    cols = min(max_cols, max(5, math.ceil(math.sqrt(total_rooms * 1.9))))
    rows = min(max_rows, max(4, math.ceil(total_rooms / max(1, cols - 1)) + 1))

    while cols * rows < total_rooms + 4 and cols < max_cols:
        cols += 1
    while cols * rows < total_rooms + 4 and rows < max_rows:
        rows += 1

    if cols < 4 or rows < 4 or config.width // cols < 8 or config.height // rows < 8:
        raise ValueError(
            "Map size is too small for the requested room count. Increase width/height or lower rooms."
        )
    return cols, rows


def assign_sector_cells(
    nodes: list[GraphNode],
    edges: list[GraphEdge],
    main_path: list[str],
    cols: int,
    rows: int,
    rng: Random,
) -> dict[str, tuple[int, int]]:
    placements: dict[str, tuple[int, int]] = {}
    used: set[tuple[int, int]] = set()

    route = build_main_sector_path(cols, rows, len(main_path), rng)
    for room_id, cell in zip(main_path, route):
        placements[room_id] = cell
        used.add(cell)

    branch_nodes = [node for node in nodes if node.id not in placements]
    branch_nodes.sort(key=lambda node: (node.branch != "branch", node.tag != "secret"))

    for node in branch_nodes:
        if not node.anchor_id:
            raise ValueError(f"Node {node.id} is missing anchor placement data")
        anchor_cell = placements[node.anchor_id]
        candidates = [cell for cell in neighbor_cells(anchor_cell, cols, rows) if cell not in used]
        if not candidates:
            connected = {edge.a for edge in edges if edge.b == node.id} | {edge.b for edge in edges if edge.a == node.id}
            for connected_id in connected:
                if connected_id not in placements:
                    continue
                candidates.extend(
                    [
                        cell
                        for cell in neighbor_cells(placements[connected_id], cols, rows)
                        if cell not in used
                    ]
                )
        if not candidates:
            candidates = [(x, y) for y in range(rows) for x in range(cols) if (x, y) not in used]
        if not candidates:
            raise ValueError(f"Failed to place sector cell for {node.id}")

        candidates = sorted(
            set(candidates),
            key=lambda cell: sector_score(cell, anchor_cell, rows, node.branch, rng),
            reverse=True,
        )
        chosen = candidates[0]
        placements[node.id] = chosen
        used.add(chosen)

    return placements


def build_main_sector_path(cols: int, rows: int, length: int, rng: Random) -> list[tuple[int, int]]:
    start = (0, rows // 2)
    used = {start}
    path = [start]

    def ordered_neighbors(cell: tuple[int, int]) -> list[tuple[int, int]]:
        x, y = cell
        options: list[tuple[float, tuple[int, int]]] = []
        for dx, dy in ((1, 0), (0, -1), (0, 1), (-1, 0)):
            nx, ny = x + dx, y + dy
            next_cell = (nx, ny)
            if not (0 <= nx < cols and 0 <= ny < rows):
                continue
            if next_cell in used:
                continue
            score = nx * 3.0 - abs(ny - rows // 2) * 0.45 + rng.random()
            if dx < 0:
                score -= 2.75
            if dy != 0:
                score += 0.35
            options.append((score, next_cell))
        options.sort(key=lambda item: item[0], reverse=True)
        return [candidate for _, candidate in options]

    def dfs() -> bool:
        if len(path) == length:
            return True
        for next_cell in ordered_neighbors(path[-1]):
            used.add(next_cell)
            path.append(next_cell)
            if dfs():
                return True
            path.pop()
            used.remove(next_cell)
        return False

    if not dfs():
        raise ValueError("Failed to build a readable main path through the sector grid")
    return path


def sector_score(
    cell: tuple[int, int],
    anchor_cell: tuple[int, int],
    rows: int,
    branch: str,
    rng: Random,
) -> float:
    distance = abs(cell[0] - anchor_cell[0]) + abs(cell[1] - anchor_cell[1])
    center_bias = -abs(cell[1] - rows // 2) * 0.4
    edge_bias = cell[0] * 0.15
    secret_bias = 2.5 if branch == "secret" else 0.0
    if branch == "secret":
        edge_bias = -cell[0] * 0.08
        center_bias = -abs(cell[1] - rows // 2) * 0.2
    return distance * 2.0 + center_bias + edge_bias + secret_bias + rng.random() * 0.2


def neighbor_cells(cell: tuple[int, int], cols: int, rows: int) -> list[tuple[int, int]]:
    x, y = cell
    return [
        (nx, ny)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
        for nx, ny in [(x + dx, y + dy)]
        if 0 <= nx < cols and 0 <= ny < rows
    ]


def build_rooms(
    config: MapGenConfig,
    nodes: list[GraphNode],
    sector_cells: dict[str, tuple[int, int]],
    cols: int,
    rows: int,
    rng: Random,
) -> list[Room]:
    x_edges = [round(index * config.width / cols) for index in range(cols + 1)]
    y_edges = [round(index * config.height / rows) for index in range(rows + 1)]
    rooms: list[Room] = []
    template_usage: dict[str, int] = {}

    for node in nodes:
        sector_x, sector_y = sector_cells[node.id]
        left = x_edges[sector_x]
        right = x_edges[sector_x + 1] - 1
        top = y_edges[sector_y]
        bottom = y_edges[sector_y + 1] - 1
        cell_w = right - left
        cell_h = bottom - top
        profile = ROOM_PROFILES.get(node.tag, ROOM_PROFILES["combat"])
        min_w = max(int(profile["min_w"]), int(cell_w * profile["w"][0]))
        max_w = max(min_w, int(cell_w * profile["w"][1]))
        min_h = max(int(profile["min_h"]), int(cell_h * profile["h"][0]))
        max_h = max(min_h, int(cell_h * profile["h"][1]))
        # Compact generated levels keep only a one-tile buffer inside each
        # sector. The previous two-tile buffer forced oversized maps.
        max_room_w = cell_w - 2
        max_room_h = cell_h - 2
        if max_room_w < min_w or max_room_h < min_h:
            raise ValueError(f"Sector cell too small for room tag={node.tag}")
        w = rng.randint(min_w, min(max_w, max_room_w))
        h = rng.randint(min_h, min(max_h, max_room_h))

        if node.tag == "arena":
            w = min(max_room_w, max(w, int(cell_w * 0.84)))
            h = min(max_room_h, max(h, int(cell_h * 0.8)))

        room_left = left + rng.randint(1, max(1, cell_w - w - 1))
        room_top = top + rng.randint(1, max(1, cell_h - h - 1))
        template = choose_template_instance(node.tag, w, h, rng, template_usage)
        room = Room(
            id=node.id,
            tag=node.tag,
            x=room_left,
            y=room_top,
            w=w,
            h=h,
            branch=node.branch,
            height_tag=str(profile["height"]),
            metadata={
                **node.metadata,
                "sector": [sector_x, sector_y],
                "height_tag": str(profile["height"]),
                "template_id": template.id,
                "template_rotation": template.rotation,
                "template_mirror_x": template.mirror_x,
                "template_pattern": list(template.pattern),
                "template_size": [template.width, template.height],
                "template_local_anchors": {
                    side: [list(point) for point in template.door_anchors.get(side, [])] for side in SIDES
                },
                "template_local_markers": {
                    name: [list(point) for point in template.markers.get(name, [])]
                    for name in template.markers
                },
                "template_cover_cells": [list(point) for point in template.cover_cells],
                "template_floor_count": len(template.floor_cells),
                "template_cover_count": len(template.cover_cells),
                "template_shape_complexity": len(template.cover_cells) * 1.2 + len(template.markers.get("raised_markers", [])) * 0.8,
            },
        )
        rooms.append(room)

    return rooms


def carve_room_from_template(tiles: list[list[str]], room: Room) -> None:
    pattern = tuple(room.metadata["template_pattern"])
    template_w, template_h = room.metadata["template_size"]
    local_marker_map: dict[str, list[list[int]]] = room.metadata["template_local_markers"]
    local_anchor_map: dict[str, list[list[int]]] = room.metadata["template_local_anchors"]
    actual_floor_tiles: list[list[int]] = []
    actual_cover_tiles: list[list[int]] = []
    actual_raised_tiles: list[list[int]] = []
    actual_markers: dict[str, list[list[int]]] = {name: [] for name in local_marker_map}
    actual_anchors: dict[str, list[list[int]]] = {side: [] for side in SIDES}

    for local_y, row in enumerate(pattern):
        for local_x, char in enumerate(row):
            x0, y0, x1, y1 = scaled_cell_bounds(room, local_x, local_y, template_w, template_h)
            if x1 < x0 or y1 < y0:
                raise ValueError(f"Collapsed template cell in room {room.id} for template {room.metadata['template_id']}")
            if char == "C":
                fill_region(tiles, x0, y0, x1, y1, "C")
                extend_points(actual_cover_tiles, x0, y0, x1, y1)
            elif char in PASSABLE_CHARS:
                tile = "R" if char == "R" else "."
                fill_region(tiles, x0, y0, x1, y1, tile)
                extend_points(actual_floor_tiles, x0, y0, x1, y1)
                if char == "R":
                    extend_points(actual_raised_tiles, x0, y0, x1, y1)

    for marker_name, marker_points in local_marker_map.items():
        for local_x, local_y in marker_points:
            x0, y0, x1, y1 = scaled_cell_bounds(room, local_x, local_y, template_w, template_h)
            px, py = rect_center(x0, y0, x1, y1)
            actual_markers[marker_name].append([px, py])

    for side, anchor_points in local_anchor_map.items():
        for local_x, local_y in anchor_points:
            x0, y0, x1, y1 = scaled_cell_bounds(room, local_x, local_y, template_w, template_h)
            ax, ay = rect_center(x0, y0, x1, y1)
            if tiles[ay][ax] not in {".", "R"}:
                raise ValueError(
                    f"Template anchor does not land on a walkable tile in room {room.id} ({room.metadata['template_id']})"
                )
            actual_anchors[side].append([ax, ay])

    nav_point = nearest_point_to(actual_floor_tiles or [[room.center[0], room.center[1]]], list(room.center))
    room.metadata["floor_tiles"] = actual_floor_tiles
    room.metadata["cover_tiles"] = actual_cover_tiles
    room.metadata["raised_tiles"] = actual_raised_tiles
    room.metadata["door_anchors"] = actual_anchors
    room.metadata["nav_point"] = nav_point
    room.metadata["room_floor_area"] = len(actual_floor_tiles)
    room.metadata["room_cover_area"] = len(actual_cover_tiles)
    room.metadata["marker_points"] = actual_markers


def scaled_cell_bounds(
    room: Room, local_x: int, local_y: int, template_w: int, template_h: int
) -> tuple[int, int, int, int]:
    x0 = room.x + (local_x * room.w) // template_w
    y0 = room.y + (local_y * room.h) // template_h
    x1 = room.x + ((local_x + 1) * room.w) // template_w - 1
    y1 = room.y + ((local_y + 1) * room.h) // template_h - 1
    return x0, y0, x1, y1


def fill_region(tiles: list[list[str]], x0: int, y0: int, x1: int, y1: int, tile: str) -> None:
    for y in range(max(1, y0), min(len(tiles) - 1, y1 + 1)):
        for x in range(max(1, x0), min(len(tiles[0]) - 1, x1 + 1)):
            tiles[y][x] = tile


def extend_points(points: list[list[int]], x0: int, y0: int, x1: int, y1: int) -> None:
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            points.append([x, y])


def rect_center(x0: int, y0: int, x1: int, y1: int) -> tuple[int, int]:
    return (x0 + x1) // 2, (y0 + y1) // 2


def nearest_point_to(points: list[list[int]], target: list[int]) -> list[int]:
    return min(points, key=lambda point: abs(point[0] - target[0]) + abs(point[1] - target[1]))


def carve_connection(
    tiles: list[list[str]],
    room_a: Room,
    room_b: Room,
    edge: GraphEdge,
    doors: list[Door],
    rng: Random,
) -> None:
    start = doorway_point(room_a, room_access_point(room_b))
    end = doorway_point(room_b, room_access_point(room_a))
    horizontal_first = abs(end[0] - start[0]) >= abs(end[1] - start[1])
    if edge.kind == "secret":
        horizontal_first = rng.random() < 0.5

    bend_a = (end[0], start[1])
    bend_b = (start[0], end[1])
    bend = bend_a if horizontal_first else bend_b
    width = 2 if edge.secret else 3

    carve_segment(tiles, start, bend, width)
    carve_segment(tiles, bend, end, width)

    if edge.locked or edge.secret:
        gate_room, other_room = choose_gate_side(room_a, room_b, edge)
        gate_start = doorway_point(gate_room, room_access_point(other_room))
        door_x, door_y = one_step_toward(gate_start, room_access_point(other_room))
        horizontal = door_y == gate_start[1]
        paint_gate(
            tiles,
            door_x,
            door_y,
            width,
            horizontal=horizontal,
            tile="D" if edge.locked else "S",
        )
        doors.append(
            Door(
                x=door_x,
                y=door_y,
                kind="locked" if edge.locked else "secret",
                room_a=gate_room.id,
                room_b=other_room.id,
                requires=edge.requires,
                metadata={"edge_kind": edge.kind},
            )
        )


def room_access_point(room: Room) -> tuple[int, int]:
    point = room.metadata.get("nav_point")
    if isinstance(point, list) and len(point) == 2:
        return point[0], point[1]
    return room.center


def room_special_point(room: Room, marker_name: str) -> tuple[int, int]:
    marker_points = room.metadata.get("marker_points", {})
    points = marker_points.get(marker_name, []) if isinstance(marker_points, dict) else []
    if points:
        px, py = points[0]
        return px, py
    return room_access_point(room)


def dominant_side(origin: tuple[int, int], target: tuple[int, int]) -> str:
    dx = target[0] - origin[0]
    dy = target[1] - origin[1]
    if abs(dx) >= abs(dy):
        return "east" if dx >= 0 else "west"
    return "south" if dy >= 0 else "north"


def doorway_point(room: Room, target: tuple[int, int]) -> tuple[int, int]:
    anchors = room.metadata.get("door_anchors")
    if isinstance(anchors, dict):
        side = dominant_side(room_access_point(room), target)
        side_points = anchors.get(side) or []
        if side_points:
            best = min(side_points, key=lambda point: abs(point[0] - target[0]) + abs(point[1] - target[1]))
            return best[0], best[1]
        all_points = [point for points in anchors.values() for point in points]
        if all_points:
            best = min(all_points, key=lambda point: abs(point[0] - target[0]) + abs(point[1] - target[1]))
            return best[0], best[1]
    return room.center


def carve_segment(
    tiles: list[list[str]], start: tuple[int, int], end: tuple[int, int], width: int
) -> None:
    if start[0] != end[0] and start[1] != end[1]:
        raise ValueError("carve_segment only supports orthogonal segments")
    half = width // 2
    if start[0] == end[0]:
        x = start[0]
        y1, y2 = sorted((start[1], end[1]))
        for y in range(y1, y2 + 1):
            for offset in range(-half, half + 1):
                set_floor(tiles, x + offset, y)
    else:
        y = start[1]
        x1, x2 = sorted((start[0], end[0]))
        for x in range(x1, x2 + 1):
            for offset in range(-half, half + 1):
                set_floor(tiles, x, y + offset)


def set_floor(tiles: list[list[str]], x: int, y: int) -> None:
    if 1 <= y < len(tiles) - 1 and 1 <= x < len(tiles[0]) - 1:
        tiles[y][x] = "."


def one_step_toward(start: tuple[int, int], target: tuple[int, int]) -> tuple[int, int]:
    sx, sy = start
    tx, ty = target
    if abs(tx - sx) >= abs(ty - sy):
        return (sx + (1 if tx > sx else -1), sy)
    return (sx, sy + (1 if ty > sy else -1))


def paint_gate(
    tiles: list[list[str]], x: int, y: int, width: int, horizontal: bool, tile: str
) -> None:
    half = width // 2
    for offset in range(-half, half + 1):
        gx = x
        gy = y
        if horizontal:
            gy = y + offset
        else:
            gx = x + offset
        if 1 <= gy < len(tiles) - 1 and 1 <= gx < len(tiles[0]) - 1:
            tiles[gy][gx] = tile


def choose_gate_side(room_a: Room, room_b: Room, edge: GraphEdge) -> tuple[Room, Room]:
    if edge.locked:
        if room_a.tag == "lock":
            return room_a, room_b
        if room_b.tag == "lock":
            return room_b, room_a
    if edge.secret:
        if room_a.tag != "secret":
            return room_a, room_b
        return room_b, room_a
    return room_a, room_b
