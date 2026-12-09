#!/bin/bash
set -eo pipefail
umask 077
export HOME=/home/allsky
export ALLSKY_HOME=/opt/runtime/allsky
state=/data/ha-allsky-runtime
mkdir -p "$state/config/myFiles" "$state/images" "$state/darks"
for name in variables.sh scripts version config_repo html bin allsky.sh remoteWebsiteInstall.sh notificationImages venv; do
    if [[ ! -e "$ALLSKY_HOME/$name" ]]; then ln -s "/opt/upstream/$name" "$ALLSKY_HOME/$name"; fi
done
for name in config images darks; do
    if [[ ! -e "$ALLSKY_HOME/$name" ]]; then ln -s "$state/$name" "$ALLSKY_HOME/$name"; fi
done
if [[ ! -e "$state/env.json" ]]; then cp "$ALLSKY_HOME/config_repo/env.json.repo" "$state/env.json"; fi
if [[ ! -e "$ALLSKY_HOME/env.json" ]]; then ln -s "$state/env.json" "$ALLSKY_HOME/env.json"; fi
# HA path adapter only: the native Website writes its own configuration,
# published data and gallery products into the app's persistent data volume.
website="$state/website"
website_source=/opt/upstream/html/allsky
for directory in "$website" "$website/myFiles" "$website/viewSettings" "$state/current_images"; do
    [[ ! -L "$directory" ]] || { echo "Unsafe native Website directory: $directory" >&2; exit 1; }
    mkdir -p "$directory"
done
for gallery in keograms keolapses meteors startrails videos; do
    [[ ! -L "$website/$gallery" && ! -L "$website/$gallery/thumbnails" ]] || exit 1
    mkdir -p "$website/$gallery/thumbnails"
done
# PHP, JavaScript and other shipped assets stay at their original image paths.
# Mutable root files and galleries are populated by the original Allsky tools.
for original in "$website_source"/* "$website_source"/{keograms,keolapses,meteors,startrails,videos}/index.php; do
    relative="${original#"$website_source/"}"
    case "$relative" in
        configuration.json|data.json|image.jpg|myFiles|viewSettings|keograms|keolapses|meteors|startrails|videos) continue ;;
    esac
    destination="$website/$relative"
    if [[ -L "$destination" ]]; then
        [[ "$(readlink "$destination")" == "$original" ]] || exit 1
    elif [[ -e "$destination" ]]; then
        echo "Native Website code path contains user data: $destination" >&2
        exit 1
    else
        ln -s "$original" "$destination"
    fi
done
# Copy shipped user-file defaults only where no user file already exists.
cp -an "$website_source/myFiles/." "$website/myFiles/"
# Preserve the original live-frame location; no archive files are copied.
mkdir -p "$ALLSKY_HOME/tmp"
if [[ -d "$ALLSKY_HOME/tmp/current_images" && ! -L "$ALLSKY_HOME/tmp/current_images" ]]; then
    rmdir "$ALLSKY_HOME/tmp/current_images"
fi
if [[ -L "$ALLSKY_HOME/tmp/current_images" ]]; then
    [[ "$(readlink "$ALLSKY_HOME/tmp/current_images")" == "$state/current_images" ]] || exit 1
else
    ln -s "$state/current_images" "$ALLSKY_HOME/tmp/current_images"
fi
# Recover a fresh first-camera transaction before reading any active settings.
PYTHONPATH=/opt/ha-web python3 -c 'from first_camera_transaction import recover_on_start; recover_on_start("/data/ha-allsky-runtime")'
# Restore interrupted native camera/profile changes before any native script reads settings.
PYTHONPATH=/opt/ha-web python3 -c 'from native_camera import recover; recover("/data/ha-allsky-runtime")'
source "$ALLSKY_HOME/variables.sh" --force
source "$ALLSKY_HOME/scripts/installUpgradeFunctions.sh"
copy_repo_files
# The native file editor uses the separate, user-owned copy in myFiles.
# Existing definitions are kept across upgrades and container restarts.
log_list="$state/config/myFiles/monitorable_logs.json"
if [[ "$(realpath "$state/config/myFiles")" == "$state/config/myFiles" && ! -e "$log_list" && ! -L "$log_list" ]]; then
    if template=$(mktemp "$state/config/myFiles/.monitorable_logs.XXXXXXXX"); then
        if cp "$ALLSKY_REPO/monitorable_logs.json.repo" "$template"; then
            # Publish only if another startup has not already created the user's copy.
            ln -T "$template" "$log_list" || [[ -e "$log_list" ]] || echo 'Could not initialize local log list.' >&2
        fi
        rm -f -- "$template"
    fi
fi
# The upstream DB schema is a template, not a ready-to-use definition.
# Repair only the unchanged template from early previews and only before a real DB exists.
if [[ ! -e "$state/config/db_data.json" ]]; then
    update_repo_files
elif cmp -s "$state/config/db_data.json" "$ALLSKY_REPO/db_data.json.repo"; then
    if [[ -e "$ALLSKY_DATABASE" ]]; then
        echo "Unexpanded DB schema with an existing database; manual migration required" >&2
        exit 1
    fi
    update_repo_files
fi
[[ -e "$state/config/autoexposure.json" ]] || cp "$ALLSKY_REPO/autoexposure.json.repo" "$state/config/autoexposure.json"
for name in modules overlay; do
    [[ -d "$state/config/$name" ]] || cp -a --no-preserve=ownership "$ALLSKY_HOME/config_repo/$name" "$state/config/$name"
done
mkdir -p "$state/config/overlay/myTemplates" "$state/config/myFiles/modules" "$state/config/logs/weblogs" "$ALLSKY_HOME/tmp/aborts"
if [[ -L "$state/overlay-drafts" ]]; then echo 'Unsafe overlay draft directory' >&2; exit 1; fi
if [[ -L "$state/support" ]]; then echo 'Invalid support archive directory' >&2; exit 1; fi
mkdir -p -m 0700 "$state/support"
mkdir -p -m 0700 "$state/overlay-drafts"
[[ -d "$state/overlay-drafts" && "$(stat -c %a "$state/overlay-drafts")" == 700 ]]
create_variables_json preview
python3 - <<'PY'
import os, json, sqlite3
from pathlib import Path
p=Path(os.environ["ALLSKY_HOME"])
v=json.loads((p/"variables.json").read_text())
assert v["ALLSKY_HOME"] == str(p)
assert v["ALLSKY_DATABASE"] == str(p/"config/myFiles/allsky.db")
schema = json.loads((p/"config/db_data.json").read_text())
assert v["ALLSKY_STARTRAILS_TABLE"] in schema, "Missing generated native startrails schema"
assert not any(k.startswith("XX_") for k in schema), "Unexpanded database template"
with sqlite3.connect(p/"config/myFiles/ha-runtime-preview.db") as db:
    db.execute("CREATE TABLE IF NOT EXISTS startup (id INTEGER PRIMARY KEY, runs INTEGER)")
    db.execute("INSERT INTO startup VALUES (1, 1) ON CONFLICT(id) DO UPDATE SET runs=runs+1")
print("Upstream bootstrap ready")
PY
# Recover any interrupted settings transaction before service processes start.
python3 /opt/ha-web/configuration_start.py
# Apply explicitly staged native module edits while all services are stopped.
"$ALLSKY_HOME/venv/bin/python3" /opt/ha-web/modules_start.py
# Upgrade an already-enabled Website only when its configuration is absent.
# Existing Website configuration is owned by the original Editor and retained.
if [[ -f "$ALLSKY_SETTINGS_FILE" && ! -e "$ALLSKY_WEBSITE_CONFIGURATION_FILE" && ! -L "$ALLSKY_WEBSITE_CONFIGURATION_FILE" ]] &&
   jq -e '.uselocalwebsite == true or .uselocalwebsite == "true"' "$ALLSKY_SETTINGS_FILE" >/dev/null; then
    prepare_local_website "" postData
fi
# New per-start CSRF token; not stored in persistent settings.
python3 -c 'import secrets; from pathlib import Path; Path("/run/ha-allsky/settings-token").write_text(secrets.token_hex(32))'
mkdir -p -m 0700 /run/ha-allsky/native-sessions
PYTHONPATH=/opt/ha-web python3 -c 'from pathlib import Path; from mqtt_config import device_id; device_id(Path("/data/ha-allsky-runtime"))'
# Return to the entrypoint. It starts isolated non-root service processes.
