"""Offline application of a staged native night flow.

Call only
before acquisition starts, under the configuration owner's lock.
"""
import hashlib
import json
from pathlib import Path
import os
import tempfile
import fcntl
from stage_plan import prepare

def atomic(path, raw):
    fd, tmp = tempfile.mkstemp(prefix=".module-stage-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, path)
        fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

def apply_staged(state, upstream_modules, cleanup_native):
    state = Path(state)
    flow = state / "config/modules/postprocessing_night.json"
    pending = state / "modules-pending.json"
    journal = state / "modules-transaction.json"
    with (state / "modules-edit.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if any(p.is_symlink() for p in (flow, pending, journal)):
            raise ValueError("Unexpected symlink in module configuration")
        if journal.exists():
            record = json.loads(journal.read_text())
            current = hashlib.sha256(flow.read_bytes()).hexdigest()
            if current == record["after"]:
                pending.unlink(missing_ok=True)
                journal.unlink()
                return "applied"
            if current != record["before"]:
                raise RuntimeError("Unexpected module flow during recovery")
            # Cleanup must be idempotent; retry from the unchanged flow.
            journal.unlink()
        if not pending.exists():
            return "idle"
        if pending.is_symlink() or flow.is_symlink():
            raise ValueError("Unexpected symlink in module configuration")
        raw = flow.read_bytes()
        new, cleanup = prepare(raw, upstream_modules, json.loads(pending.read_text()))
        atomic(state / "modules-before-edit.json", raw)
        atomic(journal, json.dumps({
            "before": hashlib.sha256(raw).hexdigest(),
            "after": hashlib.sha256(new).hexdigest(),
        }).encode())
        for module in cleanup:
            cleanup_native(module)
        atomic(flow, new)
        pending.unlink()
        journal.unlink()
        return "applied"
