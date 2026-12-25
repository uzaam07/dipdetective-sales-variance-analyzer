import datetime as dt
import re
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]")

COMMON_PASSWORDS = {
    "password", "password1", "password12", "password123", "12345678", "123456789", "1234567890", "qwerty123",
    "qwertyuiop", "iloveyou1", "admin123", "welcome1", "welcome123", "letmein123", "abc12345", "11111111",
    "00000000", "passw0rd", "p@ssw0rd", "demo1234", "test1234", "changeme1",
}

# A text field from a form: limited length, no control characters.
Column = Annotated[str, StringConstraints(min_length=1, max_length=200)]


def clean_email(v: str) -> str:
    v = v.strip().lower()
    if len(v) > 254 or not _EMAIL.match(v) or _CONTROL.search(v):
        raise ValueError("Enter a valid email address.")
    return v


def check_new_password(v: str) -> str:
    """The rules for choosing a password. Used by sign-up, password change and the admin command."""
    if len(v) < 8 or not re.search(r"[A-Za-z]", v) or not re.search(r"\d", v):
        raise ValueError("Use at least 8 characters, with at least one letter and one number.")
    if len(v.encode("utf-8")) > 72:
        raise ValueError("Use at most 72 characters for the password.")
    if v.lower() in COMMON_PASSWORDS:
        raise ValueError("That password is too common. Pick one that is harder to guess.")
    return v


class LoginIn(BaseModel):
    email: str
    password: Annotated[str, StringConstraints(max_length=200)]

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return clean_email(v)


class RegisterIn(LoginIn):
    @field_validator("password")
    @classmethod
    def check_password(cls, v: str) -> str:
        return check_new_password(v)


class PasswordChangeIn(BaseModel):
    current_password: Annotated[str, StringConstraints(max_length=200)]
    new_password: str

    @field_validator("new_password")
    @classmethod
    def check_password(cls, v: str) -> str:
        return check_new_password(v)


class AccountDeleteIn(BaseModel):
    password: Annotated[str, StringConstraints(max_length=200)]


class ColumnMapping(BaseModel):
    date: Column
    product: Column
    quantity: Column
    revenue: Column
    region: Column | None = None
    price: Column | None = None

    @field_validator("*")
    @classmethod
    def no_control_characters(cls, v):
        if isinstance(v, str) and _CONTROL.search(v):
            raise ValueError("That column name has characters that are not allowed.")
        return v


class PeriodIn(BaseModel):
    preset: Literal["month", "week", "year", "custom"] = "month"
    current_start: dt.date | None = None
    current_end: dt.date | None = None
    previous_start: dt.date | None = None
    previous_end: dt.date | None = None


Currency = Literal["INR", "USD", "EUR", "GBP"]


class AnalysisIn(BaseModel):
    upload_id: Annotated[str, Field(pattern=r"^[0-9a-f]{32}$")]
    mapping: ColumnMapping
    period: PeriodIn = PeriodIn()
    currency: Currency = "INR"


class SampleIn(BaseModel):
    period: PeriodIn = PeriodIn()
    currency: Currency = "INR"


class PreferencesIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    theme: Literal["system", "light", "dark"] | None = None
    currency: Currency | None = None
    period: Literal["month", "week", "year"] | None = None
