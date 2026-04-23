from __future__ import annotations

from random import Random

from .graph import build_progression_graph
from .layout import build_layout
from .populate import populate_map
from .types import CandidateSummary, GeneratedMap, MapGenConfig
from .validate import validate_map


def generate_candidate_map(
    config: MapGenConfig,
    seed: int | None = None,
    candidate_index: int = 0,
) -> GeneratedMap:
    candidate_seed = int(seed if seed is not None else config.seed + candidate_index * 1009)
    last_error = "unknown error"

    for attempt in range(config.retries_per_candidate):
        attempt_seed = candidate_seed + attempt * 7919
        rng = Random(attempt_seed)
        try:
            nodes, edges, main_path = build_progression_graph(config, rng)
            rooms, doors, tiles = build_layout(config, nodes, edges, main_path, rng)
            generated_map = GeneratedMap(
                config=config,
                seed=attempt_seed,
                candidate_index=candidate_index,
                nodes=nodes,
                edges=edges,
                rooms=rooms,
                doors=doors,
                entities=[],
                tiles=tiles,
                main_path=main_path,
                messages=[f"candidate_seed={candidate_seed}", f"attempt={attempt}"],
            )
            generated_map.entities = populate_map(generated_map, rng)
            valid, messages = validate_map(generated_map)
            generated_map.messages.extend(messages)
            if not valid:
                last_error = "; ".join(messages)
                continue
            generated_map.metrics = compute_metrics(generated_map)
            generated_map.score = score_map(generated_map.metrics)
            return generated_map
        except Exception as exc:  # pragma: no cover - failure path is useful for rerolls
            last_error = str(exc)

    raise RuntimeError(f"Failed to generate valid map for seed {candidate_seed}: {last_error}")


def generate_best_map(config: MapGenConfig) -> tuple[GeneratedMap, list[CandidateSummary]]:
    reports: list[CandidateSummary] = []
    best_map: GeneratedMap | None = None
    best_score = float("-inf")

    for index in range(config.candidate_count):
        candidate_seed = config.seed + index * 1009
        try:
            candidate_map = generate_candidate_map(config, seed=candidate_seed, candidate_index=index)
            reports.append(
                CandidateSummary(
                    index=index,
                    seed=candidate_map.seed,
                    valid=True,
                    score=candidate_map.score,
                    metrics=candidate_map.metrics,
                    messages=candidate_map.messages[-3:],
                )
            )
            if candidate_map.score > best_score:
                best_map = candidate_map
                best_score = candidate_map.score
        except Exception as exc:
            reports.append(
                CandidateSummary(
                    index=index,
                    seed=candidate_seed,
                    valid=False,
                    score=float("-inf"),
                    metrics={},
                    messages=[str(exc)],
                )
            )

    if best_map is None:
        raise RuntimeError("All candidate generations failed. Try a larger size or fewer rooms.")
    return best_map, reports


def compute_metrics(generated_map: GeneratedMap) -> dict[str, int | float | bool]:
    walkable_tiles = sum(tile in {".", "R", "D", "S", "E"} for row in generated_map.tiles for tile in row)
    branch_count = sum(room.branch == "branch" for room in generated_map.rooms)
    secret_count = sum(room.tag == "secret" for room in generated_map.rooms)
    loop_count = sum(edge.kind == "loop" for edge in generated_map.edges)
    locked_edges = sum(edge.locked for edge in generated_map.edges)
    arena_area = max(
        (int(room.metadata.get("room_floor_area", room.w * room.h)) for room in generated_map.rooms if room.tag == "arena"),
        default=0,
    )
    combat_area = sum(
        int(room.metadata.get("room_floor_area", room.w * room.h))
        for room in generated_map.rooms
        if room.tag in {"combat", "arena", "key", "lock"}
    )
    turn_count = count_main_path_turns(generated_map)
    enemy_count = sum("enemy" in entity.tags for entity in generated_map.entities)
    pickup_count = sum("pickup" in entity.tags for entity in generated_map.entities)
    template_ids = [str(room.metadata.get("template_id", "")) for room in generated_map.rooms]
    unique_templates = len({template_id for template_id in template_ids if template_id})
    combat_templates = {
        str(room.metadata.get("template_id", ""))
        for room in generated_map.rooms
        if room.tag == "combat" and room.metadata.get("template_id")
    }
    geometry_complexity = round(
        sum(float(room.metadata.get("template_shape_complexity", 0.0)) for room in generated_map.rooms), 2
    )
    distinctive_arenas = sum(
        1
        for room in generated_map.rooms
        if room.tag == "arena" and float(room.metadata.get("template_shape_complexity", 0.0)) >= 4.0
    )

    return {
        "rooms": len(generated_map.rooms),
        "branches": branch_count,
        "secrets": secret_count,
        "loops": loop_count,
        "locked_edges": locked_edges,
        "walkable_tiles": walkable_tiles,
        "arena_area": arena_area,
        "combat_area": combat_area,
        "main_path_length": len(generated_map.main_path),
        "main_path_turns": turn_count,
        "enemy_count": enemy_count,
        "pickup_count": pickup_count,
        "template_variety": unique_templates,
        "combat_template_variety": len(combat_templates),
        "geometry_complexity": geometry_complexity,
        "distinctive_arenas": distinctive_arenas,
    }


def count_main_path_turns(generated_map: GeneratedMap) -> int:
    room_lookup = {room.id: room for room in generated_map.rooms}
    centers = [room_lookup[room_id].metadata.get("sector") for room_id in generated_map.main_path if room_id in room_lookup]
    turns = 0
    previous_dir: tuple[int, int] | None = None
    for current, next_cell in zip(centers, centers[1:]):
        direction = (next_cell[0] - current[0], next_cell[1] - current[1])
        if previous_dir and direction != previous_dir:
            turns += 1
        previous_dir = direction
    return turns


def score_map(metrics: dict[str, int | float | bool]) -> float:
    score = 50.0
    score += float(metrics["loops"]) * 14.0
    score += float(metrics["branches"]) * 7.0
    score += float(metrics["secrets"]) * 12.0
    score += min(26.0, float(metrics["arena_area"]) / 8.0)
    score += min(24.0, float(metrics["combat_area"]) / 42.0)
    score += min(18.0, float(metrics["main_path_turns"]) * 3.5)
    score += min(16.0, float(metrics["walkable_tiles"]) / 48.0)
    score += min(12.0, float(metrics["enemy_count"]) * 0.8)
    score += min(18.0, float(metrics["template_variety"]) * 2.8)
    score += min(12.0, float(metrics["combat_template_variety"]) * 3.2)
    score += min(16.0, float(metrics["geometry_complexity"]) * 0.55)
    score += float(metrics["distinctive_arenas"]) * 8.0
    score += 8.0 if metrics["locked_edges"] else -12.0
    return round(score, 2)
