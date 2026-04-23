from __future__ import annotations

from random import Random

from .types import GraphEdge, GraphNode, MapGenConfig


MAIN_SEQUENCE = ["start", "combat", "combat", "key", "combat", "lock", "arena", "exit"]


def build_progression_graph(
    config: MapGenConfig, rng: Random
) -> tuple[list[GraphNode], list[GraphEdge], list[str]]:
    room_count = max(config.room_count, len(MAIN_SEQUENCE))
    nodes: list[GraphNode] = []
    edges: list[GraphEdge] = []
    main_path: list[str] = []

    for index, tag in enumerate(MAIN_SEQUENCE):
        node_id = f"main_{index}_{tag}"
        height_tag = "high" if tag == "arena" else "mid"
        nodes.append(
            GraphNode(
                id=node_id,
                tag=tag,
                branch="main",
                height_tag=height_tag,
                metadata={"main_index": index},
            )
        )
        main_path.append(node_id)

    for index in range(len(main_path) - 1):
        locked = index == 5
        edges.append(
            GraphEdge(
                a=main_path[index],
                b=main_path[index + 1],
                kind="progression",
                locked=locked,
                requires="red_key" if locked else None,
            )
        )

    extra_rooms = room_count - len(MAIN_SEQUENCE)
    branch_ids: list[str] = []
    branch_anchor_indices = [1, 2, 4, 5, 6]
    for branch_index in range(extra_rooms):
        anchor_idx = branch_anchor_indices[branch_index % len(branch_anchor_indices)]
        anchor_id = main_path[anchor_idx]
        node_id = f"branch_{branch_index}"
        branch_tag = "combat"
        if branch_index == extra_rooms - 1 and extra_rooms >= 3 and rng.random() < 0.3:
            branch_tag = "arena"
        nodes.append(
            GraphNode(
                id=node_id,
                tag=branch_tag,
                branch="branch",
                anchor_id=anchor_id,
                height_tag="mid",
                metadata={"branch_index": branch_index, "anchor_main_index": anchor_idx},
            )
        )
        edges.append(GraphEdge(a=anchor_id, b=node_id, kind="branch"))
        branch_ids.append(node_id)

    if config.allow_loops:
        if branch_ids:
            loop_target = main_path[3]
            if loop_target != nodes_by_id(nodes)[branch_ids[0]].anchor_id:
                edges.append(GraphEdge(a=branch_ids[0], b=loop_target, kind="loop"))
        else:
            edges.append(GraphEdge(a=main_path[1], b=main_path[3], kind="loop"))

    if config.include_secret:
        secret_anchor = main_path[4]
        secret_id = "secret_0"
        nodes.append(
            GraphNode(
                id=secret_id,
                tag="secret",
                branch="secret",
                anchor_id=secret_anchor,
                height_tag="low",
                metadata={"reward_bias": "weapon_or_armor"},
            )
        )
        edges.append(GraphEdge(a=secret_anchor, b=secret_id, kind="secret", secret=True))

    return nodes, edges, main_path


def nodes_by_id(nodes: list[GraphNode]) -> dict[str, GraphNode]:
    return {node.id: node for node in nodes}
