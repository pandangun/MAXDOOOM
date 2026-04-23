from __future__ import annotations

import json
from pathlib import Path

from .types import GeneratedMap


def export_map_json(generated_map: GeneratedMap, path: str | Path) -> Path:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "seed": generated_map.seed,
        "candidate_index": generated_map.candidate_index,
        "theme": generated_map.config.theme,
        "difficulty": generated_map.config.difficulty,
        "score": generated_map.score,
        "metrics": generated_map.metrics,
        "messages": generated_map.messages,
        "config": {
            "width": generated_map.config.width,
            "height": generated_map.config.height,
            "room_count": generated_map.config.room_count,
            "candidate_count": generated_map.config.candidate_count,
        },
        "legend": {
            "#": "wall",
            "C": "cover_or_pillar",
            ".": "floor",
            "R": "raised_floor",
            "D": "locked_door",
            "S": "secret_door",
            "E": "exit",
        },
        "main_path": generated_map.main_path,
        "tiles": ["".join(row) for row in generated_map.tiles],
        "rooms": [
            {
                "id": room.id,
                "tag": room.tag,
                "branch": room.branch,
                "rect": {"x": room.x, "y": room.y, "w": room.w, "h": room.h},
                "center": list(room.center),
                "height_tag": room.height_tag,
                "template_id": room.metadata.get("template_id"),
                "template_transform": {
                    "rotation": room.metadata.get("template_rotation"),
                    "mirror_x": room.metadata.get("template_mirror_x"),
                },
                "metadata": room.metadata,
            }
            for room in generated_map.rooms
        ],
        "graph": {
            "nodes": [
                {
                    "id": node.id,
                    "tag": node.tag,
                    "branch": node.branch,
                    "anchor_id": node.anchor_id,
                    "height_tag": node.height_tag,
                    "metadata": node.metadata,
                }
                for node in generated_map.nodes
            ],
            "edges": [
                {
                    "a": edge.a,
                    "b": edge.b,
                    "kind": edge.kind,
                    "locked": edge.locked,
                    "secret": edge.secret,
                    "requires": edge.requires,
                    "metadata": edge.metadata,
                }
                for edge in generated_map.edges
            ],
        },
        "doors": [
            {
                "x": door.x,
                "y": door.y,
                "kind": door.kind,
                "room_a": door.room_a,
                "room_b": door.room_b,
                "requires": door.requires,
                "metadata": door.metadata,
            }
            for door in generated_map.doors
        ],
        "entities": [
            {
                "kind": entity.kind,
                "x": entity.x,
                "y": entity.y,
                "room_id": entity.room_id,
                "tags": entity.tags,
                "metadata": entity.metadata,
            }
            for entity in generated_map.entities
        ],
    }
    output_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return output_path
