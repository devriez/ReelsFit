import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PIL import Image
from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication, QMessageBox

from reelsfit.ui import MainWindow


class WindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.source = self.folder / "photo.JPG"
        Image.new("RGB", (40, 30)).save(self.source)
        self.second = self.folder / "other" / "photo.webp"
        self.second.parent.mkdir()
        Image.new("RGB", (30, 40)).save(self.second)
        self.window = MainWindow()
        self.addCleanup(self.window.close)

    def test_selection_filters_and_deduplicates(self):
        text = self.folder / "notes.txt"
        text.touch()
        self.window.add_files([self.source, self.source, text, self.folder])
        self.assertEqual(self.window.files, [self.source])
        self.assertEqual(self.window.destination, self.folder)
        self.window.add_files([self.second])
        self.assertIsNone(self.window.destination)
        self.assertFalse(self.window.process_button.isEnabled())

    def test_manual_destination_survives_selection_changes(self):
        self.window.set_destination(self.second.parent)
        self.window.add_files([self.source])
        self.assertEqual(self.window.destination, self.second.parent)
        self.window.clear_files()
        self.assertFalse(self.window.process_button.isEnabled())
        self.assertEqual(self.window.destination, self.second.parent)

    @patch.object(QMessageBox, "warning")
    def test_batch_continues_after_corrupt_file(self, warning):
        broken = self.folder / "broken.png"
        broken.touch()
        self.window.add_files([broken, self.source, self.second])
        self.window.set_destination(self.folder)
        loop = QEventLoop()
        timer = QTimer()
        timer.timeout.connect(loop.quit)
        self.window.process_files()
        self.window.thread.finished.connect(loop.quit)
        self.assertFalse(self.window.destination_button.isEnabled())
        self.assertFalse(self.window.close())
        timer.start(15000)
        loop.exec()
        timer.stop()
        self.assertIsNone(self.window.thread)
        warning.assert_called_once()
        self.assertIn("broken.png", warning.call_args.args[2])
        self.assertTrue(self.window.process_button.isEnabled())
        self.assertEqual(self.window.progress.value(), 3)
        self.assertTrue((self.folder / "photo-reel.png").is_file())
        self.assertTrue((self.folder / "photo-reel-2.png").is_file())
