#!/bin/bash
set -euo pipefail
# Supervisor supplies the installation's IANA zone. The original WebUI reads
# /etc/timezone while sunwait uses the C library's local clock.
export TZ="${TZ:-UTC}"
if [[ ! $TZ =~ ^[A-Za-z0-9_+-]+(/[A-Za-z0-9_+-]+)*$ || $TZ == localtime ||
      ! -f /usr/share/zoneinfo/$TZ ]] || [[ $(head -c 4 "/usr/share/zoneinfo/$TZ") != TZif ]]; then
    echo "Unknown system time zone; using UTC for Allsky." >&2
    TZ=UTC
fi
ln -sfn -- "/usr/share/zoneinfo/$TZ" /etc/localtime
(
    umask 022
    printf '%s\n' "$TZ" > /etc/timezone
    printf 'date.timezone = %s\n' "$TZ" | tee /etc/php/8.2/{cli,fpm}/conf.d/99-ha-allsky-timezone.ini >/dev/null
)
state=/data/ha-allsky-runtime
if [[ -L "$state" ]]; then echo "Refusing symlink for persistent state" >&2; exit 1; fi
if [[ ! -e "$state" ]]; then install -d -m 0700 -o allsky -g allsky "$state"; fi
[[ -d "$state" ]]
# Extract only the managed options. Never pass the Supervisor token to child services.
umask 077
if [[ -f /data/options.json ]]; then
    jq '{guided_setup: (if .guided_setup == null then true else .guided_setup end), camera_setup: (.camera_setup // false), capture_enabled: (.capture_enabled // false), latitude: (.latitude // ""), longitude: (.longitude // ""), dashboard_snapshot_enabled: (.dashboard_snapshot_enabled == true), presentation_enabled: (.presentation_enabled // false), presentation_sky_enabled: (.presentation_sky_enabled == true), presentation_proxy_ip: (.presentation_proxy_ip // ""), mqtt_enabled: (.mqtt_enabled // false), mqtt_host: (.mqtt_host // ""), mqtt_port: (.mqtt_port // 8883), mqtt_tls: (if .mqtt_tls == null then true else .mqtt_tls end), mqtt_topic: (.mqtt_topic // "allsky/ha-lab"), mqtt_username: (.mqtt_username // ""), mqtt_password: (.mqtt_password // "")}' /data/options.json > /run/ha-allsky/options.json
else
    printf '%s\n' '{"guided_setup":true,"camera_setup":false,"capture_enabled":false,"latitude":"","longitude":""}' > /run/ha-allsky/options.json
fi
# Decide group access before handing off any writable runtime state.
access=disabled
if jq -e '.camera_setup == true or .capture_enabled == true' /run/ha-allsky/options.json >/dev/null; then
    access=enabled
elif jq -e '.guided_setup == true' /run/ha-allsky/options.json >/dev/null && { [[ ! -e "$state/config/settings.json" ]] || [[ -f "$state/guided-capture.json" ]]; }; then
    access=enabled
fi
chown allsky:allsky /run/ha-allsky/options.json
unset SUPERVISOR_TOKEN HASSIO_TOKEN
# Only the explicitly enabled export prepares a directory on HA's media mount.
rm -f -- /run/ha-allsky/dashboard-snapshot.enabled
if jq -e '.dashboard_snapshot_enabled == true' /run/ha-allsky/options.json >/dev/null; then
    /usr/bin/python3 /opt/ha-web/dashboard_snapshot.py --prepare || echo "Dashboard snapshot unavailable; continuing camera startup." >&2
fi
gosu allsky /bin/bash /opt/ha-web/bootstrap.sh
exec env -i HOME=/home/allsky USER=allsky PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin LANG=C.UTF-8 TZ="$TZ" ALLSKY_HOME=/opt/runtime/allsky python3 /opt/ha-web/launcher.py "$access"
