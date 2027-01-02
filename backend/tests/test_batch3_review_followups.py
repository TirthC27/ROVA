"""Batch 3 review follow-ups NB-1 (status file ownership), NB-2 (independent storage identity) and NB-3 (placeholder
detection). Synthetic data only; disposable databases and directories."""

from __future__ import annotations

import base64
import errno
import json
import os
import random
import shutil
import tempfile
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from app.core import config_check, recovery
from app.core.config import get_settings
from app.core.config_check import check, check_storage
from app.domains.admin import router as admin_router
from app.domains.users import deletion
from app.ops import backup, status, storage
from tests.backup_helpers import databases, pg  # noqa: F401  (fixture)
from tests.conftest import authorize_location
from tests.test_batch2_deletion import author, cleanup, count, request_deletion
from tests.test_batch3_a_disaster_recovery import (
    assert_deleted_for_good,
    delete_permanently,
    empty_database,
    layout,  # noqa: F401  (fixture)
    lose_primary_filesystem,
    populate,
    restricted,
)
from tests.test_batch3_d_config_check import PROXY, fatal, production

APP_UID = 10001  # the container user (backend/Dockerfile)
STORAGE_ID = "rova-synthetic-offsite-2f9d41"

root_only = pytest.mark.skipif(os.geteuid() != 0, reason="ownership changes need root (the host backup identity)")


# --- NB-3: placeholder detection ----------------------------------------------------------------------------------


def _random_secrets(n: int) -> list[str]:
    rng = random.Random(20270102)  # deterministic
    return [base64.urlsafe_b64encode(rng.randbytes(48)).decode().rstrip("=") for _ in range(n)]


LEGITIMATE = [
    # Random-looking values where an old substring marker occurs inside a token.
    "Q9xxxLm2Zt7Kp4Rw8Vn1Bc6Hj3Fd5Gs0Aa9Ee2Ii7Oo4Uu1",
    "aB3your-k9ZmQ2LpW7tR4nV8cX1yH6jF5dS0gE3uI9oP2",
    "kZ8q-replaced7Hn3Lm5Pw2Rt9Vx4Bc1Jd6Fg0Sa8Ee3",
    "Wq7Lm-vtest-9Kp2Rz5Xn8Bc3Hj6Fd1Gs4Aa0Ee7Ii2Oo5",
    "Rt5placeholderless9Kp2Lm7Wq4Xn1Bc8Hj3Fd6Gs0Aa",
    "Ux4xxxxYz_Pq7Lm2Kt9Rw5Vn8Bc1Hj6Fd3Gs0Aa4Ee7Ii",
]
PLACEHOLDERS = [
    "changeme",
    "CHANGE-ME-" + "a" * 40,
    "change_me_" + "b" * 40,
    "<random, 32+ bytes>",
    "replace-me-" + "c" * 40,
    "placeholder-" + "d" * 40,
    "xxxxxxxx" + "-" + "e" * 40,
    "your-secret-here-" + "f" * 30,
    "todo-" + "g" * 40,
    "test-" + "h" * 40,
    "test_" + "i" * 40,
    "changeme123" + "j" * 30,  # prefix-style, with a suffix (review note on PR #29)
    "replaceme-" + "k" * 30,
    "placeholder2" + "l" * 30,
]


def test_random_secrets_are_not_placeholders():
    rejected = [v for v in [*LEGITIMATE, *_random_secrets(3000)] if config_check._placeholder(v, secret=True)]
    assert rejected == []


@pytest.mark.parametrize("value", LEGITIMATE)
def test_legitimate_secrets_pass_the_production_check(value):
    problems = check(
        production(jwt_signing_key=value, download_signing_key=value, contributor_hash_secret=value), PROXY
    )
    assert not {code for _, code in fatal(problems)} & {"secret_placeholder"}


@pytest.mark.parametrize("value", PLACEHOLDERS)
def test_known_placeholders_are_still_rejected(value):
    assert config_check._placeholder(value, secret=True)
    problems = check(production(jwt_signing_key=value), PROXY)
    assert ("ROVA_JWT_SIGNING_KEY", "secret_placeholder") in fatal(problems)


@pytest.mark.parametrize(
    ("field", "value", "code"),
    [
        ("api_base_url", "https://api.your-domain.com", "api_url_placeholder"),
        ("api_base_url", "https://<api.example.org>", "api_url_placeholder"),
        ("terms_version", "<version>", "policy_version_placeholder"),
        ("location_disclosure_version", "xxx", "disclosure_placeholder"),
        ("google_oauth_client_ids", ["<oauth client id>"], "oauth_placeholder"),
    ],
)
def test_template_values_outside_secrets_are_still_rejected(field, value, code):
    assert code in {c for _, c in fatal(check(production(**{field: value}), PROXY))}


def test_test_prefix_only_counts_for_secrets_and_only_at_the_start():
    assert not config_check._placeholder("test-2027-01")  # a version id may start with "test"
    assert not config_check._placeholder("rova-test-9Kp2Lm7Wq4Xn1Bc8Hj3Fd6Gs0Aa4Ee", secret=True)


def test_structured_secrets_are_only_checked_at_the_start():
    pem = "-----BEGIN PRIVATE KEY-----\nMIIEvQIBADANBg replace xxx your-\n-----END PRIVATE KEY-----\n"
    problems = check(production(entitlement_signing_key_pem=pem), PROXY)
    assert ("ROVA_ENTITLEMENT_SIGNING_KEY_PEM", "secret_placeholder") not in fatal(problems)
    for value in ("<paste json>", "xxxx", "replace with the key", "changeme", "changeme123"):
        problems = check(production(fcm_service_account_json=value), PROXY)
        assert ("ROVA_FCM_SERVICE_ACCOUNT_JSON", "secret_placeholder") in fatal(problems)


def test_storage_id_is_required_in_production_and_not_a_placeholder():
    assert ("ROVA_INDEPENDENT_STORAGE_ID", "independent_storage_id_missing") in fatal(
        check(production(independent_storage_id=None), PROXY)
    )
    assert ("ROVA_INDEPENDENT_STORAGE_ID", "independent_storage_id_placeholder") in fatal(
        check(production(independent_storage_id="<storage id>"), PROXY)
    )


# --- NB-2: independent storage identity ---------------------------------------------------------------------------


def _identify(directory: Path, value: str = STORAGE_ID) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / storage.IDENTITY_FILE).write_text(value + "\n")


@pytest.fixture
def identified(layout, monkeypatch) -> Path:  # noqa: F811
    """The DR layout with both independent locations identified. The test directories share one filesystem, so
    the separate-device rule is exercised by its own test."""
    s = get_settings()
    monkeypatch.setattr(s, "independent_storage_id", STORAGE_ID)
    monkeypatch.setattr(s, "independent_storage_require_separate_device", False)
    _identify(Path(s.deletion_ledger_mirror_dir))
    _identify(Path(s.backup_offsite_dir))
    return layout


def _break(kind: str, directory: Path, monkeypatch) -> None:
    if kind == "missing":  # the directory itself is gone
        shutil.rmtree(directory)
    elif kind == "unmounted":  # the mount point exists, empty: what an unmounted network share looks like
        shutil.rmtree(directory)
        directory.mkdir()
    elif kind == "wrong_storage":
        _identify(directory, "another-volume-0000")
    elif kind == "disconnected":
        real = Path.stat

        def stat(self: Path, *a, **k):  # noqa: ANN002, ANN003, ANN202
            if self == directory:
                raise OSError(errno.ENOTCONN, "Transport endpoint is not connected")
            return real(self, *a, **k)

        monkeypatch.setattr(Path, "stat", stat)


EXPECTED = {
    "missing": "missing",
    "unmounted": "unidentified",
    "wrong_storage": "wrong_identity",
    "disconnected": "unavailable",
}


def test_inspect_codes(tmp_path, monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "local_storage_dir", str(tmp_path / "storage"))
    (tmp_path / "storage").mkdir()
    loc = tmp_path / "offsite"
    assert storage.inspect(None, s).code == "not_configured"
    monkeypatch.setattr(s, "independent_storage_id", None)
    assert storage.inspect(str(loc), s).code == "unchecked"  # development: not identity-checked
    monkeypatch.setattr(s, "independent_storage_id", STORAGE_ID)
    assert storage.inspect(str(loc), s).code == "missing"
    loc.write_text("a file")
    assert storage.inspect(str(loc), s).code in ("not_a_directory", "unavailable")
    loc.unlink()
    _identify(loc)
    # Same filesystem as the storage directory: not independent, whatever the identity file says.
    monkeypatch.setattr(s, "independent_storage_require_separate_device", True)
    assert storage.inspect(str(loc), s).code == "not_independent"
    monkeypatch.setattr(s, "independent_storage_require_separate_device", False)
    assert storage.inspect(str(loc), s).code == "ok"
    for kind, code in EXPECTED.items():
        with monkeypatch.context() as m:
            _identify(loc)
            _break(kind, loc, m)
            assert storage.inspect(str(loc), s).code == code, kind
    assert not loc.exists() or not (loc / "deletion-ledger").exists()  # inspecting never creates anything


@pytest.mark.parametrize("which", ["mirror", "offsite"])
@pytest.mark.parametrize("kind", list(EXPECTED))
async def test_backup_and_ledger_sync_refuse_an_unusable_location(client, identified, monkeypatch, which, kind):
    s = get_settings()
    directory = Path(s.deletion_ledger_mirror_dir if which == "mirror" else s.backup_offsite_dir)
    _break(kind, directory, monkeypatch)
    code = f"{which}_storage_{EXPECTED[kind]}"
    with pytest.raises(backup.BackupError) as error:
        await backup.create()
    assert error.value.code == code
    last = status.read_backup_status(s)
    assert last["status"] == "failed" and last["error_code"] == code
    with pytest.raises(backup.BackupError) as error:
        await backup.ledger_sync()
    assert error.value.code == code
    seen = status.read_storage_status(s)
    assert seen[which] == EXPECTED[kind]
    # Nothing was created or written where the independent storage should be.
    if kind == "missing":
        assert not directory.exists()
    if kind == "unmounted":
        assert list(directory.iterdir()) == []


async def test_permanent_deletion_waits_while_the_mirror_is_unmounted(client, identified):
    s = get_settings()
    mirror = Path(s.deletion_ledger_mirror_dir)
    user = await author(client, "leaver")
    await authorize_location(client, user)
    await request_deletion(client, user, days_ago=31)
    shutil.rmtree(mirror)
    mirror.mkdir()  # unmounted: an empty local directory

    assert await cleanup() == (0, 1)  # refused, retried later; nothing removed
    from app.core.db import get_sessionmaker

    async with get_sessionmaker()() as session:
        assert await count(session, "users", "id = :i", i=user["user"]["id"]) == 1
    assert list(mirror.iterdir()) == []  # the copy did not land on the local disk
    assert not list(deletion.local_path(deletion.LEDGER_DIR).glob("*.json"))  # nor the primary, alone
    signal = admin_router._deletion_ledger_signal()
    assert signal["mirror_storage"] == "unidentified" and signal["identity_checked"] is True

    _identify(mirror)  # mounted again
    assert await cleanup() == (1, 0)
    assert [p.stem for p in mirror.glob("*.json")] == [user["user"]["id"]]


async def test_startup_refuses_an_unusable_mirror_in_production(identified, monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "environment", "production")
    assert check_storage(s) == []
    shutil.rmtree(s.deletion_ledger_mirror_dir)
    Path(s.deletion_ledger_mirror_dir).mkdir()
    [problem] = check_storage(s)
    assert (problem.key, problem.severity, problem.code) == (
        "ROVA_DELETION_LEDGER_MIRROR_DIR",
        "fatal",
        "ledger_mirror_unidentified",
    )
    monkeypatch.setattr(config_check, "check", lambda settings, environ=None: [])
    with pytest.raises(config_check.ConfigError, match="ROVA_DELETION_LEDGER_MIRROR_DIR"):
        config_check.enforce_startup(s, "api")
    monkeypatch.setattr(s, "environment", "development")
    assert {p.severity for p in check_storage(s)} == {"warning"}


async def test_restore_stays_restricted_while_a_location_is_unusable(client, databases, identified):  # noqa: F811
    w = await populate(client)
    taken = await backup.create()
    await delete_permanently(client, w.leaver)  # after the backup: only the mirror knows
    offsite = Path(get_settings().backup_offsite_dir) / taken.name
    mirror = Path(get_settings().deletion_ledger_mirror_dir)
    held = identified / "mirror-contents"
    shutil.copytree(mirror, held)
    lose_primary_filesystem(identified)
    await empty_database(databases)
    shutil.rmtree(mirror)
    mirror.mkdir()  # the mirror's mount did not come back

    with pytest.raises(backup.BackupError) as error:
        await backup.restore(offsite)
    assert error.value.code == "ledger_missing" and restricted() == "ledger_missing"
    recovery.reset_cache()
    assert (await client.get("/readyz")).json() == {"status": "recovery_restricted"}
    # Providing another copy does not lift the restriction while the configured mirror is unidentified.
    with pytest.raises(backup.BackupError, match="ledger_missing"):
        await backup.reconcile_backup(offsite, ledger=[held])

    shutil.rmtree(mirror)
    shutil.copytree(held, mirror)  # the mount is back, with its identity file and entries
    assert await backup.reconcile_backup(offsite) >= 0
    assert restricted() is None
    await assert_deleted_for_good(client, w)


async def test_losing_every_copy_keeps_restricted_mode_without_override(client, databases, identified):  # noqa: F811
    w = await populate(client)
    taken = await backup.create()
    await delete_permanently(client, w.leaver)
    artifact = identified / "artifact"
    shutil.copytree(taken, artifact)
    lose_primary_filesystem(identified)
    for directory in (Path(get_settings().deletion_ledger_mirror_dir), Path(get_settings().backup_offsite_dir)):
        shutil.rmtree(directory)
        _identify(directory)  # replacement storage, identified but empty: no surviving copy
    await empty_database(databases)
    assert get_settings().recovery_restricted is False  # no operator override is involved
    for _ in range(2):
        with pytest.raises(backup.BackupError, match="ledger_missing"):
            await backup.restore(artifact)
        assert restricted() == "ledger_missing"
    recovery.reset_cache()
    assert (await client.get("/readyz")).json() == {"status": "recovery_restricted"}


# --- NB-1: status files readable by the application user --------------------------------------------------------


def _as_app_user(fn: Callable[[], object]) -> object:
    """Run `fn` in a child process with the application's uid/gid and return its JSON-serialisable result."""
    r, wfd = os.pipe()
    pid = os.fork()
    if pid == 0:  # child
        os.close(r)
        code = 0
        try:
            try:  # some sandboxes forbid changing groups; files are 0600, so the uid alone decides access
                os.setgroups([])
                os.setgid(APP_UID)
            except PermissionError:
                pass
            os.setuid(APP_UID)
            out = json.dumps({"ok": fn()}, default=str)
        except BaseException as exc:  # noqa: BLE001
            out, code = json.dumps({"error": type(exc).__name__, "path": str(getattr(exc, "filename", ""))}), 1
        os.write(wfd, out.encode())
        os._exit(code)
    os.close(wfd)
    data = b""
    while chunk := os.read(r, 65536):
        data += chunk
    os.close(r)
    os.waitpid(pid, 0)
    return json.loads(data)


@pytest.fixture
def app_owned_storage(monkeypatch) -> Iterator[Path]:
    """A storage directory owned by the application user, reachable by it (pytest's tmp_path is root-only)."""
    base = Path(tempfile.mkdtemp(prefix="rova-nb1-"))
    base.chmod(0o711)
    storage_dir = base / "storage"
    storage_dir.mkdir()
    os.chown(storage_dir, APP_UID, APP_UID)
    s = get_settings()
    monkeypatch.setattr(s, "local_storage_dir", str(storage_dir))
    monkeypatch.setattr(s, "backup_dir", str(base / "backups"))
    monkeypatch.setattr(s, "backup_offsite_dir", None)
    monkeypatch.setattr(s, "deletion_ledger_mirror_dir", None)
    monkeypatch.setattr(s, "independent_storage_id", None)
    yield storage_dir
    shutil.rmtree(base, ignore_errors=True)


def _write_all_as_host() -> None:
    """What the root-run host tooling writes, under the umask `python -m app.ops.backup` sets."""
    s = get_settings()
    old = os.umask(0o077)
    try:
        deletion.report_ledger(deletion.read_own_ledger())
        status.write_storage_status(s, mirror="not_configured", offsite="not_configured", checked_at=deletion.utcnow())
        status.write_backup_status(
            s,
            status="ok",
            backup_id="synthetic",
            started_at=deletion.utcnow(),
            finished_at=deletion.utcnow(),
            offsite_copied=False,
            error_code=None,
        )
    finally:
        os.umask(old)


def _api_view() -> dict:
    signal = admin_router._deletion_ledger_signal()
    return {
        "ledger": signal["last_check"],
        "host_storage_check": signal["host_storage_check"],
        "backup": admin_router._backup_signal()["last"],
    }


@root_only
def test_status_files_written_as_root_are_readable_by_the_api_user(app_owned_storage):
    for _ in range(3):  # repeated runs keep owner and mode
        _write_all_as_host()
        s = get_settings()
        for path in (status.ledger_status_path(s), status.storage_status_path(s), status.backup_status_path(s)):
            st = path.stat()
            assert (st.st_uid, st.st_gid) == (APP_UID, APP_UID), path.name
            assert st.st_mode & 0o777 == 0o600, path.name  # never group- or world-readable
        ops = status.ledger_status_path(s).parent
        assert ops.stat().st_uid == APP_UID and ops.stat().st_mode & 0o777 == 0o700
        seen = _as_app_user(_api_view)
        assert "error" not in seen, seen
        view = seen["ok"]
        assert view["ledger"]["ok"] is True and view["ledger"] != status.UNREADABLE
        assert view["host_storage_check"]["mirror"] == "not_configured"
        assert view["backup"]["status"] == "ok"


@root_only
def test_a_root_owned_ops_directory_from_an_earlier_run_is_handed_back(app_owned_storage):
    ops = app_owned_storage / "ops"
    ops.mkdir(mode=0o700)  # as the unpatched tooling left it: root-owned, 0700
    (ops / "ledger-status.json").write_text("{}")
    os.chmod(ops / "ledger-status.json", 0o600)
    _write_all_as_host()
    assert ops.stat().st_uid == APP_UID
    assert _as_app_user(_api_view)["ok"]["ledger"]["ok"] is True


@root_only
def test_the_api_user_can_still_replace_a_status_file_written_as_root(app_owned_storage):
    _write_all_as_host()
    s = get_settings()

    def api_write() -> bool:  # the worker's account_cleanup rewrites the ledger status
        deletion.report_ledger(deletion.read_own_ledger())
        return status.read_ledger_status(get_settings())["ok"]

    assert _as_app_user(api_write) == {"ok": True}
    assert status.ledger_status_path(s).stat().st_uid == APP_UID
