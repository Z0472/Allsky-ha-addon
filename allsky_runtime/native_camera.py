"""Apply native WebUI camera changes in the worker that owns USB access."""
import argparse
from collections import Counter
from datetime import datetime
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from activation import camera_choices, coordinates
from native_service import send_request
from settings_stage import atomic, syncdir

MODEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ._+-]{0,62}")
JOURNAL = "native-camera-rollback"
GENERIC = {"settings.json", "cc.json", "cc.json-OLD", "options.json", "connected_cameras.txt"}


def profile_files(model, backend="ZWO"):
    if (not isinstance(model, str) or not MODEL.fullmatch(model)
            or backend not in ("ZWO", "RPi")
            or (backend == "RPi" and model != "HQ")):
        raise ValueError("Invalid camera profile")
    suffix = backend + "_" + model.replace(" ", "_") + ".json"
    return {"settings_" + suffix, "cc_" + suffix}


def journal_profiles(saved):
    record = json.loads((saved / "profiles.json").read_text())
    if not isinstance(record, list) or len(record) not in (2, 4):
        raise ValueError("Invalid camera rollback journal")
    old, new = record[:2]
    old_backend, new_backend = record[2:] if len(record) == 4 else ("ZWO", "ZWO")
    return old, new, old_backend, new_backend


def snapshot(state, old_model, new_model, old_backend="ZWO", new_backend="ZWO"):
    """Copy the native files makeChanges may replace. Preserve hardlink groups."""
    config = state / "config"
    names = (GENERIC | profile_files(old_model, old_backend)
             | profile_files(new_model, new_backend))
    journal = state / JOURNAL
    if journal.exists():
        raise RuntimeError("An earlier camera change needs recovery")
    with tempfile.TemporaryDirectory(prefix=".camera-prepare-", dir=state) as tmp:
        saved = Path(tmp) / "saved"
        saved.mkdir()
        links = {}
        for name in sorted(names):
            source = config / name
            if source.is_symlink():
                raise ValueError("Unexpected symlink in native camera profile")
            if not source.exists():
                continue
            stat = source.stat()
            inode = (stat.st_dev, stat.st_ino)
            if inode in links:
                os.link(links[inode], saved / name)
            else:
                shutil.copy2(source, saved / name)
                with (saved / name).open("rb") as stream:
                    os.fsync(stream.fileno())
                links[inode] = saved / name
        atomic(saved / "profiles.json", json.dumps([old_model, new_model, old_backend, new_backend]).encode())
        saved.rename(journal)
        syncdir(state)


def finish_snapshot(state):
    # Flush the active profile before dropping the rollback journal.
    saved = state / JOURNAL
    old, new, old_backend, new_backend = journal_profiles(saved)
    config = state / "config"
    for name in (GENERIC | profile_files(old, old_backend)
                 | profile_files(new, new_backend)):
        file = config / name
        if file.is_file():
            with file.open("rb") as stream:
                os.fsync(stream.fileno())
    syncdir(config)
    discard_snapshot(state)


def discard_snapshot(state):
    # Rename first so a crash during cleanup cannot leave a partial rollback journal.
    with tempfile.TemporaryDirectory(prefix=".camera-done-", dir=state) as tmp:
        (state / JOURNAL).rename(Path(tmp) / "saved")
        syncdir(state)


def recover(state):
    state = Path(state)
    saved = state / JOURNAL
    if not saved.exists():
        return
    old_model, new_model, old_backend, new_backend = journal_profiles(saved)
    config = state / "config"
    names = (GENERIC | profile_files(old_model, old_backend)
             | profile_files(new_model, new_backend))
    # Replacing from fresh copies keeps the backup intact until every link is restored.
    with tempfile.TemporaryDirectory(prefix=".camera-restore-", dir=config) as tmp:
        links = {}
        for name in sorted(names):
            if not (saved / name).exists():
                (config / name).unlink(missing_ok=True)
                continue
            inode = (saved / name).stat().st_ino
            copy = Path(tmp) / name
            if inode in links:
                os.link(links[inode], copy)
            else:
                shutil.copy2(saved / name, copy)
                with copy.open("rb") as stream:
                    os.fsync(stream.fileno())
            copy.replace(config / name)
            links[inode] = config / name
        syncdir(config)
    discard_snapshot(state)


def choose_camera(choices, previous, model, number):
    if not choices:
        raise ValueError("No USB ZWO camera detected; check the connection and use Refresh again.")
    counts = Counter(c["model"] for c in choices)
    if model is None:
        if counts[previous] == 1:
            model = previous
        elif len(choices) == 1:
            model = choices[0]["model"]
        else:
            # The old camera is missing or ambiguous. Publish choices before asking
            # the user to select one. Never implicitly activate the first USB device.
            if not any(count == 1 for count in counts.values()):
                raise ValueError("Identical ZWO models cannot be distinguished; connect one and refresh.")
            return None
    matches = [c for c in choices if c["model"] == model]
    if len(matches) != 1:
        raise ValueError("The selected model is missing or connected more than once. Check USB and refresh.")
    if number is not None and number != matches[0]["number"]:
        raise ValueError("The selected USB camera number has changed; refresh the list.")
    return matches[0]


def list_models(config, choices, run, home):
    """Refresh only the native selector when switching requires an explicit choice."""
    caps = json.loads((config / "cc.json").read_text())
    # Retain the active camera as the current value until the user picks a replacement.
    # HTML would otherwise silently preselect the first device on an unrelated save.
    models = dict.fromkeys([caps["cameraModel"]] + [c["model"] for c in choices])
    caps["cameraModels"] = [{"value": model, "label": model} for model in models]
    with tempfile.TemporaryDirectory(dir=config) as tmp:
        temp = Path(tmp)
        (temp / "cc.json").write_text(json.dumps(caps))
        run([str(home / "scripts/createAllskyOptions.php"), "--cc-file", str(temp / "cc.json"),
             "--options-file", str(temp / "options.json")], 60)
        atomic(config / "options.json", (temp / "options.json").read_bytes())


def configure_camera(state, home, run, choice, previous):
    """Use the same native profile generator used for WebUI model selection."""
    config = state / "config"
    chosen = choice["model"]
    specific = config / ("settings_ZWO_" + chosen.replace(" ", "_") + ".json")
    before = json.loads(specific.read_text()) if specific.exists() else None
    run(["bash", str(home / "scripts/makeChanges.sh"), "--cameraTypeOnly", "--from", "WebUI",
         "cameranumber", "Camera Number", str(previous["cameranumber"]), str(choice["number"]),
         "cameramodel", "Camera Model", previous["cameramodel"], chosen], 90)
    settings_path = config / "settings.json"
    settings = json.loads(settings_path.read_text())
    caps = json.loads((config / "cc.json").read_text())
    expected = ("ZWO", chosen, choice["number"])
    if ((settings.get("cameratype"), settings.get("cameramodel"), int(settings.get("cameranumber", -1))) != expected
            or (caps.get("cameraType"), caps.get("cameraModel"), int(caps.get("cameraNumber", -1))) != expected
            or not settings_path.samefile(specific)):
        raise ValueError("Native profile does not match the selected ZWO camera")
    # makeChanges resets both overlay fields even when refreshing an existing profile.
    # Restore that profile's configured overlays and initialize valid site metadata on a
    # new camera when the upstream build omits any of those carried-forward settings.
    if before is not None:
        for field in ("daytimeoverlay", "nighttimeoverlay"):
            if field in before:
                settings[field] = before[field]
    else:
        for field in ("latitude", "longitude", "locale", "uselogin",
                      "useremotewebsite", "useremoteserver", "uselocalwebsite", "showonmap"):
            if field in previous:
                settings[field] = previous[field]
    coordinates(settings["latitude"], settings["longitude"])
    save_native_settings(settings_path, settings)


def save_native_settings(settings_path, settings):
    """Record the native first save without replacing the profile inode."""
    if not settings.get("lastchanged"):
        settings["lastchanged"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    # In-place write keeps the native model-specific hardlink. A durable journal
    # covers interruption here and is replayed before normal bootstrap starts.
    with settings_path.open("w") as stream:
        json.dump(settings, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def change_camera(data, state, home, run, running, stop, start, update_variables):
    if set(data) != {"model", "number", "restart"} or type(data["restart"]) is not bool:
        raise ValueError("Invalid camera operation")
    model, number = data["model"], data["number"]
    if model is not None:
        profile_files(model)
    if number is not None and (model is None or type(number) is not int or not 0 <= number <= 9):
        raise ValueError("Invalid ZWO camera number")
    config = state / "config"
    with (state / "provision.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        previous = json.loads((config / "settings.json").read_text())
        if previous.get("cameratype") != "ZWO":
            raise ValueError("This release supports USB ZWO cameras only.")
        inventory = run([str(home / "bin/zwo-inventory")], 15)
        choices = camera_choices(inventory)
        target = choose_camera(choices, previous["cameramodel"], model, number)
        snapshot(state, previous["cameramodel"], target["model"] if target else previous["cameramodel"])
        stopped = False
        try:
            if target:
                stop()
                stopped = True
            atomic(config / "connected_cameras.txt", inventory.encode())
            if target:
                configure_camera(state, home, run, target, previous)
                # USB devices can disappear or be renumbered during native provisioning.
                fresh = camera_choices(run([str(home / "bin/zwo-inventory")], 15))
                if choose_camera(fresh, previous["cameramodel"], target["model"], target["number"]) != target:
                    raise ValueError("USB camera changed during setup")
                update_variables()
                if data["restart"]:
                    start()
            else:
                list_models(config, choices, run, home)
            finish_snapshot(state)
        except BaseException:
            if stopped:
                stop()
            recover(state)
            update_variables()
            if stopped and running:
                try:
                    start()
                except Exception as resume_error:
                    print("Previous camera profile restored; resume failed:", resume_error,
                          file=sys.stderr, flush=True)
            raise
        return ("Camera list refreshed. Select the intended Camera Model and save changes."
                if target is None else "Camera profile ready: " + target["model"])



def switch_backend(data, state, home, run, running, stop, start, update_variables):
    """Switch native backend with rollback, never altering upstream scripts."""
    if (set(data) != {"backend", "restart"} or
            data["backend"] not in ("ZWO", "RPi") or
            type(data["restart"]) is not bool):
        raise ValueError("Invalid backend request")
    from camera_inventory import (
        selected_inventory, rpi_discover, clean_native_rpi_inventory, rpi_choices,
    )
    target_backend = data["backend"]
    config = state / "config"
    with (state / "provision.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        previous = json.loads((config / "settings.json").read_text())
        old_backend = previous.get("cameratype")
        if old_backend not in ("ZWO", "RPi") or old_backend == target_backend:
            raise ValueError("Select a different supported camera backend")
        old_model = previous.get("cameramodel")
        profile_files(old_model, old_backend)
        inventory, choices = selected_inventory(run, home, state, target_backend)
        if target_backend == "RPi":
            target = {"number": 0, "type": "RPi", "model": "HQ"}
            if choices != [target]:
                raise ValueError("A single Raspberry Pi HQ / IMX477 was not detected")
        else:
            if len(choices) != 1 or choices[0]["type"] != "ZWO":
                raise ValueError("Connect exactly one ZWO camera before switching back")
            target = choices[0]
        if not isinstance(previous.get("cameranumber"), int):
            raise ValueError("Invalid current camera number")
        # A completed native profile for either backend is preserved, including
        # settings.json/cc.json hardlinks. A crash replays this journal at boot.
        snapshot(state, old_model, target["model"], old_backend, target_backend)
        stopped = False
        try:
            stop()
            stopped = True
            atomic(config / "connected_cameras.txt", inventory.encode())
            # The pinned native WebUI path rescans CSI inside makeChanges.sh.
            # On real HAOS this native helper produces eight empty camera slots
            # after the valid IMX477; capture_RPi can then segfault on the
            # malformed inventory. Use the upstream installer mode only for the
            # RPi transition: it consumes our independently validated inventory
            # without a second rescan, and still builds the original native
            # capabilities and camera-specific settings/profile hardlinks.
            # The camera worker already stopped capture before this point.
            native_args = ["bash", str(home / "scripts/makeChanges.sh"),
                           "--cameraTypeOnly", "--from",
                           "install" if target_backend == "RPi" else "WebUI",
                           "cameranumber", "Camera Number",
                           str(previous["cameranumber"]), str(target["number"])]
            if target_backend == "RPi":
                native_args.extend(["cameramodel", "Camera Model",
                                    old_model, target["model"]])
            native_args.extend(["cameratype", "Camera Type",
                                old_backend, target_backend])
            try:
                run(native_args, 150)
            except subprocess.CalledProcessError as exc:
                # The worker's subprocess wrapper keeps stdout/stderr, but
                # Python's generic CalledProcessError hides both from WebUI.
                # Preserve a bounded, actionable diagnostic in app logs.
                diagnostic = str(exc.stderr or exc.stdout or "")[-2000:]
                print("Native camera setup failed: backend=" + target_backend
                      + " exit=" + str(exc.returncode) + "\n" + diagnostic,
                      file=sys.stderr, flush=True)
                raise RuntimeError("Native " + target_backend +
                                   " camera provisioning failed (exit " +
                                   str(exc.returncode) + "); check app logs") from exc
            if target_backend == "RPi":
                # Original native generator may rescan and reintroduce blank
                # metadata slots. Clean only proven-empty records in persistent
                # camera data, never patch the original Allsky helper.
                connected = config / "connected_cameras.txt"
                native_rows = connected.read_text()
                cleaned = clean_native_rpi_inventory(native_rows)
                rpi_rows = [line for line in cleaned.splitlines()
                            if line.startswith("camera\tRPi\t")]
                if rpi_choices("\n".join(rpi_rows)) != [target]:
                    raise ValueError("Native RPi camera inventory changed during switch")
                if cleaned != native_rows:
                    atomic(connected, cleaned.encode())
            settings_path = config / "settings.json"
            settings = json.loads(settings_path.read_text())
            capabilities = json.loads((config / "cc.json").read_text())
            expected = (target_backend, target["model"], target["number"])
            if ((settings.get("cameratype"), settings.get("cameramodel"),
                    int(settings.get("cameranumber", -1))) != expected or
                    (capabilities.get("cameraType"), capabilities.get("cameraModel"),
                     int(capabilities.get("cameraNumber", -1))) != expected or
                    not settings_path.samefile(
                        config / ("settings_" + target_backend + "_" +
                                  target["model"].replace(" ", "_") + ".json"))):
                raise ValueError("Native camera profile did not match selected backend")
            if (settings.get("latitude") != previous.get("latitude") or
                    settings.get("longitude") != previous.get("longitude")):
                raise ValueError("Native camera change unexpectedly modified location")
            coordinates(settings["latitude"], settings["longitude"])
            if target_backend == "RPi":
                from activation import validate_rpi_capture_settings
                validate_rpi_capture_settings(settings,
                                              json.loads((config / "options.json").read_text()))
                if target not in rpi_discover(run, home):
                    raise ValueError("HQ camera disappeared during switch")
            else:
                fresh = camera_choices(run([str(home / "bin/zwo-inventory")], 15))
                if target not in fresh:
                    raise ValueError("USB ZWO camera disappeared during switch")
            # Only mark a new backend profile configured after validating
            # settings, location and camera, while rollback is still active.
            if not settings.get("lastchanged"):
                save_native_settings(settings_path, settings)
            update_variables()
            if data["restart"]:
                start()
            finish_snapshot(state)
        except BaseException:
            if stopped:
                stop()
            recover(state)
            update_variables()
            if stopped and running:
                try:
                    start()
                except Exception as resume_error:
                    print("Previous camera profile restored; resume failed:",
                          resume_error, file=sys.stderr, flush=True)
            raise
        return "Native " + target_backend + " " + target["model"] + " profile ready"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--restart", action="store_true")
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("refresh")
    select = sub.add_parser("select")
    select.add_argument("model")
    select.add_argument("number", type=int, nargs="?")
    switch = sub.add_parser("switch")
    switch.add_argument("backend", choices=("RPi", "ZWO"))
    args = parser.parse_args()
    camera = ({"backend": args.backend, "restart": args.restart}
              if args.action == "switch" else
              {"model": getattr(args, "model", None),
               "number": getattr(args, "number", None), "restart": args.restart})
    print(send_request({"action": "camera", "camera": camera}, timeout=240))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
