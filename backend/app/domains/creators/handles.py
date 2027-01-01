"""Creator social handles (FINDING-7003): format rules and the "at least one of Instagram or X" rule.

Accepted input, per platform: `name`, `@name` or that platform's https profile link, with surrounding whitespace
ignored. Blank means "not provided". The stored value is the bare lower-case name.

Name rules: X allows letters, digits and underscores, at most 15
(https://help.x.com/en/managing-your-account/x-username-rules). Instagram allows letters, digits, underscores and
periods, at most 30, with no leading, trailing or consecutive periods. No minimum length is imposed, because
short names exist. A well-formed handle is not proof that the applicant owns the profile."""

from __future__ import annotations

from typing import Annotated, Self

from pydantic import AfterValidator, BeforeValidator, Field, StringConstraints, model_validator

from app.core.schemas import ApiModel

_IG_NAME = r"[A-Za-z0-9_]+(\.[A-Za-z0-9_]+)*"
_X_NAME = r"[A-Za-z0-9_]{1,15}"
INSTAGRAM_PATTERN = rf"^(@?{_IG_NAME}|https://(www\.)?instagram\.com/{_IG_NAME}/?)$"
X_PATTERN = rf"^(@?{_X_NAME}|https://(www\.)?(x|twitter)\.com/{_X_NAME}/?)$"
INSTAGRAM_MAX_LENGTH = 30


def _blank_to_none(v: object) -> object:
    return (v.strip() or None) if isinstance(v, str) else v


def _name(v: str | None) -> str | None:
    return None if v is None else v.rstrip("/").rsplit("/", 1)[-1].lstrip("@").lower()


def _instagram_name(v: str | None) -> str | None:
    name = _name(v)
    if name is not None and len(name) > INSTAGRAM_MAX_LENGTH:
        raise ValueError(f"An Instagram username has at most {INSTAGRAM_MAX_LENGTH} characters.")
    return name


InstagramHandle = Annotated[
    Annotated[str, StringConstraints(pattern=INSTAGRAM_PATTERN)] | None,
    BeforeValidator(_blank_to_none),
    AfterValidator(_instagram_name),
    Field(description="Instagram @username or profile link; blank or null means none"),
]
XHandle = Annotated[
    Annotated[str, StringConstraints(pattern=X_PATTERN)] | None,
    BeforeValidator(_blank_to_none),
    AfterValidator(_name),
    Field(description="X @username or profile link; blank or null means none"),
]

# OpenAPI form of the cross-field rule: at least one of the two is a string.
AT_LEAST_ONE_HANDLE = [
    {"required": [field], "properties": {field: {"type": "string"}}} for field in ("instagram_handle", "x_handle")
]


def require_one_handle(instagram_handle: str | None, x_handle: str | None) -> None:
    if not (instagram_handle or x_handle):
        raise ValueError("At least one social profile is required.")


class HandlesUpdate(ApiModel):
    """A change to the handles of a pending application. An omitted field keeps its value; null or blank removes it.
    The application must still have at least one of `instagram_handle` or `x_handle` afterwards."""

    instagram_handle: InstagramHandle = None
    x_handle: XHandle = None


class Handles(HandlesUpdate):
    """The handles an application would end up with."""

    @model_validator(mode="after")
    def _one_social(self) -> Self:
        require_one_handle(self.instagram_handle, self.x_handle)
        return self
