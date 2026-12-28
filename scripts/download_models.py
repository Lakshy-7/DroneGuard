"""Download the public person-detection model into backend/models_weights."""
import urllib.request
from pathlib import Path

target = Path(__file__).resolve().parents[1] / "backend" / "models_weights"
target.mkdir(parents=True, exist_ok=True)
FILES = {
    "yolov8n.pt": "https://github.com/ultralytics/assets/releases/download/v8.3.0/yolov8n.pt",
}
# Face models are deliberately NOT downloaded automatically. See docs/AI_MODELS.md for how to
# obtain them from the official OpenCV Zoo and verify their checksums.
for name, url in FILES.items():
    path = target / name
    if path.exists() and path.stat().st_size > 100_000:
        print(f"present  {name}")
        continue
    try:
        print(f"download {name} ...")
        urllib.request.urlretrieve(url, path)
        if path.stat().st_size < 100_000:
            raise ValueError("file is too small to be a model")
    except Exception as exc:
        path.unlink(missing_ok=True)
        print(f"FAILED   {name}: {exc}")
