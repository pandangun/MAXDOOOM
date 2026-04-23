from __future__ import annotations

import argparse
from pathlib import Path

from src.texturegen import TextureGenConfig, run_texture_generation


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Standalone Doom-style texture variation pipeline")
    parser.add_argument("--root", type=Path, default=Path("."), help="Project root")
    parser.add_argument("--variants", type=int, default=5, help="Variants per source texture per theme")
    parser.add_argument("--seed", type=int, default=1337, help="Random seed")
    parser.add_argument(
        "--themes",
        nargs="+",
        default=["techbase", "industrial", "hell", "sewer", "lab"],
        help="Themes to generate",
    )
    parser.add_argument(
        "--categories",
        nargs="+",
        default=["walls", "floors", "ceilings", "doors"],
        help="Texture categories to scan under assets/textures/base",
    )
    parser.add_argument("--no-overlays", action="store_true", help="Disable grime/crack overlay passes")
    parser.add_argument("--no-contact-sheet", action="store_true", help="Disable contact sheet preview")
    parser.add_argument("--preview-size", type=int, default=96, help="Contact sheet thumbnail size")
    parser.add_argument(
        "--duplicate-threshold",
        type=float,
        default=0.028,
        help="Lower = stricter duplicate rejection",
    )
    parser.add_argument(
        "--max-attempts",
        type=int,
        default=10,
        help="Attempts per requested variant before giving up",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    config = TextureGenConfig(
        root_dir=args.root.resolve(),
        variants_per_texture=args.variants,
        seed=args.seed,
        include_overlays=not args.no_overlays,
        generate_contact_sheet=not args.no_contact_sheet,
        tile_preview_size=args.preview_size,
        duplicate_threshold=args.duplicate_threshold,
        max_attempts_per_variant=args.max_attempts,
        categories=tuple(args.categories),
        themes=tuple(args.themes),
    )
    summary = run_texture_generation(config)

    print("Texture variation pipeline complete")
    print(f"  source textures: {summary.source_count}")
    print(f"  generated textures: {summary.output_count}")
    print(f"  manifest: {summary.manifest_path}")
    if summary.contact_sheet_path is not None:
        print(f"  contact sheet: {summary.contact_sheet_path}")
    if summary.created_dirs:
        print("  output directories:")
        for path in summary.created_dirs:
            print(f"    {path}")
    else:
        print("  no textures generated; add base textures under assets/textures/base/<category>/")


if __name__ == "__main__":
    main()
