from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(slots=True)
class IntensityRange:
    min: float
    max: float


@dataclass(slots=True)
class ThemeProfile:
    name: str
    brightness_shift: IntensityRange
    contrast_shift: IntensityRange
    saturation_shift: IntensityRange
    hue_shift_degrees: IntensityRange
    grime_strength: IntensityRange
    scratch_strength: IntensityRange
    edge_darkening: IntensityRange
    noise_strength: IntensityRange
    emissive_bias: float = 0.0
    color_bias: tuple[int, int, int] | None = None


@dataclass(slots=True)
class TextureGenConfig:
    root_dir: Path
    variants_per_texture: int = 5
    seed: int = 1337
    include_overlays: bool = True
    generate_contact_sheet: bool = True
    tile_preview_size: int = 96
    duplicate_threshold: float = 0.028
    max_attempts_per_variant: int = 10
    categories: tuple[str, ...] = ("walls", "floors", "ceilings", "doors")
    themes: tuple[str, ...] = ("techbase", "industrial", "hell", "sewer", "lab")
    enabled_variant_types: tuple[str, ...] = (
        "base_shift",
        "grime",
        "cracks",
        "edge_darkened",
        "noise",
        "emissive",
        "mixed",
    )
    base_texture_dir: Path = field(init=False)
    overlay_dir: Path = field(init=False)
    output_dir: Path = field(init=False)
    manifest_path: Path = field(init=False)
    contact_sheet_path: Path = field(init=False)

    def __post_init__(self) -> None:
        self.base_texture_dir = self.root_dir / "assets" / "textures" / "base"
        self.overlay_dir = self.root_dir / "assets" / "textures" / "overlays"
        self.output_dir = self.root_dir / "assets" / "textures" / "generated"
        self.manifest_path = self.output_dir / "manifest.json"
        self.contact_sheet_path = self.output_dir / "contact_sheet.png"


def default_theme_profiles() -> dict[str, ThemeProfile]:
    # Tune these ranges first if the generator becomes too subtle or too noisy.
    return {
        "techbase": ThemeProfile(
            name="techbase",
            brightness_shift=IntensityRange(0.95, 1.08),
            contrast_shift=IntensityRange(0.95, 1.18),
            saturation_shift=IntensityRange(0.92, 1.08),
            hue_shift_degrees=IntensityRange(-6.0, 6.0),
            grime_strength=IntensityRange(0.05, 0.18),
            scratch_strength=IntensityRange(0.08, 0.2),
            edge_darkening=IntensityRange(0.08, 0.16),
            noise_strength=IntensityRange(0.02, 0.07),
            emissive_bias=0.75,
            color_bias=(12, 18, 26),
        ),
        "industrial": ThemeProfile(
            name="industrial",
            brightness_shift=IntensityRange(0.9, 1.02),
            contrast_shift=IntensityRange(1.0, 1.2),
            saturation_shift=IntensityRange(0.9, 1.1),
            hue_shift_degrees=IntensityRange(-8.0, 8.0),
            grime_strength=IntensityRange(0.14, 0.32),
            scratch_strength=IntensityRange(0.12, 0.28),
            edge_darkening=IntensityRange(0.12, 0.22),
            noise_strength=IntensityRange(0.03, 0.08),
            emissive_bias=0.25,
            color_bias=(18, 12, 8),
        ),
        "hell": ThemeProfile(
            name="hell",
            brightness_shift=IntensityRange(0.82, 0.98),
            contrast_shift=IntensityRange(1.04, 1.24),
            saturation_shift=IntensityRange(0.96, 1.2),
            hue_shift_degrees=IntensityRange(-12.0, 12.0),
            grime_strength=IntensityRange(0.16, 0.34),
            scratch_strength=IntensityRange(0.14, 0.26),
            edge_darkening=IntensityRange(0.16, 0.28),
            noise_strength=IntensityRange(0.03, 0.08),
            emissive_bias=0.45,
            color_bias=(28, 6, 4),
        ),
        "sewer": ThemeProfile(
            name="sewer",
            brightness_shift=IntensityRange(0.82, 0.96),
            contrast_shift=IntensityRange(0.98, 1.16),
            saturation_shift=IntensityRange(0.94, 1.14),
            hue_shift_degrees=IntensityRange(-10.0, 10.0),
            grime_strength=IntensityRange(0.18, 0.36),
            scratch_strength=IntensityRange(0.05, 0.16),
            edge_darkening=IntensityRange(0.12, 0.24),
            noise_strength=IntensityRange(0.04, 0.09),
            emissive_bias=0.1,
            color_bias=(10, 20, 8),
        ),
        "lab": ThemeProfile(
            name="lab",
            brightness_shift=IntensityRange(0.96, 1.12),
            contrast_shift=IntensityRange(0.98, 1.14),
            saturation_shift=IntensityRange(0.88, 1.08),
            hue_shift_degrees=IntensityRange(-5.0, 5.0),
            grime_strength=IntensityRange(0.03, 0.12),
            scratch_strength=IntensityRange(0.04, 0.14),
            edge_darkening=IntensityRange(0.05, 0.14),
            noise_strength=IntensityRange(0.01, 0.05),
            emissive_bias=0.85,
            color_bias=(8, 18, 24),
        ),
    }
