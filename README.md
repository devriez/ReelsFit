# Reels Photo Prep

Small local macOS app that turns JPG, JPEG, PNG, and WEBP files into 1080×1920 PNGs for Instagram Reels.

The original photo always remains fully visible in the center, with no cropping or distortion. Choose either an enlarged, darkened, heavily blurred version of the same image or a solid background color from the built-in palette (including a custom color).

When all selected photos are in the same folder, that folder is automatically used as the output folder. If photos are from different folders, choose an output folder manually. After a batch has been processed, the selected output folder remains in use until the app is closed. The most recently selected custom background color is remembered for the next launch.

## Installation

Open the project folder in Terminal and run:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Run

```bash
source .venv/bin/activate
python app.py
```

Drop one or more files into the window (or click "Choose Photos"), choose an output folder, and click "Prepare for Reels".

Files are saved as `filename-reel.png`, for example `photo.jpg` → `photo-reel.png`.

## Build a `.app` (optional)

```bash
source .venv/bin/activate
pip install pyinstaller
pyinstaller --windowed --name "Reels Photo Prep" --collect-all PySide6 app.py
```

The finished app will appear at `dist/Reels Photo Prep.app`.
