"""Build data/sample_videos/demo.mp4 on your machine.

If Ultralytics is installed, its bundled photographs of people are panned to make a video in which
the person detector finds real people. Otherwise a synthetic test pattern (no people) is written."""
from pathlib import Path

import cv2
import numpy as np

out_dir = Path(__file__).resolve().parents[1] / "data" / "sample_videos"
out_dir.mkdir(parents=True, exist_ok=True)
images = []
try:
    import ultralytics
    assets = Path(ultralytics.__file__).parent / "assets"
    images = [img for name in ("bus.jpg", "zidane.jpg") if (img := cv2.imread(str(assets / name))) is not None]
except ImportError:
    pass

size, fps = (640, 480), 15
writer = cv2.VideoWriter(str(out_dir / "demo.mp4"), cv2.VideoWriter_fourcc(*"mp4v"), fps, size)
for image in images:
    scale = max(size[0] / image.shape[1], size[1] / image.shape[0]) * 1.15
    big = cv2.resize(image, None, fx=scale, fy=scale)
    for i in range(fps * 8):
        x = int((big.shape[1] - size[0]) * (i / (fps * 8)))
        y = (big.shape[0] - size[1]) // 2
        writer.write(big[y:y + size[1], x:x + size[0]])
if not images:
    for i in range(fps * 10):
        frame = np.full((size[1], size[0], 3), 40, np.uint8)
        cv2.circle(frame, (40 + i * 4 % 560, 240), 30, (0, 200, 255), -1)
        cv2.putText(frame, "SYNTHETIC TEST PATTERN", (150, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
        writer.write(frame)
writer.release()
print(f"Wrote {out_dir / 'demo.mp4'} ({'people photos' if images else 'synthetic pattern'})")
