# Allsky for HA

**Stable release 1.0.1** · Unofficial Home Assistant OS app · ARM64

Run [Allsky](https://github.com/AllskyTeam/allsky) on the same Raspberry Pi as Home Assistant OS. Connect a **ZWO ASI over USB**, a **Raspberry Pi HQ (IMX477) over CSI**, or both. **One camera captures at a time.** Use Camera setup to switch without unplugging either camera or reinstalling the app.

[Install or update](#install-or-update) · [Switch cameras](#switch-cameras) · [User guide](allsky_runtime/DOCS.md) · [Screenshots](#screenshots--physical-haos-lab) · [Source and build guide](DEVELOPMENT.md) · [Release history](allsky_runtime/CHANGELOG.md)

Allsky was created by Thomas Jacquin and is maintained by [Allsky Team](https://github.com/AllskyTeam). This independent app packages their software for Home Assistant OS. Version 1.0.0 marks the completion of the original integration project. Allsky and Allsky Modules retain their own versions and release schedules.

**Version 1.0.1** fixes HQ restarts during an exposure, neutral manual white balance for the unset gain pair, warning images and the Bad Images Info link in Home Assistant. [Read the release notes](SOURCE-1.0.1.md) for details.

## Install or update

**Raspberry Pi HQ on CSI** · Check the [Pi 4 boot instructions](allsky_runtime/DOCS.md#raspberry-pi-hq-boot-setup) before connecting the ribbon. If HAOS cannot see the HQ, the guide explains how to set `camera_auto_detect=0` and `dtoverlay=imx477` in `config.txt` on **hassos-boot**. On an existing system you can also use the [Advanced SSH & Web Terminal guide and script](tools/README.md). Start with the read-only check. Skip this step if the HQ is already detected or you use USB ZWO only. The installer leaves the host boot settings untouched.

**New installation**

1. In Home Assistant, open **Settings → Apps** and the app store. In **Repositories**, add `https://github.com/Z0472/Allsky-ha-addon`.
2. Install **Allsky for HA** on an `aarch64` host. Leave Protection Mode enabled. Stop any other instance using the camera.
3. Start the app and open its Web UI. In **Camera setup**, select the camera, enter your location and choose **Configure and start**.
4. Open **Control Deck** to check the first image. Open **Original Allsky WebUI** for native settings, overlays and processing flows.

**Updating from Allsky runtime preview**

Stop the app and back it up, refresh the store and update the existing installation in place. The store and sidebar now show **Allsky for HA**. The app ID (`allsky_runtime`), data locations and camera profiles stay the same. Start the app, reload the page and verify a new image. A clean reinstall can remove app data. Use the Home Assistant app store for updates. [Update guide](allsky_runtime/DOCS.md#updates)

## Switch cameras

| Active camera | Select in **Camera setup** | Required target |
| --- | --- | --- |
| USB ZWO ASI | **Switch to Raspberry Pi HQ / IMX477** | One official HQ at CSI index 0 |
| Raspberry Pi HQ | **Switch to USB ZWO** | Exactly one USB ZWO recognised by the bundled SDK |

From Control Deck open **Diagnostics & tools → Camera setup**, or follow the **Camera setup** link next to **Camera Type** in Allsky Settings. The app stops capture, prepares the selected profile using Allsky's own scripts and keeps the previous profile for recovery. **Refresh** is for updating the ZWO camera list.

Check the camera name and a fresh **Last Frame** in Control Deck. The startup image can remain while automatic exposure settles. [Troubleshooting the first image](allsky_runtime/DOCS.md#checking-the-first-frame) · [Focusing](allsky_runtime/DOCS.md#focusing-the-camera) · [Replacing a ZWO](allsky_runtime/DOCS.md#replacing-a-usb-zwo-with-another-zwo)

## What is included

| Original Allsky component | Included in the HA app |
| --- | --- |
| **Live View and Allsky WebUI** | Native camera settings, day/night status, notices, help and original administration screens through authenticated HA Ingress |
| **Image capture** | Native ZWO ASI USB acquisition, plus native Raspberry Pi HQ / IMX477 CSI backend |
| **Image processing** | Original day/night and focus/dark workflows, post-processing pipeline and saved native modules |
| **Image products and archive** | Original daily keograms, startrails, timelapses, thumbnails and dated image archive |
| **Overlay Editor** | Original graphical overlay editing, configuration and activation, retained across app restarts |
| **Module Manager** | Original day/night flow editor, module settings and Test Module action |
| **MQTT and integrations** | Original Publish Data module, MQTT/HA Discovery and the module's native output capabilities |
| **Charts and statistics** | Original Highcharts-based Chart Manager and SQLite-backed history |
| **Original Allsky Website** | Local Website with its original pages, galleries and configuration Editor, native Remote Website installer and upload scripts |
| **Help and diagnostics** | Original bundled documentation, Helper Tools and accessible existing support archives |

Home Assistant provides authenticated Ingress and persistent app storage. The integration adds a setup wizard, Control Deck, an optional [dashboard image](#add-the-allsky-image-to-your-dashboard) and an optional [read-only presentation](allsky_runtime/DOCS.md#optional-presentation). For [MQTT discovery](allsky_runtime/DOCS.md#home-assistant-entities-via-mqtt), enable Allsky's **Publish Data** module in the processing flows you use.

## Hardware coverage and limits

- A Raspberry Pi 4 running HAOS captured images with a ZWO ASI120MM Mini. Switching back to ZWO was confirmed during development. Version 0.0.44 switched from ZWO to HQ, captured a daytime frame and captured again after an app restart. This test used a lensless IMX477.
- ARM64 tests exercise both camera paths with simulated input. The [release record](SOURCE-1.0.1.md) distinguishes those tests from physical observations. A complete night on HQ, optical quality, other CSI sensors and Raspberry Pi 5 remain unverified.
- Home Assistant OS manages host power and networking. Host-specific diagnostics, GPIO/I²C accessories and some helper actions have limits. Review [scope](allsky_runtime/DOCS.md#scope) and [storage and retention](allsky_runtime/DOCS.md#storage-and-retention) before unattended use.

### Raspberry Pi 5

The 64-bit [HAOS build for Pi 5](https://contributors.home-assistant.io/os/operating-system/raspberry-pi/) is a possible target for the same ARM64 image. The [HAOS 18.5 Pi 5 boot configuration](https://github.com/home-assistant/operating-system/blob/18.5/buildroot-external/board/raspberrypi/rpi5-64/config.txt) already sets `camera_auto_detect=1`. Start with those defaults and the correct [camera cable](https://www.raspberrypi.com/documentation/accessories/camera.html) for the Pi 5 connector. The Pi 4 helper is board-specific and must be skipped on Pi 5.

The image includes `libcamera` and `libpisp`. Camera device access, real frames, restart and switching on a Pi 5 still need a physical test. For a test plan see the [hardware checklist](DEVELOPMENT.md#hardware-checklist-for-a-fork).

## Original Allsky Website

In the original WebUI, enable **Use Local Website** under **Settings → Allsky Settings → Websites and Remote Server Settings**, then complete **configuration.json (local Allsky Website)** in **Settings → Editor**. Open **View** beside **Local: Enabled**. The Website remains inside authenticated Home Assistant Ingress. Enabling it does not expose a public port. Remote Website uses its original destination settings, installer and upload scripts. [Configuration and publishing guide](allsky_runtime/DOCS.md#original-allsky-website).

## Add the Allsky image to your dashboard

Home Assistant can read the latest completed Allsky exposure, including its overlays, from a local file.

1. Open **Settings → Apps → Allsky for HA → Configuration**. Enable `dashboard_snapshot_enabled`, save and restart the app. Wait for Allsky to finish its next exposure so the image file exists.
2. Open **Settings → Devices & services → Add integration**, choose **Local file**, and enter the path for your Allsky image format. Use `/media/allsky/latest.jpg` for JPEG or `/media/allsky/latest.png` for PNG.
3. Edit your dashboard, add a **Picture entity** card, and select the camera created by **Local file**. Save the card.

[Example card YAML, refresh timing and troubleshooting](allsky_runtime/DOCS.md#local-camera-image-for-a-home-assistant-dashboard).

## Source code and reuse

The [adapter source](allsky_runtime/), [Dockerfile](allsky_runtime/Dockerfile), [compatibility changes](allsky_runtime/patch-runtime.py) and [tests](allsky_runtime/tests/) are available here. The build downloads pinned upstream sources. You can fork this repository and continue development independently. See the [developer guide](DEVELOPMENT.md) for a code map, local tests and an ARM64 build.

The integration uses the [MIT license](LICENSE). Keep the original copyright and license notices when reusing the code. Review [third-party notices](THIRD-PARTY-NOTICES.md), including the bundled SDK and libraries.

[Original Allsky documentation](https://allskyteam.github.io/allsky/allsky_guide/) · [Report an integration issue](https://github.com/Z0472/Allsky-ha-addon/issues)

## Screenshots — physical HAOS lab

These screenshots show earlier versions on a Raspberry Pi 4 running Home Assistant OS with a USB ZWO ASI120MM Mini. They were captured on 8 December 2026 unless otherwise noted. Cropping and redaction remove private interface details; sensor values and camera images have not been fabricated or altered. Earlier names and version numbers are visible in some screenshots.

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

The Home Assistant store installs `ghcr.io/z0472/allsky-ha-addon-aarch64:1.0.1`. The [release record](SOURCE-1.0.1.md) lists its immutable digest, upstream revisions and test coverage. The [public verification workflow](https://github.com/Z0472/Allsky-ha-addon/actions/workflows/verify-image.yaml) verifies source checksums, pulls the image anonymously and compares the shipped adapter files against the public source.
