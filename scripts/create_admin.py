"""Create the first administrator (use this in production instead of the demo seed)."""
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.core.database import Base, engine, session_scope  # noqa: E402
from app.core.security import hash_password, password_problem  # noqa: E402
from app.models import RegistrationLock, Role, User  # noqa: E402

Base.metadata.create_all(engine)
username = input("Username: ").strip()
email = input("Email: ").strip()
password = getpass.getpass("Password: ")
if problem := password_problem(password):
    raise SystemExit(problem)
with session_scope() as db:
    if db.query(User).filter((User.username == username) | (User.email == email)).first():
        raise SystemExit("That username or email already exists")
    db.add(User(username=username, email=email, password_hash=hash_password(password), role=Role.ADMIN))
    lock = db.get(RegistrationLock, 1)
    if lock is None:
        db.add(RegistrationLock(id=1, registration_closed=True))
    else:
        lock.registration_closed = True
print("Administrator created")
