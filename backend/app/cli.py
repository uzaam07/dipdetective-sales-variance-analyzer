"""Admin accounts are made here, on the server, and nowhere else. There is no web page that can
make an admin, so nobody can sign up as one.

    python -m app.cli create-admin you@example.com
    python -m app.cli demote you@example.com
    python -m app.cli list-admins
"""

import getpass
import sys

from sqlalchemy import select

from app.auth.hashing import hash_password
from app.database import SessionLocal
from app.migrate import ensure_schema
from app.models import User
from app.schemas import check_new_password, clean_email


def create_admin(email: str) -> None:
    email = clean_email(email)
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            password = getpass.getpass("Password for the new admin: ")
            if password != getpass.getpass("Type it again: "):
                sys.exit("The two passwords are not the same.")
            user = User(email=email, password_hash=hash_password(check_new_password(password)))
            db.add(user)
        user.is_admin, user.is_active = True, True
        db.commit()
    print(f"{email} is now an admin.")


def demote(email: str) -> None:
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == clean_email(email)))
        if user is None:
            sys.exit("No such user.")
        user.is_admin = False
        db.commit()
    print(f"{email} is no longer an admin.")


def list_admins() -> None:
    with SessionLocal() as db:
        for email in db.scalars(select(User.email).where(User.is_admin.is_(True))):
            print(email)


def main(argv: list[str]) -> None:
    ensure_schema()
    commands = {"create-admin": create_admin, "demote": demote}
    if argv[:1] == ["list-admins"]:
        return list_admins()
    if len(argv) == 2 and argv[0] in commands:
        try:
            return commands[argv[0]](argv[1])
        except ValueError as err:
            sys.exit(str(err))
    sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
