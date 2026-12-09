# Allsky for Home Assistant

Unofficial experimental integration of [Allsky](https://github.com/AllskyTeam/allsky) into Home Assistant OS. Allsky was originally created by Thomas Jacquin and is maintained by Allsky Team.

## Camera support

- **USB ZWO** — Available in **0.0.38** for ARM64 Home Assistant OS. The existing USB capture, native profile creation and camera refresh/selection paths passed regression tests. The gallery below shows an ASI120MM Mini on a Raspberry Pi 4 from earlier versions.
- **Raspberry Pi HQ Camera (IMX477, CSI)** — Version **0.0.38** includes the original Allsky `capture_RPi` with pinned `rpicam-still` and `libcamera`. The initial experimental scope is **one official HQ / IMX477 at camera index 0**. Software tests run the native capture program and processing with synthetic camera input. **Physical CSI access, real images and exposure/gain behavior on HAOS have not been verified.** Installing this version does not establish that an HQ camera will work on your HAOS host.

Other CSI sensors, multiple CSI cameras, CSI Refresh and changing an existing profile between USB ZWO and RPi are outside this release's accepted scope. The broader [upstream camera requirements](https://github.com/AllskyTeam/allsky/blob/a3d160569849a883be8edce4c8e0106bd5e4197d/README.md#requirements) do not imply HAOS support.

## Install or update

Version **0.0.38** is an experimental prebuilt ARM64 release. Software acceptance covers native CSI setup and capture with synthetic input, existing USB behavior, WebUI, MQTT and migration/rollback from the exact 0.0.37 image. Hardware acceptance remains separate. Stop the app and create a backup before updating.

1. In Home Assistant open the app/add-on store and add this repository: `https://github.com/Z0472/Allsky-ha-addon`.
2. Install **Allsky runtime preview**, or refresh the store and update the existing repository app to **0.0.38**.
3. Keep Protection Mode enabled. Start and open the Web UI.
4. On a new installation, use the camera wizard. An existing installation keeps its native configuration.

To focus the lens, open **Camera setup → Control Deck**, or choose **Open Allsky Control Deck** on the app landing page. The preview checks for a new camera frame every five seconds. [Focusing the camera](allsky_runtime/DOCS.md#focusing-the-camera).

## Add the Allsky image to your dashboard

Starting with 0.0.35, Home Assistant can read the latest completed Allsky exposure, including its overlays, from a local file.

1. Open **Settings → Apps → Allsky runtime preview → Configuration**. Enable `dashboard_snapshot_enabled`, save and restart the app. Wait for Allsky to finish its next exposure so the image file exists.
2. Open **Settings → Devices & services → Add integration**, choose **Local file**, and enter the path for your Allsky image format. Use `/media/allsky/latest.jpg` for JPEG or `/media/allsky/latest.png` for PNG.
3. Edit your dashboard, add a **Picture entity** card, and select the camera created by **Local file**. Save the card.

[Example card YAML, refresh timing and troubleshooting](allsky_runtime/DOCS.md#local-camera-image-for-a-home-assistant-dashboard).

## Release notes

Version **0.0.38** adds the experimental HQ / IMX477 backend alongside USB ZWO. The first-start wizard lists cameras without taking an exposure; native capability acquisition follows confirmation. Interrupted fresh installation is recovered on restart, and CSI setup completes only after a frame from the current capture session is saved. Normal, day/night, focus and dark-frame paths are covered by software tests. Native RPi settings retain the original form and CSRF handling; unsafe capture argument values are rejected. [Camera support and CSI limits](allsky_runtime/DOCS.md#camera-support).

Version **0.0.37** restores **Camera Type → Refresh** in the original Allsky WebUI. After replacing a supported USB ZWO, save **Refresh** to detect it. If several different ZWO models are connected, use **Camera Model** to select one. [Changing the camera after initial setup](allsky_runtime/DOCS.md#changing-the-camera-after-initial-setup).

Version 0.0.36 fixes capture restart after editing the camera location. [Set the camera location and restart capture](allsky_runtime/DOCS.md#camera-location-and-capture-restart-in-0036).

Version 0.0.35 also restores Settings → Editor and System → System and links host networking to Home Assistant.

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

`ghcr.io/z0472/allsky-ha-addon-aarch64:0.0.38`

Immutable release image: `ghcr.io/z0472/allsky-ha-addon-aarch64@sha256:14dc09b79c07fc2da927500fe45ab6da208bc4d0f7d5054bdc48640084a35b6b`.

Source commit: `e61ed1f33470a73b4961223d7b162ca2f3d57a6c`.
[Release CI](https://github.com/Z0472/ha-allsky/actions/runs/48271803217).
The [public verification workflow](.github/workflows/verify-image.yaml) checks an anonymous pull, the exact digest, ARM64 architecture and bundled runtime components.

The integration's code is MIT licensed; upstream and third-party notices apply. See [third-party information](THIRD-PARTY-NOTICES.md).
