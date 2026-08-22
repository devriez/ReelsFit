"""Reels Photo Prep — local macOS desktop application."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QObject, QThread, Signal, Slot
from PySide6.QtGui import QColor, QDragEnterEvent, QDropEvent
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
    QPushButton,
    QProgressBar,
    QVBoxLayout,
    QWidget,
)
from reels_processor import prepare_for_reels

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


class ProcessingWorker(QObject):
    progress = Signal(int, int, str)
    completed = Signal(list, list)

    def __init__(
        self,
        files: list[Path],
        destination: Path,
        background_style: str,
        background_color: tuple[int, int, int],
    ) -> None:
        super().__init__()
        self.files = files
        self.destination = destination
        self.background_style = background_style
        self.background_color = background_color

    @Slot()
    def run(self) -> None:
        successful: list[Path] = []
        failed: list[str] = []
        for index, file_path in enumerate(self.files, start=1):
            self.progress.emit(index - 1, len(self.files), f"Processing: {file_path.name}")
            try:
                successful.append(
                    prepare_for_reels(file_path, self.destination, self.background_style, self.background_color)
                )
            except Exception as error:  # Show per-file errors without losing the batch.
                failed.append(f"{file_path.name}: {error}")
            self.progress.emit(index, len(self.files), f"Done: {file_path.name}")
        self.completed.emit(successful, failed)


class DropList(QListWidget):
    files_dropped = Signal(list)

    def __init__(self) -> None:
        super().__init__()
        self.setAcceptDrops(True)
        self.setMinimumHeight(220)
        self.setStyleSheet("QListWidget { border: 2px dashed #9aa6b2; border-radius: 12px; padding: 12px; }")

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:
        paths = [Path(url.toLocalFile()) for url in event.mimeData().urls()]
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
        subtitle = QLabel("Drop JPG, PNG, or WEBP files. Your full photo will stay visible in a 1080×1920 frame.")
        subtitle.setWordWrap(True)

        self.file_list = DropList()
        self.file_list.files_dropped.connect(self.add_files)
        self.file_list.addItem("Drop photos here or choose them with the button below")

        self.choose_files_button = QPushButton("Choose Photos")
        self.choose_files_button.clicked.connect(self.choose_files)
        self.clear_files_button = QPushButton("Clear Photo List")
        self.clear_files_button.clicked.connect(self.clear_files)
        self.clear_files_button.setEnabled(False)
        file_actions = QHBoxLayout()
        file_actions.addWidget(self.choose_files_button)
        file_actions.addWidget(self.clear_files_button)
        self.destination_label = QLabel("No output folder selected")
        choose_destination = QPushButton("Choose Output Folder")
        choose_destination.clicked.connect(self.choose_destination)
        destination_row = QHBoxLayout()
        destination_row.addWidget(choose_destination)
        destination_row.addWidget(self.destination_label, 1)

        background_label = QLabel("Background")
        self.background_selector = QComboBox()
        self.background_selector.addItems([*BACKGROUND_OPTIONS, "Custom Color…"])
        self.background_selector.currentTextChanged.connect(self.choose_background)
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
        new_files = [path for path in candidates if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS]
        known = set(self.files)
        self.files.extend(path for path in new_files if path not in known)
        self.refresh_file_list()
        self.update_process_state()

    def refresh_file_list(self) -> None:
        self.file_list.clear()
        if not self.files:
            self.file_list.addItem("Drop photos here or choose them with the button below")
            return
        for file_path in self.files:
            self.file_list.addItem(QListWidgetItem(file_path.name))

    def choose_files(self) -> None:
        names, _ = QFileDialog.getOpenFileNames(self, "Choose Photos", "", "Images (*.jpg *.jpeg *.png *.webp)")
        self.add_files([Path(name) for name in names])

    def clear_files(self) -> None:
        """Remove the completed batch so only newly added photos are processed."""
        self.files.clear()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.status.setText("Photo list cleared. Add a new batch to continue.")
        self.refresh_file_list()
        self.update_process_state()

    def choose_destination(self) -> None:
        directory = QFileDialog.getExistingDirectory(self, "Choose Output Folder")
        if directory:
            self.destination = Path(directory)
            self.destination_label.setText(self.destination.name)
            self.update_process_state()

    def choose_background(self, option: str) -> None:
        if option == "Custom Color…":
            color = QColorDialog.getColor(QColor(*self.background_color), self, "Choose Background Color")
            if color.isValid():
                self.background_style = "solid"
                self.background_color = (color.red(), color.green(), color.blue())
                self.custom_color_label.setText(color.name().upper())
            else:
                self.background_selector.blockSignals(True)
                self.background_selector.setCurrentText("Blurred Photo")
                self.background_selector.blockSignals(False)
                self.background_style = "blur"
                self.custom_color_label.setText("")
            return

        self.background_style, color = BACKGROUND_OPTIONS[option]
        self.custom_color_label.setText("")
        if color is not None:
            self.background_color = color

    def update_process_state(self) -> None:
        is_processing = self.thread is not None
        self.process_button.setEnabled(bool(self.files and self.destination) and not is_processing)
        self.clear_files_button.setEnabled(bool(self.files) and not is_processing)
        self.choose_files_button.setEnabled(not is_processing)
        self.background_selector.setEnabled(not is_processing)

    def process_files(self) -> None:
        if not self.destination:
            return
        self.progress.setRange(0, len(self.files))
        self.thread = QThread(self)
        self.worker = ProcessingWorker(
            self.files.copy(), self.destination, self.background_style, self.background_color
        )
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.progress.connect(self.on_progress)
        self.worker.completed.connect(self.on_completed)
        self.worker.completed.connect(self.thread.quit)
        self.worker.completed.connect(self.worker.deleteLater)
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


if __name__ == "__main__":
    main()
