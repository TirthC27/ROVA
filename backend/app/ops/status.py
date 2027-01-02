"""Status files for backups, the deletion ledger check and restricted recovery mode.

They live on the filesystem, not in the database, so they survive a database restore. Writes are atomic
(temporary file, fsync, os.replace). Reads are tolerant: a missing file reads as None and an unparsable one as
{"status": "unreadable"}. The files hold counts and codes only, never user ids.
"""

from __future__ import annotations

import json
import os
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from app.core.config import Settings

UNREADABLE: dict[str, Any] = {"status": "unreadable"}


def _iso(t: datetime) -> str:
    return (t if t.tzinfo else t.replace(tzinfo=UTC)).astimezone(UTC).isoformat()


STATUS_FILE_MODE = 0o600  # counts and codes only, but nobody else on the host needs them
STATUS_DIR_MODE = 0o700


def _owner(reference: Path | None) -> tuple[int, int] | None:
    """The uid/gid status files must carry so the application user can read them. Only a root process (the host
    backup tooling) changes ownership; the application itself already writes as the right user."""
    if reference is None or os.geteuid() != 0:
        return None
    try:
        st = reference.stat()
    except OSError:
        return None
    return st.st_uid, st.st_gid


def _ensure_dir(directory: Path, owner: tuple[int, int] | None, owner_of: Path | None) -> None:
    """Create `directory` if needed. Directories created here get the owner and mode 0700. An existing directory
    inside `owner_of` (the ops directory left root-owned by an earlier run) is handed back to the owner; nothing
    outside it is changed."""
    missing = [d for d in (directory, *directory.parents) if not d.exists()]
    directory.mkdir(parents=True, exist_ok=True)
    for d in missing:
        os.chmod(d, STATUS_DIR_MODE)
    if owner is None:
        return
    for d in missing:
        os.chown(d, *owner, follow_symlinks=False)
    if owner_of is not None and directory != owner_of and directory.is_relative_to(owner_of):
        st = directory.stat()
        if (st.st_uid, st.st_gid) != owner:
            os.chown(directory, *owner, follow_symlinks=False)


def _write_json(path: Path, data: dict[str, Any], *, owner_of: Path | None = None) -> None:
    """Atomically replace `path`. The temporary file gets its final owner and mode before the rename, so readers
    never see a file they cannot open, whatever the caller's umask or identity (review NB-1)."""
    owner = _owner(owner_of)
    _ensure_dir(path.parent, owner, owner_of)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        os.fchmod(fd, STATUS_FILE_MODE)
        if owner is not None:
            os.fchown(fd, *owner)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, sort_keys=True)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
    try:
        dir_fd = os.open(path.parent, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(dir_fd)
    except OSError:
        pass
    finally:
        os.close(dir_fd)


def _read_json(path: Path | None) -> dict[str, Any] | None:
    if path is None:
        return None
    try:
        raw = path.read_text(encoding="utf-8")
    except (FileNotFoundError, NotADirectoryError):  # there is no such file
        return None
    except OSError:
        return dict(UNREADABLE)
    try:
        data = json.loads(raw)
    except ValueError:
        return dict(UNREADABLE)
    return data if isinstance(data, dict) else dict(UNREADABLE)


def _ops_dir(s: Settings) -> Path:
    return Path(s.local_storage_dir) / "ops"


# --- Backups -------------------------------------------------------------------------------------


def backup_status_path(s: Settings) -> Path | None:
    return Path(s.backup_dir) / "last-backup.json" if s.backup_dir else None


def write_backup_status(
    s: Settings,
    *,
    status: Literal["ok", "failed"],
    backup_id: str | None,
    started_at: datetime,
    finished_at: datetime,
    offsite_copied: bool,
    error_code: str | None,
) -> None:
    path = backup_status_path(s)
    if path is None:
        raise RuntimeError("ROVA_BACKUP_DIR is not configured")
    _write_json(
        path,
        owner_of=Path(s.local_storage_dir),  # the API reads it for monitoring, as the storage owner
        data={
            "status": status,
            "backup_id": backup_id,
            "started_at": _iso(started_at),
            "finished_at": _iso(finished_at),
            "offsite_copied": offsite_copied,
            "error_code": error_code,
        },
    )


def read_backup_status(s: Settings) -> dict[str, Any] | None:
    return _read_json(backup_status_path(s))


# --- Deletion ledger check -------------------------------------------------------------------------


def ledger_status_path(s: Settings) -> Path:
    return _ops_dir(s) / "ledger-status.json"


def write_ledger_status(
    s: Settings, *, ok: bool, entries: int, corrupt: int, missing_sources: int, checked_at: datetime
) -> None:
    _write_json(
        ledger_status_path(s),
        owner_of=Path(s.local_storage_dir),
        data={
            "ok": ok,
            "entries": entries,
            "corrupt": corrupt,
            "missing_sources": missing_sources,
            "checked_at": _iso(checked_at),
        },
    )


def read_ledger_status(s: Settings) -> dict[str, Any] | None:
    return _read_json(ledger_status_path(s))


# --- Independent storage (written by the host backup tooling, which can see the off-site location) --------------


def storage_status_path(s: Settings) -> Path:
    return _ops_dir(s) / "storage-status.json"


def write_storage_status(s: Settings, *, mirror: str, offsite: str, checked_at: datetime) -> None:
    _write_json(
        storage_status_path(s),
        {"mirror": mirror, "offsite": offsite, "checked_at": _iso(checked_at)},
        owner_of=Path(s.local_storage_dir),
    )


def read_storage_status(s: Settings) -> dict[str, Any] | None:
    return _read_json(storage_status_path(s))


# --- Restricted recovery mode -----------------------------------------------------------------------


def recovery_marker_path(s: Settings) -> Path:
    return _ops_dir(s) / "restore-pending.json"


def write_recovery_marker(s: Settings, reason: str, detail: dict[str, Any]) -> None:
    """Enter restricted recovery mode. `detail` holds counts only, no ids."""
    _write_json(
        recovery_marker_path(s),
        {"reason": reason, "since": datetime.now(UTC).isoformat(), "detail": detail},
        owner_of=Path(s.local_storage_dir),
    )


def clear_recovery_marker(s: Settings) -> None:
    recovery_marker_path(s).unlink(missing_ok=True)


def read_recovery_state(s: Settings) -> dict[str, Any]:
    """{"restricted", "reason", "since", "forced"}. An unreadable marker keeps the restriction (fail closed)."""
    forced = bool(s.recovery_restricted)
    marker = _read_json(recovery_marker_path(s))
    if marker is None:
        return {"restricted": forced, "reason": "forced" if forced else None, "since": None, "forced": forced}
    if marker == UNREADABLE:
        return {"restricted": True, "reason": "marker_unreadable", "since": None, "forced": forced}
    reason = marker.get("reason")
    since = marker.get("since")
    return {
        "restricted": True,
        "reason": reason if isinstance(reason, str) else "unknown",
        "since": since if isinstance(since, str) else None,
        "forced": forced,
    }
