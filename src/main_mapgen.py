from __future__ import annotations

import argparse
from pathlib import Path
from random import randint

from src.mapgen import MapGenConfig, generate_best_map
from src.mapgen.debug import save_preview, show_preview
from src.mapgen.exporter import export_map_json


SIZE_PRESETS = {
    "small": (84, 60),
    "medium": (96, 72),
    "large": (120, 84),
    "huge": (144, 96),
}


def main() -> None:
    args = parse_args()
    seed = args.seed if args.seed is not None else randint(1000, 999999)
    width, height = resolve_size(args.size, args.width, args.height)

    config = MapGenConfig(
        seed=seed,
        width=width,
        height=height,
        theme=args.theme,
        difficulty=args.difficulty,
        room_count=args.rooms,
        candidate_count=args.candidates,
        preview_scale=args.scale,
    )

    best_map, reports = generate_best_map(config)
    print_summary(config, best_map, reports)

    output_path = export_map_json(best_map, args.out)
    print(f"\nExported JSON: {output_path}")

    if args.save_preview is not None:
        preview_path = save_preview(best_map, args.save_preview, config.preview_scale)
        print(f"Saved preview: {preview_path}")

    if args.preview:
        show_preview(best_map, config.preview_scale, f"MapGen Preview - seed {best_map.seed}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Procedural Doom-style map generator")
    parser.add_argument("--seed", type=int, default=None, help="Base seed. Random if omitted.")
    parser.add_argument("--size", choices=sorted(SIZE_PRESETS), default="medium", help="Map size preset")
    parser.add_argument("--width", type=int, default=None, help="Override width in tiles")
    parser.add_argument("--height", type=int, default=None, help="Override height in tiles")
    parser.add_argument("--theme", type=str, default="techbase", help="Theme tag used for palette and export metadata")
    parser.add_argument("--difficulty", type=int, default=2, help="1-5 difficulty scale")
    parser.add_argument("--rooms", type=int, default=10, help="Target major room count")
    parser.add_argument("--candidates", type=int, default=6, help="How many candidate seeds to score")
    parser.add_argument("--scale", type=int, default=10, help="Debug preview scale factor")
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("generated_maps") / "generated_map.json",
        help="JSON export path",
    )
    parser.add_argument(
        "--save-preview",
        nargs="?",
        const=str(Path("generated_maps") / "generated_map_preview.png"),
        default=None,
        help="Save preview image to file",
    )
    parser.add_argument("--preview", action="store_true", help="Open a pygame preview window")
    return parser.parse_args()


def resolve_size(size_name: str, width: int | None, height: int | None) -> tuple[int, int]:
    base_width, base_height = SIZE_PRESETS[size_name]
    return (width or base_width, height or base_height)


def print_summary(config: MapGenConfig, best_map, reports) -> None:
    print("Procedural Doom-style map generation")
    print(
        f"seed={config.seed} size={config.width}x{config.height} theme={config.theme} "
        f"difficulty={config.difficulty} rooms={config.room_count} candidates={config.candidate_count}"
    )
    print("\nCandidates:")
    for report in reports:
        status = "OK " if report.valid else "BAD"
        score_text = f"{report.score:6.2f}" if report.valid else "  n/a "
        loops = report.metrics.get("loops", "-")
        branches = report.metrics.get("branches", "-")
        walkable = report.metrics.get("walkable_tiles", "-")
        print(
            f"  [{status}] idx={report.index:02d} seed={report.seed:<8} "
            f"score={score_text} loops={loops} branches={branches} walkable={walkable}"
        )
        if report.messages:
            print(f"       note: {report.messages[-1]}")

    print("\nBest candidate:")
    print(f"  seed={best_map.seed}")
    print(f"  score={best_map.score}")
    print(f"  metrics={best_map.metrics}")
    print("  templates:")
    for room in best_map.rooms:
        template_id = room.metadata.get("template_id", "n/a")
        rotation = room.metadata.get("template_rotation", 0)
        mirror = room.metadata.get("template_mirror_x", False)
        print(
            f"    {room.id:<18} tag={room.tag:<7} template={template_id:<18} "
            f"rot={rotation} mirror={mirror}"
        )


if __name__ == "__main__":
    main()
