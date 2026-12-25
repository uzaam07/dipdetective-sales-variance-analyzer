import bcrypt

from app.config import settings

# bcrypt only reads the first 72 bytes, and newer versions refuse longer input.
# Registration caps passwords at 72 bytes, so this only guards login.


def _bytes(password: str) -> bytes:
    return password.encode("utf-8")[:72]


def hash_password(password: str) -> str:
    return bcrypt.hashpw(_bytes(password), bcrypt.gensalt(rounds=settings.bcrypt_rounds)).decode("ascii")


def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(_bytes(password), hashed.encode("ascii"))
    except ValueError:
        return False


def needs_rehash(hashed: str) -> bool:
    """True when the stored hash was made with fewer rounds than we use now."""
    try:
        return int(hashed.split("$")[2]) < settings.bcrypt_rounds
    except (IndexError, ValueError):
        return True


_DUMMY_HASH = hash_password("not-a-real-password-1")


def burn_time() -> None:
    """Hash once when the email is unknown, so timing does not reveal which emails exist."""
    verify_password("x", _DUMMY_HASH)
