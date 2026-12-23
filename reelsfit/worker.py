"""Run a batch outside the GUI thread."""

from pathlib import Path

from PySide6.QtCore import QObject, Signal, Slot

from .processor import prepare_for_reels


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
                    prepare_for_reels(
                        file_path, self.destination, self.background_style, self.background_color
                    )
                )
            except Exception as error:  # Show per-file errors without losing the batch.
                failed.append(f"{file_path.name}: {error}")
                status = "Failed"
            else:
                status = "Done"
            self.progress.emit(index, len(self.files), f"{status}: {file_path.name}")
        self.completed.emit(successful, failed)
