from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class MapGenConfig:
    # Main tuning knobs: these are the inputs you are expected to tweak often.
    seed: int = 1337
    width: int = 96
    height: int = 72
    theme: str = "techbase"
    difficulty: int = 2
    room_count: int = 10
    candidate_count: int = 6
    retries_per_candidate: int = 18
    preview_scale: int = 10
    include_secret: bool = True
    allow_loops: bool = True


@dataclass(slots=True)
class GraphNode:
    id: str
    tag: str
    branch: str = "main"
    anchor_id: str | None = None
    height_tag: str = "mid"
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class GraphEdge:
    a: str
    b: str
    kind: str = "progression"
    locked: bool = False
    secret: bool = False
    requires: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class Room:
    id: str
    tag: str
    x: int
    y: int
    w: int
    h: int
    branch: str = "main"
    height_tag: str = "mid"
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def center(self) -> tuple[int, int]:
        return (self.x + self.w // 2, self.y + self.h // 2)


@dataclass(slots=True)
class Door:
    x: int
    y: int
    kind: str
    room_a: str
    room_b: str
    requires: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class Entity:
    kind: str
    x: int
    y: int
    room_id: str
    tags: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class GeneratedMap:
    config: MapGenConfig
    seed: int
    candidate_index: int
    nodes: list[GraphNode]
    edges: list[GraphEdge]
    rooms: list[Room]
    doors: list[Door]
    entities: list[Entity]
    tiles: list[list[str]]
    main_path: list[str]
    metrics: dict[str, Any] = field(default_factory=dict)
    score: float = 0.0
    messages: list[str] = field(default_factory=list)


@dataclass(slots=True)
class CandidateSummary:
    index: int
    seed: int
    valid: bool
    score: float
    metrics: dict[str, Any] = field(default_factory=dict)
    messages: list[str] = field(default_factory=list)
