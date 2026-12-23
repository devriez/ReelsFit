# ReelsFit

A macOS desktop app for fitting photos into **1080 × 1920** Instagram Reels frames. ReelsFit keeps the entire photo in view, fills the remaining space with a blurred copy or a solid color, and exports each frame as a PNG. All processing happens locally.

| Original · 4:3 | Blurred photo · 9:16 | Warm beige · 9:16 |
| :---: | :---: | :---: |
| <img src="docs/coast.png" width="320" alt="Landscape illustration of a sailboat at sunset"> | <img src="docs/blur.png" width="180" alt="The same landscape centered over a darkened, blurred copy"> | <img src="docs/solid.png" width="180" alt="The full landscape centered on a warm beige canvas"> |

## Run on macOS

Use Python 3.11 or 3.13 and a virtual environment.

```bash
git clone https://github.com/devriez/ReelsFit.git
cd ReelsFit
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

The window is titled **Reels Photo Prep**. To try it with the example above, drag [coast.png](docs/coast.png) into the window.

## Export a batch

1. Drop JPEG, PNG or WebP files into the window, or click **Choose Photos**.
2. Check the output folder. ReelsFit suggests the source folder for a single-folder batch. For mixed folders, choose a destination. A manual selection or the last export folder stays active for the session.
3. Choose **Blurred Photo**, a preset color or **Custom Color**. The app remembers your last custom color between sessions.
4. Click **Prepare for Reels**. Use **Clear Photo List** before starting a new batch.

ReelsFit saves `coast.jpg` as `coast-reel.png`. If that name is taken, it tries `coast-reel-2.png`, then `coast-reel-3.png`, and so on. Originals and existing exports stay intact. If a file fails, the remaining photos still export and the app lists the errors at the end.

## How it works

- [Image processing](reelsfit/processor.py) uses Pillow to apply EXIF orientation, flatten transparency onto white and scale the foreground proportionally. Only the blurred backdrop is cropped to fill the frame.
- [Batch worker](reelsfit/worker.py) processes one file at a time on a Qt worker thread and reports progress and per-file errors through signals.
- [Desktop UI](reelsfit/ui.py) uses PySide6 to manage drag and drop, folder selection, color preferences and the worker lifecycle.

## Development

From the activated environment, run the same checks as [GitHub Actions](.github/workflows/checks.yml).

```bash
python -m pip install -r requirements-dev.txt
ruff check .
ruff format --check .
python -m unittest discover -v
```

The [tests](tests) create temporary images and run Qt offscreen. They cover image geometry, orientation, transparency, filename collisions, write failures and batch behavior.

### Build a local macOS app

```bash
python -m pip install pyinstaller
python -m PyInstaller --windowed --name "Reels Photo Prep" app.py
```

The local build appears in `dist/Reels Photo Prep.app`. This command does not notarize the app for distribution.
