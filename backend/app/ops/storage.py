"""Identity checks for the independent (off-VM) storage: the deletion ledger mirror and the off-site backups.

An empty local directory where a network mount should be looks like a working target: writes succeed and land on
the VM's own disk, so the copy is no longer independent (review NB-2). Each independent location therefore carries
an identity file written once by the operator on the mounted storage:

    echo "<ROVA_INDEPENDENT_STORAGE_ID>" > /mnt/rova-offsite/ledger-mirror/.rova-storage-id

A location is usable only when the file exists and holds the configured id, and (by default) when it is on a
different filesystem from the local storage directory. Nothing here creates the location or the file, and no
check result ever enables a write elsewhere: an unusable location makes the caller fail or treat the copy as
missing.

Without ROVA_INDEPENDENT_STORAGE_ID (development, tests) locations are not identity-checked ("unchecked"); a
production configuration check makes the id mandatory.
"""

from __future__ import annotations

import errno
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from app.core.config import Settings

IDENTITY_FILE = ".rova-storage-id"

Code = Literal[
    "ok",
    "unchecked",
    "not_configured",
    "missing",
    "unavailable",
    "not_a_directory",
    "unidentified",
    "wrong_identity",
    "not_independent",
]
USABLE: frozenset[str] = frozenset({"ok", "unchecked"})


@dataclass(frozen=True)
class StorageState:
    code: Code

    @property
    def usable(self) -> bool:
        return self.code in USABLE


def _stat(path: Path) -> os.stat_result | Code:
    try:
        return path.stat()
    except FileNotFoundError:
        return "missing"
    except NotADirectoryError:
        return "not_a_directory"
    except OSError:  # ENOTCONN, EIO, ESTALE, EACCES...: a disconnected or broken mount
        return "unavailable"


def inspect(location: str | None, s: Settings) -> StorageState:
    """The state of one independent location. Never raises for filesystem errors."""
    if not location:
        return StorageState("not_configured")
    path = Path(location)
    expected = (s.independent_storage_id or "").strip()
    if not expected:
        return StorageState("unchecked")
    st = _stat(path)
    if isinstance(st, str):
        return StorageState(st)
    if not path.is_dir():
        return StorageState("not_a_directory")
    try:
        found = (path / IDENTITY_FILE).read_text("utf-8").strip()
    except FileNotFoundError:
        return StorageState("unidentified")
    except OSError as exc:
        return StorageState("unidentified" if exc.errno == errno.EISDIR else "unavailable")
    except UnicodeDecodeError:
        return StorageState("wrong_identity")
    if found != expected:
        return StorageState("wrong_identity")
    if s.independent_storage_require_separate_device:
        local = _stat(Path(s.local_storage_dir))
        if not isinstance(local, str) and local.st_dev == st.st_dev:
            return StorageState("not_independent")
    return StorageState("ok")


def mirror_state(s: Settings) -> StorageState:
    return inspect(s.deletion_ledger_mirror_dir, s)


def offsite_state(s: Settings) -> StorageState:
    return inspect(s.backup_offsite_dir, s)


class StorageUnavailable(OSError):
    """An independent location failed its identity check. The code names the reason; no path or id is included."""

    def __init__(self, which: str, state: StorageState) -> None:
        super().__init__(f"{which}_storage_{state.code}")
        self.which = which
        self.code = state.code


def require(which: Literal["mirror", "offsite"], s: Settings) -> None:
    state = mirror_state(s) if which == "mirror" else offsite_state(s)
    if state.code == "not_configured":
        return
    if not state.usable:
        raise StorageUnavailable(which, state)
