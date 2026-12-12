#!/bin/sh
# Optional Pi 4 / HAOS host helper. Run in Advanced SSH & Web Terminal.
# It never runs in the Allsky app. Default mode is read-only.
set -eu

case "${1:---check}" in
    --check) mode=--check; access=,readonly ;;
    --apply|--restore) mode=$1; access='' ;;
    *) echo "Usage: sh haos-imx477.sh [--check|--apply|--restore]" >&2; exit 2 ;;
esac
[ "$#" -le 1 ] || { echo "Expected at most one option." >&2; exit 2; }
command -v docker >/dev/null || { echo "Advanced SSH & Web Terminal with local Docker access is required." >&2; exit 1; }

# Only use the installed terminal image and the local HAOS Docker socket.
image=''
for name in app_a0d7b954_ssh addon_a0d7b954_ssh; do
    if image=$(docker --host unix:///var/run/docker.sock inspect --type container --format '{{.Image}}' "$name" 2>/dev/null); then
        break
    fi
done
case "$image" in
    sha256:*) ;;
    *) echo "Cannot access the installed Advanced SSH & Web Terminal image. Use the offline guide." >&2; exit 1 ;;
esac

docker --host unix:///var/run/docker.sock run --rm -i --pull=never --network=none \
    --read-only --cap-drop=ALL --security-opt=no-new-privileges \
    --mount "type=bind,source=/mnt/boot,target=/bootcfg$access" \
    --mount type=bind,source=/sys/firmware/devicetree/base/model,target=/pi-model,readonly \
    --entrypoint /usr/bin/python3 "$image" -I -B - "$mode" <<'PYTHON'
import difflib
import os
from pathlib import Path
import re
import sys
import tempfile

def require(ok, message):
    if not ok:
        raise SystemExit(message)

def plan(data):
    src = data.decode("utf-8")
    require("\0" not in src and not src.startswith("\ufeff"), "Unexpected config.txt encoding.")
    newline = "\r\n" if "\r\n" in src else "\n"
    section = None
    auto, overlays = [], []
    for line in src.splitlines():
        item = line.partition("#")[0].strip().lower()
        if not item:
            continue
        if item.startswith("["):
            section = item
            continue
        require(not item.startswith(("include", "start_x", "start_file", "fixup_file")),
                "Custom boot configuration. Review it offline.")
        key, _, value = item.partition("=")
        key, value = key.strip(), value.strip()
        if key == "camera_auto_detect":
            auto.append((section, value))
        if key in ("dtoverlay", "device_tree_overlay") and value != "vc4-kms-v3d":
            overlays.append((section, value))
    require("kernel=u-boot.bin" in src.splitlines() and section == "[all]",
            "Expected the standard Pi 4 HAOS layout ending in [all]. Review offline.")
    require(auto in ([], [("[all]", "0")]),
            "Automatic detection or custom camera settings found. Keep working settings or review offline.")
    if overlays == [("[all]", "imx477")]:
        return data
    require(not overlays, "Custom or conflicting overlay found. Review it offline.")
    extra = [] if auto else ["camera_auto_detect=0"]
    extra.append("dtoverlay=imx477")
    prefix = "" if src.endswith("\n") else newline
    return data + (prefix + newline.join(extra) + newline).encode()

def main(root, model, mode):
    require(model.startswith("Raspberry Pi 4 Model B "), "This helper supports Raspberry Pi 4 Model B only.")
    require(mode in ("--check", "--apply", "--restore"), "Invalid operation.")
    cfg = root / "config.txt"
    bak = root / "config.txt.backup-before-imx477"
    require(cfg.is_file() and not cfg.is_symlink() and 0 < cfg.stat().st_size <= 65536,
            "Missing or unexpected config.txt.")
    require(not bak.is_symlink(), "Unexpected backup link.")
    current = cfg.read_bytes()
    if mode == "--restore":
        require(bak.is_file(), "No backup. Use your separate copy.")
        target = bak.read_bytes()
        require(current != target and plan(target) == current,
                "The current configuration does not match the saved change. Review offline.")
    else:
        require((root / "overlays/imx477.dtbo").is_file(), "Missing imx477.dtbo. Check the HAOS image.")
        target = plan(current)
        if current == target:
            print("HQ overlay already configured. No changes.")
            return
    print("".join(difflib.unified_diff(current.decode().splitlines(True), target.decode().splitlines(True),
                                       "config.txt", "proposed config.txt", n=0)), end="")
    if mode == "--check":
        print("Read-only check. No changes made.")
        return
    if mode == "--apply":
        if bak.exists():
            require(bak.is_file() and bak.read_bytes() == current,
                    "An unrelated backup already exists. Review it offline.")
        else:
            with bak.open("xb") as out:
                out.write(current)
                out.flush()
                os.fsync(out.fileno())
        require(bak.read_bytes() == current, "Backup verification failed.")
        print("Verified backup:", bak.name)
    with tempfile.NamedTemporaryFile(dir=root, prefix="imx477-", delete=False) as out:
        tmp = Path(out.name)
        try:
            out.write(target)
            out.flush()
            os.fsync(out.fileno())
            out.close()
            require(tmp.read_bytes() == target and cfg.read_bytes() == current,
                    "Verification failed or config.txt changed. No replacement.")
            os.replace(tmp, cfg)
            os.sync()
            require(cfg.read_bytes() == target, "Check the boot partition before rebooting.")
        finally:
            tmp.unlink(missing_ok=True)
    print("Verified config.txt. Reboot the host separately when ready.")

if __name__ == "__main__":
    main(Path("/bootcfg"), Path("/pi-model").read_bytes().rstrip(b"\0\n").decode(), sys.argv[1])
PYTHON
