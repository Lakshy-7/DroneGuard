"""Create .env from .env.example with freshly generated random secrets."""
import base64
import secrets
from pathlib import Path

root = Path(__file__).resolve().parents[1]
target = root / ".env"
if target.exists():
    print(".env already exists; left unchanged")
else:
    values = {"SECRET_KEY": secrets.token_urlsafe(48),
              "ENCRYPTION_KEY": base64.b64encode(secrets.token_bytes(32)).decode(),
              "MYSQL_PASSWORD": secrets.token_urlsafe(18), "MYSQL_ROOT_PASSWORD": secrets.token_urlsafe(18)}
    lines = []
    for line in (root / ".env.example").read_text(encoding="utf-8").splitlines():
        key = line.split("=", 1)[0]
        lines.append(f"{key}={values[key]}" if key in values else line)
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("Created .env with new secrets. Keep ENCRYPTION_KEY safe: evidence cannot be read without it.")
