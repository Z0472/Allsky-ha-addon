"""Activate first-camera config only from a successfully generated preview."""
from datetime import datetime
from decimal import Decimal
import json
import math
import os
from pathlib import Path
import re

def _coordinate(value, directions, limit):
    text = str(value).strip().replace(",", ".").upper()
    direction = text[-1:]
    if direction and direction in "NSEW":
        if direction not in directions or not re.fullmatch(r"(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)", text[:-1]):
            raise ValueError("Invalid observatory coordinate or hemisphere")
        text = ("-" if direction == directions[1] else "") + text[:-1]
    try:
        number = float(text)
    except (TypeError, ValueError):
        raise ValueError("Invalid observatory coordinates: enter decimal latitude and longitude (dot or comma)") from None
    if not math.isfinite(number) or abs(number) > limit:
        raise ValueError("Invalid observatory coordinates")
    return number

def coordinates(latitude, longitude):
    return _coordinate(latitude, "NS", 90), _coordinate(longitude, "EW", 180)

def native_coordinates(latitude, longitude):
    """Use hemisphere strings so the native JSON writer preserves direction."""
    lat, lon = coordinates(latitude, longitude)
    lat_text = format(Decimal(str(abs(lat))), "f")
    lon_text = format(Decimal(str(abs(lon))), "f")
    return lat_text + ("S" if lat < 0 else "N"), lon_text + ("W" if lon < 0 else "E")

def validate_rpi_capture_settings(settings, options):
    """Keep the original RPi argument file and quoted path arguments intact.

    The pinned convertJSON.php emits raw name=value lines for usage=capture;
    allsky_common.cpp splits on CR/LF and treats NUL as the end of the buffer.
    capture_RPi.cpp also wraps output and tuning paths in single quotes when
    constructing its shell command. Validate those boundaries, without changing
    native values or restricting unrelated multiline overlay/module settings.
    """
    if not isinstance(settings, dict) or not isinstance(options, list) or not options:
        raise ValueError("Invalid native RPi capture settings/options")
    capture_names = set()
    for option in options:
        if not isinstance(option, dict):
            raise ValueError("Invalid native RPi capture option")
        if option.get("usage") != "capture":
            continue
        name = option.get("name")
        if not isinstance(name, str) or not re.fullmatch(r"[a-z][a-z0-9_]*", name):
            raise ValueError("Invalid native RPi capture option name")
        capture_names.add(name)
        value = settings.get(name)
        # Native getVariableOrDefault omits both missing and null values.
        if value is None:
            continue
        if not isinstance(value, (str, bool, int, float)):
            raise ValueError(f"RPi capture setting {name} must be a scalar")
        if isinstance(value, float) and not math.isfinite(value):
            raise ValueError(f"RPi capture setting {name} must be finite")
        if isinstance(value, str) and any(char in value for char in ("\r", "\n", "\0")):
            raise ValueError(f"RPi capture setting {name} must fit on one argument line")
    if not capture_names:
        raise ValueError("Native RPi options contain no capture settings")
    for name in ("filename", "daytuningfile", "nighttuningfile"):
        value = settings.get(name)
        if value is None:
            continue
        # Spaces and ordinary absolute/relative paths remain supported. A
        # single quote cannot be represented by the native command builder.
        if not isinstance(value, str) or re.search(r"['\x00-\x1f\x7f]", value):
            raise ValueError(f"RPi capture path {name} contains unsupported characters")
    if settings.get("extraargs") not in (None, ""):
        raise ValueError("Arbitrary RPi capture arguments are disabled in HAOS")

def single_camera_model(inventory):
    """Validate the complete single-camera SDK inventory record."""
    lines = inventory.splitlines()
    if len(lines) != 1:
        raise ValueError("Exactly one ZWO camera is required")
    fields = lines[0].split("\t")
    if (len(fields) != 6 or fields[:3] != ["camera", "ZWO", "0"]
            or fields[4] != "0" or fields[3] != fields[5]
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._+-]{0,62}", fields[3])):
        raise ValueError("Unexpected SDK camera inventory")
    return fields[3]

def activate(state, latitude, longitude):
    state = Path(state)
    config, preview = state / "config", state / "camera-preview"
    lat, lon = native_coordinates(latitude, longitude)
    cc = json.loads((preview / "cc.json").read_text())
    settings = json.loads((preview / "settings.json").read_text())
    options = json.loads((preview / "options.json").read_text())
    model = cc.get("cameraModel", "")
    if cc.get("cameraType") != "ZWO" or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._+-]{0,62}", model):
        raise ValueError("Invalid preview camera")
    if single_camera_model((preview / "connected_cameras.txt").read_text()) != model:
        raise ValueError("Preview capabilities do not match SDK inventory")
    if settings.get("cameratype") != "ZWO" or settings.get("cameramodel") != model or int(settings.get("cameranumber", -1)) != 0:
        raise ValueError("Preview settings do not match camera")
    if not isinstance(options, list) or not options or not cc.get("controls"):
        raise ValueError("Invalid preview options/capabilities")
    # Keep upstream defaults; change only required site/config fields.
    settings.update(latitude=lat, longitude=lon, locale="C.UTF-8",
                    lastchanged=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    uselogin=True, useremotewebsite=False, useremoteserver=False,
                    uselocalwebsite=False, showonmap=False, takedarkframes=False)
    suffix = "ZWO_" + model.replace(" ", "_")
    default_overlay = f"overlay-ZWO_{model}-{cc.get('sensorWidth')}x{cc.get('sensorHeight')}-both.json"
    overlay = default_overlay if (config / "overlay/config" / default_overlay).is_file() else "overlay-ZWO.json"
    settings.update(daytimeoverlay=overlay, nighttimeoverlay=overlay)
    payloads = {f"settings_{suffix}.json":settings, f"cc_{suffix}.json":cc, "options.json":options}
    paths = [config / n for n in (*payloads, "settings.json", "cc.json", "connected_cameras.txt")]
    if any(p.exists() or p.is_symlink() for p in paths):
        raise FileExistsError("Active or partial camera config exists; refusing overwrite")
    created = []
    try:
        for name, value in payloads.items():
            p = config / name
            with p.open("x") as f:
                created.append(p)
                json.dump(value, f, indent=2)
                f.write("\n")
                f.flush()
                os.fsync(f.fileno())
        for generic, specific in (("settings.json", f"settings_{suffix}.json"), ("cc.json", f"cc_{suffix}.json")):
            p = config / generic
            os.link(config / specific, p)
            created.append(p)
        with (config / "connected_cameras.txt").open("x") as f:
            created.append(config / "connected_cameras.txt")
            f.write((preview / "connected_cameras.txt").read_text())
    except BaseException:
        for p in reversed(created):
            p.unlink(missing_ok=True)
        raise
    return model

def camera_choices(inventory):
    """Decode native connected_cameras.txt records without renumbering cameras."""
    result = []
    for line in inventory.splitlines():
        fields = line.split("\t")
        if (len(fields) != 6 or fields[:2] != ["camera", "ZWO"]
                or not re.fullmatch(r"[0-9]", fields[2])
                or fields[4] != "0" or fields[3] != fields[5]
                or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._+-]{0,62}", fields[3])):
            raise ValueError("Invalid native camera inventory")
        entry = {"number": int(fields[2]), "type": fields[1], "model": fields[3]}
        if any(c["number"] == entry["number"] for c in result):
            raise ValueError("Duplicate camera number")
        result.append(entry)
    return result
