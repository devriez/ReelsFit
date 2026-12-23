"""Reels Photo Prep — local macOS desktop application."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QSettings, QThread, Signal, Slot
from PySide6.QtGui import QCloseEvent, QColor, QDragEnterEvent, QDragMoveEvent, QDropEvent
from PySide6.QtWidgets import (
    QApplication,
    QColorDialog,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .worker import ProcessingWorker

SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
BACKGROUND_OPTIONS = {
    "Blurred Photo": ("blur", None),
    "Black": ("solid", (18, 18, 18)),
    "White": ("solid", (255, 255, 255)),
    "Warm Beige": ("solid", (235, 226, 212)),
    "Light Gray": ("solid", (226, 228, 232)),
    "Soft Pink": ("solid", (244, 221, 224)),
    "Sky Blue": ("solid", (218, 232, 244)),
    "Sage Green": ("solid", (220, 231, 220)),
}
CUSTOM_COLOR_KEY = "custom_background_color"


class DropList(QListWidget):
    files_dropped = Signal(list)

    def __init__(self) -> None:
        super().__init__()
        self.setAcceptDrops(True)
        self.setMinimumHeight(220)
        self.setStyleSheet(
            "QListWidget { border: 2px dashed #9aa6b2; border-radius: 12px; padding: 12px; }"
        )

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dragMoveEvent(self, event: QDragMoveEvent) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:
        paths = [Path(url.toLocalFile()) for url in event.mimeData().urls() if url.isLocalFile()]
        self.files_dropped.emit(paths)
        event.acceptProposedAction()


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.files: list[Path] = []
        self.destination: Path | None = None
        self.thread: QThread | None = None
        self.worker: ProcessingWorker | None = None
        self.background_style = "blur"
        self.background_color = (18, 18, 18)
        self.settings = QSettings("Reels Photo Prep", "Reels Photo Prep")
        self.destination_locked = False

        self.setWindowTitle("Reels Photo Prep")
        self.setMinimumSize(620, 580)
        self._build_ui()

    def _build_ui(self) -> None:
        central = QWidget()
        layout = QVBoxLayout(central)
        layout.setContentsMargins(28, 28, 28, 28)
        layout.setSpacing(14)

        title = QLabel("Prepare Photos for Instagram Reels")
        title.setStyleSheet("font-size: 21px; font-weight: 600;")
        subtitle = QLabel(
            "Drop JPG, PNG, or WEBP files. Your full photo will stay visible in a 1080×1920 frame."
        )
        subtitle.setWordWrap(True)

        self.file_list = DropList()
        self.file_list.files_dropped.connect(self.add_files)
        self.refresh_file_list()

        self.choose_files_button = QPushButton("Choose Photos")
        self.choose_files_button.clicked.connect(self.choose_files)
        self.clear_files_button = QPushButton("Clear Photo List")
        self.clear_files_button.clicked.connect(self.clear_files)
        self.clear_files_button.setEnabled(False)
        file_actions = QHBoxLayout()
        file_actions.addWidget(self.choose_files_button)
        file_actions.addWidget(self.clear_files_button)
        self.destination_label = QLabel("No output folder selected")
        self.destination_button = QPushButton("Choose Output Folder")
        self.destination_button.clicked.connect(self.choose_destination)
        destination_row = QHBoxLayout()
        destination_row.addWidget(self.destination_button)
        destination_row.addWidget(self.destination_label, 1)

        background_label = QLabel("Background")
        self.background_selector = QComboBox()
        self.background_selector.addItems([*BACKGROUND_OPTIONS, "Custom Color…"])
        self.custom_color_index = self.background_selector.count() - 1
        self.restore_custom_color()
        self.background_selector.currentIndexChanged.connect(self.choose_background)
        self.custom_color_label = QLabel("")
        background_row = QHBoxLayout()
        background_row.addWidget(background_label)
        background_row.addWidget(self.background_selector, 1)
        background_row.addWidget(self.custom_color_label)

        self.progress = QProgressBar()
        self.progress.setValue(0)
        self.status = QLabel("Add photos and choose an output folder.")
        self.process_button = QPushButton("Prepare for Reels")
        self.process_button.setEnabled(False)
        self.process_button.setDefault(True)
        self.process_button.clicked.connect(self.process_files)

        for widget in (title, subtitle, self.file_list):
            layout.addWidget(widget)
        layout.addLayout(file_actions)
        layout.addLayout(destination_row)
        layout.addLayout(background_row)
        layout.addWidget(self.progress)
        layout.addWidget(self.status)
        layout.addWidget(self.process_button)
        self.setCentralWidget(central)

    def add_files(self, candidates: list[Path]) -> None:
        if self.thread is not None:
            return
        new_files = [
            path
            for path in candidates
            if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS
        ]
        self.files = list(dict.fromkeys([*self.files, *new_files]))
        self.update_automatic_destination()
        self.progress.setValue(0)
        self.status.setText(
            f"Selected photos: {len(self.files)}" if self.files else "Add photos to continue."
        )
        self.refresh_file_list()
        self.update_process_state()

    def update_automatic_destination(self) -> None:
        """Use the source folder only while preparing the first, single-folder batch."""
        if self.destination_locked or not self.files:
            return

        source_folders = {file_path.parent for file_path in self.files}
        if len(source_folders) == 1:
            self.set_destination(source_folders.pop(), automatic=True)
        else:
            self.destination = None
            self.destination_label.setToolTip("")
            self.destination_label.setText("Choose an output folder manually")

    def refresh_file_list(self) -> None:
        self.file_list.clear()
        if not self.files:
            self.file_list.addItem("Drop photos here or choose them with the button below")
            return
        for file_path in self.files:
            item = QListWidgetItem(file_path.name)
            item.setToolTip(str(file_path))
            self.file_list.addItem(item)

    def choose_files(self) -> None:
        names, _ = QFileDialog.getOpenFileNames(
            self, "Choose Photos", "", "Images (*.jpg *.jpeg *.png *.webp)"
        )
        self.add_files([Path(name) for name in names])

    def clear_files(self) -> None:
        """Remove the completed batch so only newly added photos are processed."""
        self.files.clear()
        if not self.destination_locked:
            self.destination = None
            self.destination_label.setText("No output folder selected")
            self.destination_label.setToolTip("")
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.status.setText("Photo list cleared. Add a new batch to continue.")
        self.refresh_file_list()
        self.update_process_state()

    def choose_destination(self) -> None:
        directory = QFileDialog.getExistingDirectory(self, "Choose Output Folder")
        if directory:
            self.set_destination(Path(directory))

    def set_destination(self, directory: Path, *, automatic: bool = False) -> None:
        self.destination_locked = not automatic
        self.destination_label.setToolTip(str(directory))
        self.destination = directory
        self.destination_label.setText(directory.name or str(directory))
        self.update_process_state()

    def restore_custom_color(self) -> None:
        """Show the most recently chosen custom color, if one was saved."""
        saved_color = self.settings.value(CUSTOM_COLOR_KEY, "", type=str)
        color = QColor(saved_color)
        if color.isValid():
            self.background_color = (color.red(), color.green(), color.blue())
            self.background_selector.setItemText(
                self.custom_color_index, f"Custom Color ({color.name().upper()})"
            )

    def choose_background(self, index: int) -> None:
        if index == self.custom_color_index:
            color = QColorDialog.getColor(
                QColor(*self.background_color), self, "Choose Background Color"
            )
            if color.isValid():
                self.background_style = "solid"
                self.background_color = (color.red(), color.green(), color.blue())
                self.custom_color_label.setText(color.name().upper())
                self.background_selector.setItemText(
                    index, f"Custom Color ({color.name().upper()})"
                )
                self.settings.setValue(CUSTOM_COLOR_KEY, color.name())
            else:
                self.background_selector.blockSignals(True)
                self.background_selector.setCurrentText("Blurred Photo")
                self.background_selector.blockSignals(False)
                self.background_style = "blur"
                self.custom_color_label.setText("")
            return

        option = self.background_selector.itemText(index)
        self.background_style, color = BACKGROUND_OPTIONS[option]
        self.custom_color_label.setText("")
        if color is not None:
            self.background_color = color

    def update_process_state(self) -> None:
        is_processing = self.thread is not None
        self.process_button.setEnabled(bool(self.files and self.destination) and not is_processing)
        self.clear_files_button.setEnabled(bool(self.files) and not is_processing)
        self.choose_files_button.setEnabled(not is_processing)
        self.destination_button.setEnabled(not is_processing)
        self.file_list.setEnabled(not is_processing)
        self.background_selector.setEnabled(not is_processing)

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.thread is not None:
            event.ignore()
            self.status.setText("Wait for the export to finish before closing.")
            return
        super().closeEvent(event)

    def process_files(self) -> None:
        if self.thread is not None or not self.files or not self.destination:
            return
        self.progress.setRange(0, len(self.files))
        self.thread = QThread(self)
        self.worker = ProcessingWorker(
            self.files.copy(), self.destination, self.background_style, self.background_color
        )
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.progress.connect(self.on_progress)
        self.worker.completed.connect(self.thread.quit)
        self.worker.completed.connect(self.worker.deleteLater)
        self.worker.completed.connect(self.on_completed)
        self.thread.finished.connect(self.thread.deleteLater)
        self.thread.finished.connect(self.clear_worker)
        self.update_process_state()
        self.thread.start()

    @Slot()
    def clear_worker(self) -> None:
        self.worker = None
        self.thread = None
        self.update_process_state()

    @Slot(int, int, str)
    def on_progress(self, value: int, total: int, message: str) -> None:
        self.progress.setRange(0, total)
        self.progress.setValue(value)
        self.status.setText(message)

    @Slot(list, list)
    def on_completed(self, successful: list[Path], failed: list[str]) -> None:
        self.destination_locked = True
        self.progress.setValue(len(self.files))
        self.update_process_state()
        self.status.setText(f"Done: {len(successful)} of {len(self.files)} files.")
        if failed:
            QMessageBox.warning(self, "Some Files Could Not Be Processed", "\n".join(failed))
        else:
            QMessageBox.information(self, "Done", f"Prepared files: {len(successful)}")


def main() -> None:
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
