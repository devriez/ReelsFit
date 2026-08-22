"""Image processing used by Reels Photo Prep."""

from pathlib import Path

from PIL import Image, ImageEnhance, ImageFilter, ImageOps

CANVAS_SIZE = (1080, 1920)


def prepare_for_reels(
    source_path: Path,
    destination_dir: Path,
    background_style: str = "blur",
    background_color: tuple[int, int, int] = (20, 20, 20),
) -> Path:
    """Create a 1080×1920 PNG with an uncropped photo and selected backdrop."""
    with Image.open(source_path) as original:
        original = ImageOps.exif_transpose(original)
        if original.mode in ("RGBA", "LA") or (original.mode == "P" and "transparency" in original.info):
            flattened = Image.new("RGBA", original.size, (255, 255, 255, 255))
            flattened.alpha_composite(original.convert("RGBA"))
            original = flattened.convert("RGB")
        else:
            original = original.convert("RGB")

        if background_style == "solid":
            background = Image.new("RGB", CANVAS_SIZE, background_color)
        else:
            # The background fills the canvas, so cropping here is intentional and
            # invisible behind the complete foreground image.
            background = ImageOps.fit(original, CANVAS_SIZE, method=Image.Resampling.LANCZOS)
            background = background.filter(ImageFilter.GaussianBlur(radius=34))
            background = ImageEnhance.Brightness(background).enhance(0.62)

        foreground = ImageOps.contain(original, CANVAS_SIZE, method=Image.Resampling.LANCZOS)
        foreground = ImageEnhance.Contrast(foreground).enhance(1.03)
        foreground = ImageEnhance.Sharpness(foreground).enhance(1.08)
        x = (CANVAS_SIZE[0] - foreground.width) // 2
        y = (CANVAS_SIZE[1] - foreground.height) // 2

        result = background.convert("RGBA")
        shadow = Image.new("RGBA", CANVAS_SIZE, (0, 0, 0, 0))
        shadow_mask = Image.new("L", foreground.size, 70).filter(ImageFilter.GaussianBlur(radius=18))
        shadow_layer = Image.new("RGBA", foreground.size, (0, 0, 0, 0))
        shadow_layer.putalpha(shadow_mask)
        shadow.alpha_composite(shadow_layer, (x, y + 10))
        result.alpha_composite(shadow)
        result.alpha_composite(foreground.convert("RGBA"), (x, y))

        output_path = destination_dir / f"{source_path.stem}-reel.png"
        result.convert("RGB").save(output_path, "PNG", optimize=True)
        return output_path
