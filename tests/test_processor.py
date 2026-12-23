import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PIL import Image, UnidentifiedImageError

from reelsfit.processor import prepare_for_reels


class ExportTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.source = self.folder / "sample.png"

    def test_landscape_fits_edge_to_edge_on_solid_background(self):
        image = Image.new("RGB", (200, 100), "red")
        image.paste("blue", (190, 0, 200, 100))
        image.save(self.source)
        output = prepare_for_reels(self.source, self.folder, "solid", (32, 48, 64))
        with Image.open(output) as result:
            self.assertEqual(
                (result.format, result.mode, result.size), ("PNG", "RGB", (1080, 1920))
            )
            self.assertEqual(result.getpixel((0, 0)), (32, 48, 64))
            self.assertEqual(result.getpixel((0, 690)), (255, 0, 0))
            self.assertEqual(result.getpixel((1079, 1229)), (0, 0, 255))
            self.assertLess(result.getpixel((0, 1230))[0], 32)

    def test_blurred_background_is_darker_than_foreground(self):
        Image.new("RGB", (80, 60), "white").save(self.source)
        with Image.open(prepare_for_reels(self.source, self.folder)) as result:
            self.assertEqual(result.getpixel((540, 960)), (255, 255, 255))
            self.assertTrue(150 < result.getpixel((540, 0))[0] < 165)

    def test_exif_rotation_precedes_fit(self):
        source = self.folder / "camera.jpg"
        exif = Image.Exif()
        exif[274] = 6
        Image.new("RGB", (200, 100), "red").save(source, exif=exif)
        with Image.open(prepare_for_reels(source, self.folder, "solid")) as result:
            self.assertGreater(result.getpixel((540, 0))[0], 240)
            self.assertLess(result.getpixel((0, 960))[0], 30)

    def test_transparency_is_flattened_on_white(self):
        Image.new("RGBA", (60, 60), (0, 0, 0, 0)).save(self.source)
        with Image.open(prepare_for_reels(self.source, self.folder, "solid")) as result:
            self.assertEqual(result.getpixel((540, 960)), (255, 255, 255))

    def test_existing_exports_and_source_are_preserved(self):
        Image.new("RGB", (60, 60), "green").save(self.source)
        original = self.source.read_bytes()
        existing = self.folder / "sample-reel.png"
        existing.write_bytes(b"previous")
        for number in (2, 3):
            result = prepare_for_reels(self.source, self.folder, "solid")
            self.assertEqual(result.name, f"sample-reel-{number}.png")
        self.assertEqual(existing.read_bytes(), b"previous")
        self.assertEqual(self.source.read_bytes(), original)

    def test_failed_write_leaves_no_partial_file(self):
        Image.new("RGB", (60, 60)).save(self.source)
        with patch.object(Image.Image, "save", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                prepare_for_reels(self.source, self.folder, "solid")
        self.assertEqual(list(self.folder.iterdir()), [self.source])

    def test_invalid_input_creates_no_export(self):
        self.source.write_bytes(b"invalid")
        with self.assertRaises(UnidentifiedImageError):
            prepare_for_reels(self.source, self.folder)
        with self.assertRaises(ValueError):
            prepare_for_reels(self.source, self.folder, "unknown")
        self.assertEqual(list(self.folder.iterdir()), [self.source])
