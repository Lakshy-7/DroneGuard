"""Package the project without secrets, dependencies, models, databases or evidence."""
import sys
import zipfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
out = Path(sys.argv[1]) if len(sys.argv) > 1 else root.parent / "DroneGuard_Complete_Project.zip"
SKIP_DIRS = {"node_modules", "__pycache__", ".pytest_cache", ".venv", "venv", "dist", "logs", ".dart_tool",
             "build", ".git", "certs"}
KEEP_ONLY = {"data/evidence": {".gitkeep"}, "data/sample_videos": {".gitkeep", "test_pattern.mp4"},
             "backend/models_weights": {".gitkeep"}}

with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root)
        parent = rel.parent.as_posix()
        if (not path.is_file() or SKIP_DIRS & set(rel.parts) or rel.name == ".env"
                or ".db" in rel.name or rel.suffix in (".pyc", ".pt", ".onnx", ".log")):
            continue
        if any(parent.startswith(folder) and rel.name not in names for folder, names in KEEP_ONLY.items()):
            continue
        archive.write(path, f"DroneGuard/{rel.as_posix()}")
    print(f"{out}: {len(archive.namelist())} files")
