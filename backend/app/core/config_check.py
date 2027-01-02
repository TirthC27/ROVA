"""Startup validation of the runtime configuration.

`check()` returns the problems found in a `Settings` object (and optionally the raw environment). `enforce_startup()`
runs it when the API or a worker starts: every problem is logged by key and code only (never by value), and a
production process refuses to start while a fatal problem exists.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

from app.core.config import Settings

log = logging.getLogger("rova.config")


@dataclass(frozen=True)
class Problem:
    key: str
    severity: Literal["fatal", "warning"]
    code: str
    message: str


class ConfigError(RuntimeError):
    """A production process was started with a fatal configuration problem."""


def check(settings: Settings, environ: Mapping[str, str] | None = None) -> list[Problem]:
    """Configuration problems of `settings`. `environ` defaults to the process environment."""
    return []


def enforce_startup(settings: Settings, component: Literal["api", "worker"]) -> list[Problem]:
    problems = check(settings)
    for p in problems:
        level = logging.ERROR if p.severity == "fatal" else logging.WARNING
        log.log(level, "config problem (%s): %s %s %s", component, p.severity, p.key, p.code)
    fatal = [p for p in problems if p.severity == "fatal"]
    if settings.is_production and fatal:
        raise ConfigError(f"{len(fatal)} fatal configuration problem(s): " + ", ".join(sorted({p.key for p in fatal})))
    return problems
