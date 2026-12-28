# AI models

Models live in `backend/models_weights/`. None are shipped. Load only files from a source you trust:
model files can execute code when loaded.

## Person detection (tested)
`python scripts/download_models.py` fetches `yolov8n.pt` from the official Ultralytics release assets.
Crowd detection and tracking use its output.

## Weapon detection (no weights available; not tested with a real weapon model)
Standard COCO weights cannot detect firearms and are rejected. Copy your own YOLO weights (classes named
like `gun`, `pistol`, `rifle`, `knife`) into the folder and set `WEAPON_MODEL_PATH=your-file.pt`.
Evaluate precision and recall on your own data before relying on it. No accuracy figure is claimed here.

## Face recognition (REAL-MODEL TESTING PENDING)
The code uses OpenCV's `FaceDetectorYN` (YuNet) and `FaceRecognizerSF` (SFace, 128-d). The model files
were not obtainable in the build environment, so detection, enrollment and matching have never run
against real models. Only the matching rule was unit-tested with synthetic vectors.

To install them yourself:
1. Download from the official repository https://github.com/opencv/opencv_zoo
   (`models/face_detection_yunet/face_detection_yunet_2023mar.onnx` and
   `models/face_recognition_sface/face_recognition_sface_2021dec.onnx`), using Git LFS or the file page's
   download button.
2. Verify: each file's Git LFS pointer in that repository states `oid sha256:...`. Compare it with
   `Get-FileHash .\backend\models_weights\<file> -Algorithm SHA256`. Do not use a file that differs.
3. Enable *face recognition* in System Settings, enroll a consenting person, and test with known
   matching and non-matching photos before any use. Check each model's licence in that repository.

Two thresholds apply: `face_threshold` (0.85, detection confidence) and `face_match_similarity`
(0.363 cosine, the value OpenCV's SFace example uses). A cosine score is not a probability.

## Thresholds
Weapon 0.70, face 0.85, crowd 0.75 (density score = clustered people / `crowd_capacity`), escalation 0.90.
All are editable in System Settings.
