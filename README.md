# Allsky for Home Assistant

Unofficial experimental integration of [Allsky](https://github.com/AllskyTeam/allsky) into Home Assistant OS. Allsky was originally created by Thomas Jacquin and is maintained by Allsky Team.

## Camera support

- **USB ZWO** — Capture is available in the published **0.0.34** app for ARM64 Home Assistant OS. The gallery below shows an ASI120MM Mini on a Raspberry Pi 4.
- **Raspberry Pi HQ Camera (IMX477, CSI)** — The experimental ARM64 build runs the original Allsky `capture_RPi` with `rpicam-still` and `libcamera`. The tests verify the IMX477 tuning file and the exposure and gain controls reported for a simulated camera. The first image from a physical HQ camera and confirmation that exposure and gain respond on a Pi 4 running HAOS are still pending. The CSI build is separate from the published app.

## Install or update

Version **0.0.34** is available as a prebuilt ARM64 image. It passed container CI and an anonymous registry pull.

1. In Home Assistant open the app/add-on store and add this repository: `https://github.com/Z0472/Allsky-ha-addon`.
2. Install **Allsky runtime preview**, or refresh the store and update the existing repository app to **0.0.34**.
3. Keep Protection Mode enabled. Start and open the Web UI.
4. On a new installation, use the camera wizard. An existing installation keeps its native configuration.

Version 0.0.34 fixes **Clear messages** and the original Help links inside Home Assistant Ingress. **Getting Support** opens local support archives. All six **Helper Tools** pages open, with the native diagnostic reports, archive browsing and command previews.

Version 0.0.33 repairs first-start provisioning (required native `lastchanged`) and waits for evidence of a successful ZWO exposure before redirecting. Immediate capture exit is reported as a startup failure. Container acceptance uses simulated camera hardware; physical first-start acceptance is pending.

Version 0.0.32 fixes **Test Module** in the original Module Manager, including real Publish Data MQTT tests. Save module settings with **Save** in the dialog and then the floppy-disk button in the Module Manager toolbar.

Includes the original Allsky WebUI, camera settings, Overlay Editor, Module Manager, Highcharts and native Publish Data MQTT Discovery. See [documentation](allsky_runtime/DOCS.md) for first start, MQTT, updates and limits.

Host OS administration is outside the scope of this app. This release still needs physical acceptance on your hardware. The separate public presentation remains read-only; full external administration is not enabled by updating this app.

## Screenshots — physical HAOS lab

The following are real screenshots from a Raspberry Pi 4 running Home Assistant OS with a USB ZWO ASI120MM Mini, captured on 8 December 2026 unless otherwise noted. Cropping and redaction remove private interface details; sensor values and camera images have not been fabricated or altered. These show observed runtime functionality, not completed overnight or CSI-camera acceptance.

[Browse all screenshots](screenshots/).

### Home Assistant MQTT entities

The original Allsky Publish Data module exposes native variables through MQTT Discovery. The device page shows actual exposure, gain, mean pixel value, image dimensions, day/night status and sensor temperature. Nighttime-only sky measurements are not yet available in this daytime example.

![Home Assistant MQTT Discovery and actual Allsky sensor values](screenshots/ha-mqtt-entities.png)

### Original Allsky WebUI

The original Live View is running inside Home Assistant Ingress with a real ZWO camera image.

![Original Allsky Live View inside Home Assistant](screenshots/native-live-view.png)

### Original Module Manager

Native Allsky processing flows and the original Publish Data module are available directly in the embedded WebUI.

![Original Allsky Module Manager inside HAOS](screenshots/native-module-manager.png)

<details>
<summary>More screenshots — HA app, Control Deck and read-only presentation</summary>

### Standard Home Assistant app (0.0.33)

![HA-Allsky 0.0.33 running as a Home Assistant app](screenshots/ha-addon-running.png)

### Optional Control Deck

![Allsky Control Deck showing live capture and camera telemetry](screenshots/ha-control-deck.png)

### Runtime status

![HA-Allsky 0.0.33 runtime status](screenshots/ha-runtime-status.png)

### Optional read-only public presentation

A separate, read-only view captured on 6 December 2026, from an earlier development version. Administrative access remains private through HA Ingress.

![Read-only Allsky presentation and live camera telemetry](screenshots/public-presentation.png)

</details>

## Image provenance

`ghcr.io/z0472/allsky-ha-addon-aarch64:0.0.34`

Verified immutable image: `ghcr.io/z0472/allsky-ha-addon-aarch64@sha256:0e81086a105cc838b2a872be16b31ddf773ad900963254fff031877bc16120dc`.

Source commit: `d92f3a8bf307358f02a78b1629b0b631b0890dd4`.
[Release CI](https://github.com/Z0472/ha-allsky/actions/runs/48037836931).

The integration's code is MIT licensed; upstream and third-party notices apply. See [third-party information](THIRD-PARTY-NOTICES.md).
