"""Recover interrupted fresh native camera installations without erasing data."""
import fcntl
import json
import os
from pathlib import Path
import re

from settings_stage import atomic, syncdir

JOURNAL = "first-camera-transaction.json"
GENERIC = {"settings.json", "cc.json", "cc.json-OLD", "options.json", "connected_cameras.txt"}


def profile_names(backend, model):
    if not isinstance(model, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._+-]{0,62}", model):
        raise ValueError("Invalid first camera model")
    if backend != "ZWO" and (backend, model) != ("RPi", "HQ"):
        raise ValueError("Unsupported first camera type")
    suffix = backend + "_" + model.replace(" ", "_") + ".json"
    return GENERIC | {"settings_" + suffix, "cc_" + suffix}


def existing(config):
    return {p.name for p in list(config.glob("settings*.json")) + list(config.glob("cc*.json"))
            + [config / n for n in GENERIC] if p.exists() or p.is_symlink()}


def begin(state, chosen):
    state = Path(state)
    config, journal = state / "config", state / JOURNAL
    profile_names(chosen["type"], chosen["model"])
    if state.is_symlink() or config.is_symlink() or not config.is_dir():
        raise ValueError("Unsafe first camera state")
    if existing(config) or journal.exists() or journal.is_symlink():
        raise ValueError("Existing or partial configuration; no overwrite")
    atomic(journal, json.dumps({"type": chosen["type"], "model": chosen["model"]}).encode())


def recorded(state):
    journal = state / JOURNAL
    if journal.is_symlink() or not journal.is_file() or journal.stat().st_size > 512:
        raise ValueError("Invalid first camera journal")
    record = json.loads(journal.read_text())
    if not isinstance(record, dict) or set(record) != {"type", "model"}:
        raise ValueError("Invalid first camera journal fields")
    return profile_names(record["type"], record["model"])


def rollback(state):
    state = Path(state)
    config, journal = state / "config", state / JOURNAL
    if not journal.exists() and not journal.is_symlink():
        return False
    if state.is_symlink() or config.is_symlink() or not config.is_dir():
        raise ValueError("Unsafe first camera state")
    names = existing(config)
    if not names.issubset(recorded(state)):
        raise ValueError("Unexpected existing camera files; refusing recovery")
    if any((config / n).is_symlink() or not (config / n).is_file() for n in names):
        raise ValueError("Unexpected non-regular camera file; refusing recovery")
    for name in names:
        (config / name).unlink()
    syncdir(config)
    # Remove consent before the journal so interrupted recovery is repeatable.
    (state / "guided-capture.json").unlink(missing_ok=True)
    syncdir(state)
    journal.unlink()
    syncdir(state)
    return True


def finish(state, chosen):
    state = Path(state)
    config, journal = state / "config", state / JOURNAL
    names = recorded(state)
    if names != profile_names(chosen["type"], chosen["model"]):
        raise ValueError("First camera transaction changed")
    suffix = chosen["type"] + "_" + chosen["model"].replace(" ", "_") + ".json"
    required = names - {"cc.json-OLD"}
    if existing(config) != required:
        raise ValueError("Incomplete native first camera files")
    for name in required:
        path = config / name
        if path.is_symlink() or not path.is_file() or path.stat().st_size == 0:
            raise ValueError("Invalid native first camera file")
        with path.open("rb") as stream:
            os.fsync(stream.fileno())
    for name in ("settings", "cc"):
        if not (config / (name + ".json")).samefile(config / (name + "_" + suffix)):
            raise ValueError("Native camera hardlink missing")
    caps = json.loads((config / "cc.json").read_text())
    if (caps.get("cameraType"), caps.get("cameraModel"), int(caps.get("cameraNumber", -1))) != (
            chosen["type"], chosen["model"], chosen["number"]):
        raise ValueError("Native capabilities do not match selection")
    options = json.loads((config / "options.json").read_text())
    if not isinstance(options, list) or not options or not caps.get("controls"):
        raise ValueError("Incomplete native options or capabilities")
    syncdir(config)
    journal.unlink()
    syncdir(state)


def recover_on_start(state):
    state = Path(state)
    if not (state / JOURNAL).exists() and not (state / JOURNAL).is_symlink():
        return False
    with (state / "provision.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return rollback(state)
