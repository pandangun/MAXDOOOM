from __future__ import annotations

import colorsys
import hashlib
import json
import math
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps, ImageStat

from .config import TextureGenConfig, ThemeProfile, default_theme_profiles


SUPPORTED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".tga"}


@dataclass(slots=True)
class TextureSource:
    path: Path
    category: str
    stem: str


@dataclass(slots=True)
class GenerationSummary:
    source_count: int
    output_count: int
    manifest_path: Path
    contact_sheet_path: Path | None
    created_dirs: list[Path]


def run_texture_generation(config: TextureGenConfig) -> GenerationSummary:
    rng = random.Random(config.seed)
    theme_profiles = default_theme_profiles()
    ensure_structure(config)
    sources = discover_sources(config)
    overlay_bank = load_overlay_bank(config.overlay_dir)

    manifest_records: list[dict[str, object]] = []
    preview_images: list[tuple[str, Image.Image]] = []
    output_count = 0
    created_dirs: set[Path] = set()

    for source in sources:
        base_image = load_base_texture(source.path)
        seen_signatures: list[tuple[float, ...]] = [image_signature(base_image)]
        per_source_index = 0

        for theme_name in config.themes:
            profile = theme_profiles[theme_name]
            for variant_number in range(config.variants_per_texture):
                best_candidate: Image.Image | None = None
                best_recipe: dict[str, object] | None = None

                for attempt in range(config.max_attempts_per_variant):
                    recipe = build_recipe(
                        rng=rng,
                        profile=profile,
                        category=source.category,
                        enabled_variant_types=config.enabled_variant_types,
                        include_overlays=config.include_overlays,
                        overlay_bank=overlay_bank,
                        variant_number=variant_number,
                    )
                    candidate = apply_recipe(base_image, recipe, profile, overlay_bank, rng)
                    signature = image_signature(candidate)
                    if is_duplicate(signature, seen_signatures, config.duplicate_threshold):
                        continue
                    best_candidate = candidate
                    best_recipe = recipe | {"signature": signature}
                    seen_signatures.append(signature)
                    break

                if best_candidate is None or best_recipe is None:
                    continue

                output_dir = config.output_dir / source.category / theme_name
                output_dir.mkdir(parents=True, exist_ok=True)
                created_dirs.add(output_dir)
                output_name = f"{source.stem}_{theme_name}_{per_source_index:03d}.png"
                output_path = output_dir / output_name
                best_candidate.save(output_path)
                output_count += 1
                per_source_index += 1

                manifest_records.append(
                    {
                        "generated_path": to_unix_path(output_path.relative_to(config.root_dir)),
                        "source_path": to_unix_path(source.path.relative_to(config.root_dir)),
                        "source_name": source.stem,
                        "category": source.category,
                        "theme_tags": [theme_name],
                        "variant_type": best_recipe["variant_type"],
                        "emissive": bool(best_recipe["emissive"]),
                        "recipe": serializable_recipe(best_recipe),
                        "hash": short_hash(best_candidate),
                    }
                )

                if len(preview_images) < 64:
                    preview_images.append((f"{source.stem}/{theme_name}", best_candidate.copy()))

    manifest = {
        "seed": config.seed,
        "variants_per_texture": config.variants_per_texture,
        "source_count": len(sources),
        "generated_count": output_count,
        "categories": list(config.categories),
        "themes": list(config.themes),
        "records": manifest_records,
    }
    config.output_dir.mkdir(parents=True, exist_ok=True)
    config.manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    contact_sheet_path: Path | None = None
    if config.generate_contact_sheet and preview_images:
        contact_sheet = build_contact_sheet(preview_images, config.tile_preview_size)
        contact_sheet.save(config.contact_sheet_path)
        contact_sheet_path = config.contact_sheet_path

    return GenerationSummary(
        source_count=len(sources),
        output_count=output_count,
        manifest_path=config.manifest_path,
        contact_sheet_path=contact_sheet_path,
        created_dirs=sorted(created_dirs),
    )


def ensure_structure(config: TextureGenConfig) -> None:
    for category in config.categories:
        (config.base_texture_dir / category).mkdir(parents=True, exist_ok=True)
    config.overlay_dir.mkdir(parents=True, exist_ok=True)
    config.output_dir.mkdir(parents=True, exist_ok=True)


def discover_sources(config: TextureGenConfig) -> list[TextureSource]:
    sources: list[TextureSource] = []
    for category in config.categories:
        category_dir = config.base_texture_dir / category
        for path in sorted(category_dir.iterdir()) if category_dir.exists() else []:
            if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS:
                sources.append(TextureSource(path=path, category=category, stem=path.stem))
    return sources


def load_base_texture(path: Path) -> Image.Image:
    image = Image.open(path).convert("RGBA")
    return image


def load_overlay_bank(overlay_dir: Path) -> dict[str, list[Image.Image]]:
    bank: dict[str, list[Image.Image]] = {"grime": [], "crack": [], "scratch": [], "generic": []}
    for path in sorted(overlay_dir.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            continue
        overlay = Image.open(path).convert("RGBA")
        name = path.stem.lower()
        if "grime" in name or "dirt" in name or "rust" in name:
            bank["grime"].append(overlay)
        elif "crack" in name:
            bank["crack"].append(overlay)
        elif "scratch" in name or "scrape" in name:
            bank["scratch"].append(overlay)
        else:
            bank["generic"].append(overlay)
    return bank


def build_recipe(
    rng: random.Random,
    profile: ThemeProfile,
    category: str,
    enabled_variant_types: tuple[str, ...],
    include_overlays: bool,
    overlay_bank: dict[str, list[Image.Image]],
    variant_number: int,
) -> dict[str, object]:
    variant_type = rng.choice(enabled_variant_types)
    brightness = random_range(rng, profile.brightness_shift.min, profile.brightness_shift.max)
    contrast = random_range(rng, profile.contrast_shift.min, profile.contrast_shift.max)
    saturation = random_range(rng, profile.saturation_shift.min, profile.saturation_shift.max)
    hue_shift = random_range(rng, profile.hue_shift_degrees.min, profile.hue_shift_degrees.max)
    grime_strength = random_range(rng, profile.grime_strength.min, profile.grime_strength.max)
    scratch_strength = random_range(rng, profile.scratch_strength.min, profile.scratch_strength.max)
    edge_darkening = random_range(rng, profile.edge_darkening.min, profile.edge_darkening.max)
    noise_strength = random_range(rng, profile.noise_strength.min, profile.noise_strength.max)

    enable_grime = bool(
        include_overlays
        and variant_type in {"grime", "mixed"}
        and (overlay_bank["grime"] or overlay_bank["generic"] or True)
    )
    enable_cracks = bool(
        include_overlays
        and variant_type in {"cracks", "mixed"}
        and (overlay_bank["crack"] or overlay_bank["scratch"] or True)
    )
    enable_noise = variant_type in {"noise", "mixed", "base_shift", "edge_darkened"}
    enable_edge = variant_type in {"edge_darkened", "mixed", "grime", "cracks"}
    emissive = should_emit(profile, category, variant_type, rng)

    return {
        "variant_type": variant_type,
        "brightness": brightness,
        "contrast": contrast,
        "saturation": saturation,
        "hue_shift": hue_shift,
        "grime_strength": grime_strength,
        "scratch_strength": scratch_strength,
        "edge_darkening": edge_darkening,
        "noise_strength": noise_strength,
        "enable_grime": enable_grime,
        "enable_cracks": enable_cracks,
        "enable_noise": enable_noise,
        "enable_edge": enable_edge,
        "emissive": emissive,
        "variant_number": variant_number,
    }


def apply_recipe(
    base_image: Image.Image,
    recipe: dict[str, object],
    profile: ThemeProfile,
    overlay_bank: dict[str, list[Image.Image]],
    rng: random.Random,
) -> Image.Image:
    image = base_image.copy()

    image = ImageEnhance.Brightness(image).enhance(float(recipe["brightness"]))
    image = ImageEnhance.Contrast(image).enhance(float(recipe["contrast"]))
    image = ImageEnhance.Color(image).enhance(float(recipe["saturation"]))
    image = shift_hue(image, float(recipe["hue_shift"]))

    if profile.color_bias is not None:
        image = tint_image(image, profile.color_bias, 0.03 + rng.random() * 0.03)

    if bool(recipe["enable_grime"]):
        image = apply_overlay_stack(
            image,
            overlay_bank=overlay_bank,
            overlay_type="grime",
            strength=float(recipe["grime_strength"]),
            rng=rng,
        )
    if bool(recipe["enable_cracks"]):
        image = apply_overlay_stack(
            image,
            overlay_bank=overlay_bank,
            overlay_type="crack",
            strength=float(recipe["scratch_strength"]),
            rng=rng,
        )
    if bool(recipe["enable_noise"]):
        image = add_subtle_noise(image, float(recipe["noise_strength"]), rng)
    if bool(recipe["enable_edge"]):
        image = darken_edges(image, float(recipe["edge_darkening"]))
    if bool(recipe["emissive"]):
        image = add_emissive_strip(image, profile, rng)

    image = pixel_stabilize(image)
    return image


def shift_hue(image: Image.Image, degrees: float) -> Image.Image:
    if abs(degrees) < 0.001:
        return image
    rgb = image.convert("RGBA")
    pixels = list(rgb.getdata())
    shifted = []
    hue_delta = degrees / 360.0
    for r, g, b, a in pixels:
        if a == 0:
            shifted.append((r, g, b, a))
            continue
        h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
        h = (h + hue_delta) % 1.0
        nr, ng, nb = colorsys.hsv_to_rgb(h, s, v)
        shifted.append((int(nr * 255), int(ng * 255), int(nb * 255), a))
    rgb.putdata(shifted)
    return rgb


def tint_image(image: Image.Image, color: tuple[int, int, int], strength: float) -> Image.Image:
    overlay = Image.new("RGBA", image.size, (*color, int(255 * max(0.0, min(1.0, strength)))))
    return ImageChops.add(image, overlay, scale=1.0, offset=0)


def apply_overlay_stack(
    image: Image.Image,
    overlay_bank: dict[str, list[Image.Image]],
    overlay_type: str,
    strength: float,
    rng: random.Random,
) -> Image.Image:
    overlay = choose_overlay(overlay_bank, overlay_type, rng, image.size)
    if overlay is None:
        overlay = procedural_overlay(image.size, overlay_type, rng)
    overlay = overlay.resize(image.size, Image.Resampling.NEAREST)
    alpha = int(255 * max(0.0, min(1.0, strength)))
    if overlay_type == "grime":
        tint = (50, 38, 28, alpha)
        colored = Image.new("RGBA", image.size, tint)
        mask = overlay.getchannel("A") if "A" in overlay.getbands() else overlay.convert("L")
        colored.putalpha(mask.point(lambda value: int(value * (alpha / 255.0))))
        return Image.alpha_composite(image, colored)
    tinted = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(tinted)
    mask = overlay.getchannel("A") if "A" in overlay.getbands() else overlay.convert("L")
    binary_mask = mask.point(lambda value: 255 if value > 72 else 0)
    draw.bitmap((0, 0), binary_mask, fill=(22, 18, 18, alpha))
    return Image.alpha_composite(image, tinted)


def choose_overlay(
    overlay_bank: dict[str, list[Image.Image]],
    overlay_type: str,
    rng: random.Random,
    size: tuple[int, int],
) -> Image.Image | None:
    candidates = overlay_bank.get(overlay_type, []) + overlay_bank.get("generic", [])
    if not candidates:
        return None
    overlay = rng.choice(candidates).copy()
    if rng.random() < 0.5:
        overlay = ImageOps.mirror(overlay)
    if rng.random() < 0.35:
        overlay = ImageOps.flip(overlay)
    return overlay.resize(size, Image.Resampling.NEAREST)


def procedural_overlay(size: tuple[int, int], overlay_type: str, rng: random.Random) -> Image.Image:
    width, height = size
    image = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)

    if overlay_type == "grime":
        for _ in range(max(12, (width * height) // 220)):
            x0 = rng.randint(0, width - 1)
            y0 = rng.randint(0, height - 1)
            radius = rng.randint(2, max(3, min(width, height) // 6))
            alpha = rng.randint(18, 70)
            draw.ellipse((x0, y0, x0 + radius, y0 + radius), fill=(30, 24, 18, alpha))
    else:
        for _ in range(max(8, (width * height) // 420)):
            x = rng.randint(0, width - 1)
            y = rng.randint(0, height - 1)
            length = rng.randint(max(4, width // 12), max(5, width // 4))
            angle = rng.choice((0, 15, -15, 45, -45))
            x2 = int(x + math.cos(math.radians(angle)) * length)
            y2 = int(y + math.sin(math.radians(angle)) * length)
            draw.line((x, y, x2, y2), fill=(255, 255, 255, rng.randint(40, 110)), width=1)
    return image


def add_subtle_noise(image: Image.Image, strength: float, rng: random.Random) -> Image.Image:
    if strength <= 0.0:
        return image
    pixels = list(image.getdata())
    amplitude = max(1, int(255 * strength))
    out = []
    for r, g, b, a in pixels:
        if a == 0:
            out.append((r, g, b, a))
            continue
        jitter = rng.randint(-amplitude, amplitude)
        out.append(
            (
                clamp255(r + jitter),
                clamp255(g + jitter),
                clamp255(b + jitter),
                a,
            )
        )
    result = Image.new("RGBA", image.size)
    result.putdata(out)
    return result


def darken_edges(image: Image.Image, strength: float) -> Image.Image:
    if strength <= 0.0:
        return image
    width, height = image.size
    vignette = Image.new("L", image.size, 255)
    draw = ImageDraw.Draw(vignette)
    edge_alpha = int(255 * max(0.0, min(1.0, strength)))
    for step in range(min(width, height) // 2):
        factor = step / max(1, min(width, height) / 2)
        shade = int(255 - edge_alpha * (1.0 - factor) ** 2)
        draw.rectangle((step, step, width - 1 - step, height - 1 - step), outline=shade)
    dark = Image.new("RGBA", image.size, (0, 0, 0, 255))
    dark.putalpha(ImageOps.invert(vignette))
    dark = dark.filter(ImageFilter.GaussianBlur(radius=max(1.0, min(width, height) / 22.0)))
    return Image.alpha_composite(image, dark)


def add_emissive_strip(image: Image.Image, profile: ThemeProfile, rng: random.Random) -> Image.Image:
    width, height = image.size
    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    horizontal = width >= height or rng.random() < 0.4
    if horizontal:
        y = rng.randint(height // 5, max(height // 5, height - height // 4))
        thickness = max(2, height // 12)
        color = emissive_color(profile.name)
        draw.rectangle((2, y, width - 3, min(height - 3, y + thickness)), fill=(*color, 110))
    else:
        x = rng.randint(width // 5, max(width // 5, width - width // 4))
        thickness = max(2, width // 12)
        color = emissive_color(profile.name)
        draw.rectangle((x, 2, min(width - 3, x + thickness), height - 3), fill=(*color, 110))
    overlay = overlay.filter(ImageFilter.GaussianBlur(radius=max(0.5, min(width, height) / 28.0)))
    return Image.alpha_composite(image, overlay)


def pixel_stabilize(image: Image.Image) -> Image.Image:
    # Keeps output sharp and retro instead of blurry.
    return image.filter(ImageFilter.MedianFilter(size=3))


def emissive_color(theme_name: str) -> tuple[int, int, int]:
    palette = {
        "techbase": (102, 190, 255),
        "industrial": (255, 188, 78),
        "hell": (255, 64, 42),
        "sewer": (102, 214, 120),
        "lab": (166, 245, 255),
    }
    return palette.get(theme_name, (180, 220, 255))


def image_signature(image: Image.Image) -> tuple[float, ...]:
    sample = image.convert("RGB").resize((12, 12), Image.Resampling.BILINEAR)
    stat = ImageStat.Stat(sample)
    means = [value / 255.0 for value in stat.mean]
    pixels = list(sample.getdata())
    signature = []
    for index in range(0, len(pixels), 4):
        r, g, b = pixels[index]
        signature.extend((r / 255.0, g / 255.0, b / 255.0))
    return tuple(means + signature)


def is_duplicate(signature: tuple[float, ...], seen: Iterable[tuple[float, ...]], threshold: float) -> bool:
    for other in seen:
        if signature_distance(signature, other) < threshold:
            return True
    return False


def signature_distance(a: tuple[float, ...], b: tuple[float, ...]) -> float:
    length = min(len(a), len(b))
    if length == 0:
        return 1.0
    total = 0.0
    for index in range(length):
        total += abs(a[index] - b[index])
    return total / length


def build_contact_sheet(preview_images: list[tuple[str, Image.Image]], tile_size: int) -> Image.Image:
    cols = min(4, max(1, math.ceil(math.sqrt(len(preview_images)))))
    rows = math.ceil(len(preview_images) / cols)
    label_height = 18
    canvas = Image.new("RGBA", (cols * tile_size, rows * (tile_size + label_height)), (18, 16, 16, 255))
    font = ImageFont.load_default()
    draw = ImageDraw.Draw(canvas)
    for index, (label, image) in enumerate(preview_images):
        col = index % cols
        row = index // cols
        thumb = image.copy().convert("RGBA").resize((tile_size, tile_size), Image.Resampling.NEAREST)
        x = col * tile_size
        y = row * (tile_size + label_height)
        canvas.alpha_composite(thumb, (x, y))
        draw.text((x + 4, y + tile_size + 2), label[:22], fill=(230, 220, 210, 255), font=font)
    return canvas


def serializable_recipe(recipe: dict[str, object]) -> dict[str, object]:
    cleaned = {}
    for key, value in recipe.items():
        if key == "signature":
            continue
        if isinstance(value, float):
            cleaned[key] = round(value, 5)
        else:
            cleaned[key] = value
    return cleaned


def random_range(rng: random.Random, low: float, high: float) -> float:
    return rng.uniform(low, high)


def should_emit(profile: ThemeProfile, category: str, variant_type: str, rng: random.Random) -> bool:
    if category not in {"walls", "doors"}:
        return False
    if variant_type not in {"emissive", "mixed", "base_shift"}:
        return False
    return rng.random() < profile.emissive_bias


def to_unix_path(path: Path) -> str:
    return path.as_posix()


def short_hash(image: Image.Image) -> str:
    return hashlib.sha1(image.tobytes()).hexdigest()[:12]


def clamp255(value: int) -> int:
    return 0 if value < 0 else 255 if value > 255 else value
