# Allsky runtime preview — 0.0.28

Experimental ARM64 Home Assistant OS app using a prebuilt container. No compilation on the Raspberry Pi is required. This app is independent of Allsky Team.

## First start

Keep Protection Mode enabled. Leave camera_setup, capture_enabled, mqtt_enabled and presentation_enabled disabled. Start manually and check the Ingress Web UI and log. For an intentional USB ZWO test, stop any other app using that camera, enter site coordinates privately, enable camera_setup with capture_enabled false, restart, and inspect camera configuration. Then disable camera_setup, enable capture_enabled and restart. Stop on errors. Do not increase permissions as a workaround.

MQTT is optional; use a dedicated authenticated broker account and a unique topic, preferably with TLS. Presentation port 8100 is unmapped by default. Never expose the private administrative UI directly to the Internet.

## Updates and local migration

Use normal HA app updates. Stop and create a cold backup before an update. The repository app and a manually installed local app have different Supervisor IDs and separate storage/options. Do not uninstall the local app or assume automatic transfer. Do not run both apps with the same camera or MQTT identity. A migration rehearsal exists, but actual Supervisor migration is not verified.

## Limits

USB ZWO acquisition was tested on a dedicated HAOS lab with an earlier candidate; this exact version passed container CI but still requires physical acceptance. CSI HQ camera, full native administration, analytics, graphical overlay activation, night products and actual HAOS backup/restore remain under development or unverified. Text draft saving is supported on the audited generic user template. Highcharts is not included in this test image. Liberation replacements are used for legacy Microsoft font names; Webdings is unsupported.
