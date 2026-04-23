from __future__ import annotations

from dataclasses import dataclass, field
from random import Random


PASSABLE_CHARS = {".", "M", "P", "R", "H", "K", "X"}
SOLID_CHARS = {"#", "C"}
MARKER_MAP = {
    "M": "spawn_markers",
    "P": "pickup_markers",
    "H": "secret_markers",
    "K": "key_markers",
    "X": "exit_markers",
    "R": "raised_markers",
}
SIDES = ("north", "east", "south", "west")


@dataclass(slots=True)
class RoomTemplate:
    id: str
    tag: str
    pattern: tuple[str, ...]
    door_anchors: dict[str, list[tuple[int, int]]] = field(default_factory=dict)
    weight: int = 1
    metadata: dict[str, object] = field(default_factory=dict)

    @property
    def width(self) -> int:
        return len(self.pattern[0])

    @property
    def height(self) -> int:
        return len(self.pattern)


@dataclass(slots=True)
class TemplateInstance:
    id: str
    tag: str
    pattern: tuple[str, ...]
    door_anchors: dict[str, list[tuple[int, int]]]
    rotation: int
    mirror_x: bool
    width: int
    height: int
    markers: dict[str, list[tuple[int, int]]]
    floor_cells: list[tuple[int, int]]
    cover_cells: list[tuple[int, int]]
    metadata: dict[str, object] = field(default_factory=dict)


def get_templates_for_tag(tag: str) -> list[RoomTemplate]:
    return ROOM_TEMPLATES[tag]


def instantiate_template(template: RoomTemplate, rotation: int = 0, mirror_x: bool = False) -> TemplateInstance:
    rows = [list(row) for row in template.pattern]
    if mirror_x:
        rows = [list(reversed(row)) for row in rows]
    for _ in range(rotation % 4):
        rows = rotate_rows(rows)

    pattern = tuple("".join(row) for row in rows)
    width = len(pattern[0])
    height = len(pattern)
    door_anchors: dict[str, list[tuple[int, int]]] = {side: [] for side in SIDES}
    for side, anchors in template.door_anchors.items():
        for x, y in anchors:
            tx, ty = transform_point(x, y, template.width, template.height, rotation, mirror_x)
            new_side = transform_side(side, rotation, mirror_x)
            door_anchors[new_side].append((tx, ty))

    markers = {name: [] for name in MARKER_MAP.values()}
    floor_cells: list[tuple[int, int]] = []
    cover_cells: list[tuple[int, int]] = []
    for y, row in enumerate(pattern):
        for x, char in enumerate(row):
            if char in PASSABLE_CHARS:
                floor_cells.append((x, y))
            elif char == "C":
                cover_cells.append((x, y))
            marker_name = MARKER_MAP.get(char)
            if marker_name is not None:
                markers[marker_name].append((x, y))

    validate_instance(template.id, pattern, door_anchors)
    return TemplateInstance(
        id=template.id,
        tag=template.tag,
        pattern=pattern,
        door_anchors=door_anchors,
        rotation=rotation % 4,
        mirror_x=mirror_x,
        width=width,
        height=height,
        markers=markers,
        floor_cells=floor_cells,
        cover_cells=cover_cells,
        metadata=dict(template.metadata),
    )


def choose_template_instance(
    tag: str,
    room_w: int,
    room_h: int,
    rng: Random,
    usage_counts: dict[str, int],
) -> TemplateInstance:
    templates = get_templates_for_tag(tag)
    template_order = sorted(
        templates,
        key=lambda tpl: rng.random() + tpl.weight * 0.2 - usage_counts.get(tpl.id, 0) * 0.9,
        reverse=True,
    )
    transforms = [(rotation, mirror_x) for rotation in range(4) for mirror_x in (False, True)]
    rng.shuffle(transforms)

    for template in template_order:
        for rotation, mirror_x in transforms:
            instance = instantiate_template(template, rotation=rotation, mirror_x=mirror_x)
            if room_w < instance.width or room_h < instance.height:
                continue
            usage_counts[template.id] = usage_counts.get(template.id, 0) + 1
            return instance
    raise ValueError(f"No fitting room template found for tag={tag} size={room_w}x{room_h}")


def rotate_rows(rows: list[list[str]]) -> list[list[str]]:
    height = len(rows)
    width = len(rows[0])
    return [[rows[height - 1 - y][x] for y in range(height)] for x in range(width)]


def transform_point(
    x: int,
    y: int,
    width: int,
    height: int,
    rotation: int,
    mirror_x: bool,
) -> tuple[int, int]:
    if mirror_x:
        x = width - 1 - x
    current_w = width
    current_h = height
    for _ in range(rotation % 4):
        x, y = current_h - 1 - y, x
        current_w, current_h = current_h, current_w
    return x, y


def transform_side(side: str, rotation: int, mirror_x: bool) -> str:
    if mirror_x:
        if side == "east":
            side = "west"
        elif side == "west":
            side = "east"
    for _ in range(rotation % 4):
        side = {"north": "east", "east": "south", "south": "west", "west": "north"}[side]
    return side


def validate_instance(template_id: str, pattern: tuple[str, ...], door_anchors: dict[str, list[tuple[int, int]]]) -> None:
    width = len(pattern[0])
    for row in pattern:
        if len(row) != width:
            raise ValueError(f"Template {template_id} has inconsistent row widths")
    for side in SIDES:
        if not door_anchors.get(side):
            raise ValueError(f"Template {template_id} is missing door anchors on {side}")
        for x, y in door_anchors[side]:
            if pattern[y][x] not in PASSABLE_CHARS:
                raise ValueError(f"Template {template_id} has non-passable door anchor at {(x, y)}")


def _pattern(*rows: str) -> tuple[str, ...]:
    width = len(rows[0])
    if any(len(row) != width for row in rows):
        raise ValueError("Template rows must have equal width")
    return rows


def _center_anchors(width: int, height: int) -> dict[str, list[tuple[int, int]]]:
    return {
        "north": [(width // 2, 1)],
        "south": [(width // 2, height - 2)],
        "west": [(1, height // 2)],
        "east": [(width - 2, height // 2)],
    }


def _template(id: str, tag: str, rows: tuple[str, ...], weight: int = 1) -> RoomTemplate:
    return RoomTemplate(
        id=id,
        tag=tag,
        pattern=rows,
        door_anchors=_center_anchors(len(rows[0]), len(rows)),
        weight=weight,
    )


ROOM_TEMPLATES: dict[str, list[RoomTemplate]] = {
    "start": [
        _template(
            "start_hub",
            "start",
            _pattern(
                "#######",
                "#.P.P.#",
                "#.....#",
                "#..R..#",
                "#.....#",
                "#.M...#",
                "#######",
            ),
        ),
        _template(
            "start_bunker",
            "start",
            _pattern(
                "#######",
                "#..P..#",
                "#.C.C.#",
                "#..R..#",
                "#.C.C.#",
                "#..M..#",
                "#######",
            ),
        ),
    ],
    "combat": [
        _template(
            "combat_pillars",
            "combat",
            _pattern(
                "#########",
                "#..M.M..#",
                "#.C...C.#",
                "#.......#",
                "#...R...#",
                "#.......#",
                "#.C...C.#",
                "#..P.P..#",
                "#########",
            ),
            weight=2,
        ),
        _template(
            "combat_fork",
            "combat",
            _pattern(
                "#########",
                "#...M...#",
                "#.###.C.#",
                "#...#...#",
                "#.......#",
                "#...#...#",
                "#.C.###.#",
                "#...P...#",
                "#########",
            ),
        ),
        _template(
            "combat_ring",
            "combat",
            _pattern(
                "#########",
                "#..MMM..#",
                "#.#####.#",
                "#.#...#.#",
                "#...P...#",
                "#.#...#.#",
                "#.#####.#",
                "#..M.M..#",
                "#########",
            ),
        ),
        _template(
            "combat_crates",
            "combat",
            _pattern(
                "#########",
                "#..C.C..#",
                "#...M...#",
                "#.C...C.#",
                "#...R...#",
                "#.C...C.#",
                "#...P...#",
                "#..C.C..#",
                "#########",
            ),
        ),
    ],
    "arena": [
        _template(
            "arena_basin",
            "arena",
            _pattern(
                "###########",
                "#....M....#",
                "#.........#",
                "#..CC.CC..#",
                "#.........#",
                "#....R....#",
                "#.........#",
                "#..CC.CC..#",
                "#.........#",
                "#....P....#",
                "###########",
            ),
            weight=2,
        ),
        _template(
            "arena_crossfire",
            "arena",
            _pattern(
                "###########",
                "#...M.M...#",
                "#.........#",
                "#..C...C..#",
                "#...###...#",
                "#.........#",
                "#...###...#",
                "#..C...C..#",
                "#.........#",
                "#...P.P...#",
                "###########",
            ),
        ),
        _template(
            "arena_runway",
            "arena",
            _pattern(
                "###########",
                "#....M....#",
                "#.#######.#",
                "#.........#",
                "#..C...C..#",
                "#....R....#",
                "#..C...C..#",
                "#.........#",
                "#.#######.#",
                "#....P....#",
                "###########",
            ),
        ),
    ],
    "key": [
        _template(
            "key_shrine",
            "key",
            _pattern(
                "#######",
                "#..P..#",
                "#.CCC.#",
                "#..K..#",
                "#.C.C.#",
                "#..M..#",
                "#######",
            ),
        ),
        _template(
            "key_gallery",
            "key",
            _pattern(
                "#######",
                "#.M.M.#",
                "#.....#",
                "#..K..#",
                "#.....#",
                "#.P.P.#",
                "#######",
            ),
        ),
    ],
    "lock": [
        _template(
            "lock_gate",
            "lock",
            _pattern(
                "#######",
                "#..P..#",
                "#.CCC.#",
                "#..R..#",
                "#.###.#",
                "#..M..#",
                "#######",
            ),
        ),
        _template(
            "lock_cross",
            "lock",
            _pattern(
                "#######",
                "#.M...#",
                "#.###.#",
                "#..R..#",
                "#.###.#",
                "#...P.#",
                "#######",
            ),
        ),
    ],
    "secret": [
        _template(
            "secret_cache",
            "secret",
            _pattern(
                "#######",
                "#.H.H.#",
                "#.....#",
                "#..R..#",
                "#.....#",
                "#.P.P.#",
                "#######",
            ),
        ),
        _template(
            "secret_vault",
            "secret",
            _pattern(
                "#######",
                "#..H..#",
                "#.###.#",
                "#..R..#",
                "#.###.#",
                "#..P..#",
                "#######",
            ),
        ),
        _template(
            "secret_altar",
            "secret",
            _pattern(
                "#######",
                "#.H.P.#",
                "#.C.C.#",
                "#..R..#",
                "#.C.C.#",
                "#.P.H.#",
                "#######",
            ),
        ),
    ],
    "exit": [
        _template(
            "exit_pad",
            "exit",
            _pattern(
                "#######",
                "#..M..#",
                "#.....#",
                "#..X..#",
                "#.....#",
                "#..P..#",
                "#######",
            ),
        ),
        _template(
            "exit_funnel",
            "exit",
            _pattern(
                "#######",
                "#.M.M.#",
                "#.C.C.#",
                "#..X..#",
                "#.C.C.#",
                "#.P.P.#",
                "#######",
            ),
        ),
    ],
}
