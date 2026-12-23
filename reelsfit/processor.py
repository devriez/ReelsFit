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
    if background_style not in {"solid", "blur"}:
        raise ValueError(f"Unknown background style: {background_style}")

    with Image.open(source_path) as source:
        original = _to_rgb(ImageOps.exif_transpose(source))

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
    # Blur the edges of the shadow on the canvas, including the area outside the photo.
    shadow = Image.new("L", CANVAS_SIZE)
    shadow.paste(70, (x, y + 10, x + foreground.width, y + 10 + foreground.height))
    background.paste((0, 0, 0), (0, 0, *CANVAS_SIZE), shadow.filter(ImageFilter.GaussianBlur(18)))
    background.paste(foreground, (x, y))
    return _save_png(background, destination_dir, source_path.stem)


def _to_rgb(image: Image.Image) -> Image.Image:
    """Composite transparent pixels over white before resizing."""
    if "A" in image.getbands() or "transparency" in image.info:
        flattened = Image.new("RGBA", image.size, "white")
        flattened.alpha_composite(image.convert("RGBA"))
        return flattened.convert("RGB")
    return image.convert("RGB")


def _save_png(image: Image.Image, directory: Path, stem: str) -> Path:
    """Reserve each name exclusively, even if another export is running."""
    path = directory / f"{stem}-reel.png"
    number = 2
    while True:
        try:
            output = path.open("xb")
        except FileExistsError:
            path = directory / f"{stem}-reel-{number}.png"
            number += 1
        else:
            break

    try:
        with output:
            image.save(output, "PNG", optimize=True)
    except Exception:
        path.unlink(missing_ok=True)
        raise
    return path
