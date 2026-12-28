"""Compatibility entrypoint for the safe Alembic migration runner."""
import sys
from pathlib import Path

backend = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(backend))

from migrate import main  # noqa: E402


if __name__ == "__main__":
    main()
