"""Offline selection of the provisioned generic ZWO overlay.

Invoke before the launcher starts either service, never
from PHP or on the strength of status.json.
Reuse the runtime settings transaction primitives; keep a distinct journal.
"""
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import stat

from settings_stage import atomic, digest, paths, syncdir

CORE = "overlay-ZWO.json"
USER = "overlay-ha-ZWO.json"
SLOTS = {"daytimeoverlay", "nighttimeoverlay"}
LIMIT = 2 * 1024 * 1024
JOURNAL = "overlay-selection-transaction.json"
BACKUP = "overlay-selection-before.json"
TEMP_LINK = ".ha-overlay-selection-link"
PENDING = "overlay-selection-pending.json"
RECEIPT = "overlay-selection-receipt.json"
RESULT = "overlay-selection-result.json"


def exists(path):
    return path.exists() or path.is_symlink()


def read(path, links=(1,)):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink not in links or info.st_size > LIMIT:
            raise ValueError("Unsafe selection file")
        raw = stream.read(LIMIT + 1)
        if len(raw) > LIMIT:
            raise ValueError("Selection file too large")
        return raw


@contextmanager
def locked(state):
    for directory in (state, state / "config"):
        if directory.is_symlink() or not directory.is_dir():
            raise ValueError("Unsafe selection directory")
    lock = state / "settings-edit.lock"
    fd = os.open(lock, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    with os.fdopen(fd, "r+b") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError("Unsafe settings lock")
        fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for name in ("settings-pending.json", "settings-transaction.json", "config/.ha-settings-link"):
            if exists(state / name):
                raise ValueError("Acquisition settings transaction pending")
        yield


def validate_templates(config, trusted, expected):
    overlay = config / "overlay"
    for directory in (overlay, overlay / "config", overlay / "myTemplates"):
        if directory.is_symlink() or not directory.is_dir():
            raise ValueError("Unsafe overlay directory")
    core = read(overlay / "config" / CORE)
    user_path = overlay / "myTemplates" / USER
    if (exists(overlay / "config" / USER)
            or exists(overlay / "myTemplates" / CORE)):
        raise ValueError("Ambiguous native template name")
    if (digest(core) != expected or core != read(trusted)
            or core != read(user_path)
            or stat.S_IMODE(user_path.stat().st_mode) != 0o600):
        raise ValueError("Only an unchanged private pinned generic copy is supported")


def settings_paths(config, old):
    if old.get("cameratype") != "ZWO" or old.get("cameranumber") not in (0, "0"):
        raise ValueError("Only the configured single ZWO camera is supported")
    return paths(config, old)


def publish_link(generic, specific):
    temp = generic.parent / TEMP_LINK
    os.link(specific, temp)
    os.replace(temp, generic)
    syncdir(generic.parent)


def recover(state):
    """Repair a direct offline transaction, not a staged request."""
    state = Path(state)
    with locked(state):
        if exists(state / PENDING) or exists(state / RECEIPT):
            raise ValueError("Use staged selection recovery")
        return _recover_locked(state)


def _recover_locked(state):
    config = state / "config"
    journal = state / JOURNAL
    if not exists(journal):
        return "idle"
    record = json.loads(read(journal))
    if not isinstance(record, dict) or set(record) != {"before", "after"}:
        raise ValueError("Invalid overlay selection journal")
    backup = read(state / BACKUP)
    if digest(backup) != record["before"] or record["before"] == record["after"]:
        raise ValueError("Invalid overlay selection backup")
    generic, specific = settings_paths(config, json.loads(backup))
    temp = config / TEMP_LINK
    specific_raw = read(specific, (1, 2))
    generic_raw = read(generic, (1, 2))
    current = digest(specific_raw)
    if current == record["before"]:
        if (generic_raw != backup or not generic.samefile(specific)
                or specific.stat().st_nlink != 2 or exists(temp)):
            raise ValueError("Unexpected pre-commit settings links")
        outcome = "not_applied"
    elif current == record["after"]:
        if generic.samefile(specific):
            if specific.stat().st_nlink != 2 or exists(temp):
                raise ValueError("Unexpected committed settings links")
        else:
            if generic_raw != backup or generic.stat().st_nlink != 1:
                raise ValueError("Unexpected previous settings bytes")
            if exists(temp):
                # A crash can occur after link() and before replace().
                if (temp.is_symlink() or not temp.samefile(specific)
                        or specific.stat().st_nlink != 2):
                    raise ValueError("Unexpected temporary settings link")
                temp.unlink()
            if specific.stat().st_nlink != 1:
                raise ValueError("Unexpected settings alias")
            publish_link(generic, specific)
        outcome = "applied"
    else:
        raise ValueError("Unexpected settings transaction content")
    journal.unlink()
    syncdir(state)
    return outcome


def _request_scope(request):
    if not isinstance(request, dict) or set(request) != {"base", "template", "slots", "target"}:
        raise ValueError("Invalid overlay selection request")
    slots, target = request["slots"], request["target"]
    if (not isinstance(slots, list) or not slots
            or any(not isinstance(s, str) or s not in SLOTS for s in slots)
            or len(set(slots)) != len(slots) or target not in (CORE, USER)):
        raise ValueError("Invalid overlay selection scope")
    return slots, target


def _current(config):
    raw = read(config / "settings.json", (2,))
    old = json.loads(raw)
    generic, specific = settings_paths(config, old)
    if read(specific, (2,)) != raw or not generic.samefile(specific):
        raise ValueError("Native settings hardlink mismatch")
    return raw, old, generic, specific


def _plan(state, trusted, request):
    config = state / "config"
    slots, target = _request_scope(request)
    if exists(state / JOURNAL) or exists(config / TEMP_LINK):
        raise ValueError("Recover overlay selection first")
    validate_templates(config, trusted, request["template"])
    raw, old, generic, specific = _current(config)
    if digest(raw) != request["base"]:
        raise ValueError("Settings changed since review")
    source = CORE if target == USER else USER
    if any(old.get(slot) != source for slot in slots):
        raise ValueError("Only explicit generic core/user transitions are supported")
    new = dict(old)
    for slot in slots:
        new[slot] = target
    payload = (json.dumps(new, indent=2, ensure_ascii=False) + "\n").encode()
    return raw, payload, generic, specific


def _commit(state, plan):
    raw, payload, generic, specific = plan
    # Backup and journal are durable before the authoritative name changes.
    atomic(state / BACKUP, raw)
    atomic(state / JOURNAL, json.dumps({"before": digest(raw), "after": digest(payload)}).encode())
    atomic(specific, payload)
    publish_link(generic, specific)
    (state / JOURNAL).unlink()
    syncdir(state)
    return digest(payload)


def select(state, trusted, request):
    """Select/deselect only an unchanged generic private copy in explicit slots."""
    state, trusted = Path(state), Path(trusted)
    with locked(state):
        if exists(state / PENDING) or exists(state / RECEIPT):
            raise ValueError("Staged selection pending")
        return _commit(state, _plan(state, trusted, request))


def _finish(state, receipt):
    # Result precedes removing the pending request; receipt is removed last.
    result = {"status": "applied", "request": receipt["request"], "settings": receipt["after"]}
    atomic(state / RESULT, json.dumps(result).encode())
    (state / PENDING).unlink()
    syncdir(state)
    (state / RECEIPT).unlink()
    syncdir(state)
    return "applied"


def _valid_receipt(receipt):
    return (isinstance(receipt, dict) and set(receipt) == {"request", "before", "after"}
            and all(isinstance(v, str) and len(v) == 64
                    and all(c in "0123456789abcdef" for c in v) for v in receipt.values())
            and receipt["before"] != receipt["after"])


def apply_pending(state, trusted):
    """Consume one private staged selection during exclusive pre-service startup.

    No web authorization is provided here. Caller must guarantee both camera
    and web roles are stopped. Invalid or ambiguous state is retained and
    raises, so a future launcher can fail closed rather than start capture.
    """
    state, trusted = Path(state), Path(trusted)
    config = state / "config"
    with locked(state):
        pending, receipt_path = state / PENDING, state / RECEIPT
        receipt = json.loads(read(receipt_path)) if exists(receipt_path) else None
        if exists(receipt_path) and not _valid_receipt(receipt):
            raise ValueError("Invalid staged overlay receipt")
        if not exists(pending):
            if receipt is None:
                if exists(state / JOURNAL) or exists(config / TEMP_LINK):
                    raise ValueError("Unassociated overlay selection transaction")
                return "idle"
            expected = {"status": "applied", "request": receipt["request"], "settings": receipt["after"]}
            if (exists(state / JOURNAL) or exists(config / TEMP_LINK)
                    or json.loads(read(state / RESULT)) != expected
                    or digest(_current(config)[0]) != receipt["after"]):
                raise ValueError("Incomplete staged overlay result")
            receipt_path.unlink()
            syncdir(state)
            return "applied"
        pending_raw = read(pending)
        request = json.loads(pending_raw)
        _request_scope(request)
        request_hash = digest(pending_raw)
        if receipt is None:
            plan = _plan(state, trusted, request)
            receipt = {"request": request_hash, "before": digest(plan[0]), "after": digest(plan[1])}
            atomic(receipt_path, json.dumps(receipt).encode())
        else:
            if receipt["request"] != request_hash or receipt["before"] != request["base"]:
                raise ValueError("Staged overlay request changed")
        # Only recover a journal bound to this exact request and planned output.
        if exists(state / JOURNAL):
            if json.loads(read(state / JOURNAL)) != {k: receipt[k] for k in ("before", "after")}:
                raise ValueError("Unassociated overlay selection journal")
            _recover_locked(state)
        if exists(config / TEMP_LINK):
            raise ValueError("Unexpected temporary overlay link")
        current = digest(_current(config)[0])
        if current == receipt["before"]:
            plan = _plan(state, trusted, request)
            if digest(plan[1]) != receipt["after"]:
                raise ValueError("Staged overlay plan changed")
            _commit(state, plan)
        elif current != receipt["after"]:
            raise ValueError("Unexpected staged overlay settings")
        validate_templates(config, trusted, request["template"])
        if digest(_current(config)[0]) != receipt["after"]:
            raise ValueError("Staged overlay settings not committed")
        return _finish(state, receipt)
