"""Discover original camera backends without overwriting active configuration."""
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from activation import camera_choices

HOME = Path("/opt/runtime/allsky")


def _empty_native_rpi_slot(fields):
    """Recognize only genuinely empty entries from the native Allsky helper."""
    return (len(fields) == 17 and fields[:2] == ["camera", "RPi"]
            and re.fullmatch(r"[0-9]", fields[2]) is not None
            and fields[3:8] == ["", "0", "", "0", "0"]
            and all(value in ("", "0", "0.00") for value in fields[8:]))


def clean_native_rpi_inventory(inventory):
    """Drop only empty camera records and their own synthetic Flip defaults."""
    lines = []
    after_empty = False
    for line in inventory.splitlines(keepends=True):
        fields = line.rstrip("\r\n").split("\t")
        if _empty_native_rpi_slot(fields):
            after_empty = True
            continue
        # getRPiCameraInfo.sh emits this one control even for an empty slot.
        # Without the slot header capture_RPi assigns it to the preceding HQ.
        skip = after_empty and fields == [
            "libcamera", "Flip", "Flip: 0->None 1->Horiz 2->Vert 3->Both",
            "3", "0", "0", "NOT_SET", "ASI_FALSE", "ASI_TRUE", "ASI_FLIP"]
        after_empty = False
        if skip:
            continue
        lines.append(line)
    return "".join(lines)


def rpi_choices(inventory):
    """Accept one real HQ at index zero; never count blank metadata slots."""
    result = []
    indices = set()
    for line in inventory.splitlines():
        if not line or line.startswith("#") or line.startswith("libcamera\t"):
            continue
        fields = line.split("\t")
        if (len(fields) != 17 or fields[:2] != ["camera", "RPi"]
                or not re.fullmatch(r"[0-9]", fields[2])):
            raise ValueError("Invalid native RPi camera inventory")
        if _empty_native_rpi_slot(fields):
            continue
        number = int(fields[2])
        if (number in indices or not fields[3] or not fields[5]
                or not fields[6].isdigit() or not fields[7].isdigit()
                or int(fields[6]) < 1 or int(fields[7]) < 1):
            raise ValueError("Duplicate or incomplete native RPi camera")
        indices.add(number)
        if number == 0 and fields[3] == "imx477" and fields[5] == "HQ":
            if fields[6:8] != ["3040", "4056"]:
                raise ValueError("Unexpected HQ sensor dimensions")
            result.append({"number": 0, "type": "RPi", "model": "HQ"})
    if len(indices) > 1:
        raise ValueError("Only one CSI camera is supported in this candidate")
    return result


def rpi_listing_choices(listing):
    """Read the CLI's enumeration only; this command must never take an exposure."""
    cameras = []
    for line in listing.splitlines():
        if not re.match(r"^[0-9]+\s*:", line):
            continue
        match = re.fullmatch(r"([0-9]+)\s*:\s*([A-Za-z0-9_-]+)\s+\[([0-9]+)x([0-9]+)(?: [^\]\r\n]+)?\]\s+\([^\r\n]+\)\s*", line)
        if not match:
            raise ValueError("Invalid RPi camera listing")
        cameras.append(match.groups())
    if len(cameras) > 1:
        raise ValueError("Only one CSI camera is supported in this candidate")
    if cameras == [("0", "imx477", "4056", "3040")]:
        return [{"number": 0, "type": "RPi", "model": "HQ"}]
    return []


def rpi_discover(run, home):
    cli = shutil.which("rpicam-still")
    if not cli or not (Path(home) / "bin/capture_RPi").is_file():
        return []
    # Combine CLI stderr and stdout exactly as upstream discovery does.
    listing = run(["/bin/bash", "-c", 'exec "$1" --list-cameras --verbose 2>&1', "_", cli], 20)
    return rpi_listing_choices(listing)


def rpi_inventory(run, home, state):
    """Collect native capabilities after explicit capture/setup consent only."""
    home, state = Path(home), Path(state)
    if not rpi_discover(run, home):
        return ""
    cli = shutil.which("rpicam-still")
    with tempfile.TemporaryDirectory(prefix=".rpi-inventory-", dir=state) as d:
        isolated = Path(d)
        for name in ("variables.sh", "scripts", "version", "config_repo", "bin"):
            (isolated / name).symlink_to(home / name)
        (isolated / "tmp").mkdir()
        (isolated / "config").mkdir()
        shutil.copyfile(home / "config_repo/RPi_camera_info.txt.repo",
                        isolated / "config/RPi_camera_info.txt")
        args = ["/usr/bin/env", "-u", "ALLSKY_VARIABLE_SET",
                "ALLSKY_HOME=" + str(isolated), "/bin/bash",
                str(home / "scripts/utilities/getRPiCameraInfo.sh"),
                "--cmd", cli, "--info-only"]
        output = run(args, 50)
        native = (isolated / "config/connected_cameras.txt").read_text()
        if output != native:
            raise ValueError("RPi discovery output differs from native inventory")
        rpi_choices(native)
        return clean_native_rpi_inventory(native)


def selected_inventory(run, home, state, backend):
    if backend == "ZWO":
        raw = run([str(Path(home) / "bin/zwo-inventory")], 15)
        return raw, camera_choices(raw)
    if backend == "RPi":
        raw = rpi_inventory(run, home, state)
        return raw, rpi_choices(raw)
    raise ValueError("Unsupported camera type")


def discover(run, home, state):
    choices, errors = [], []
    for backend in ("ZWO", "RPi"):
        try:
            if backend == "RPi":
                # The upstream capability helper takes a real metadata exposure.
                # A waiting first-start page must only enumerate camera names.
                found = rpi_discover(run, home)
            else:
                _, found = selected_inventory(run, home, state, backend)
            choices.extend(found)
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            # One failing backend must not hide a connected camera of the other type.
            print(f"{backend} camera discovery failed: {type(exc).__name__}",
                  file=sys.stderr, flush=True)
            errors.append(backend)
    if not choices and errors:
        raise RuntimeError("Camera discovery unavailable: " + ", ".join(errors))
    return choices
