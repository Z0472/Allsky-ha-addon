# Allsky for Home Assistant

Unofficial experimental integration of [Allsky](https://github.com/AllskyTeam/allsky) into Home Assistant OS. Allsky was originally created by Thomas Jacquin and is maintained by Allsky Team.

## Install or update

Version **0.0.33** is available as a prebuilt ARM64 image. It passed container CI and an anonymous registry pull.

1. In Home Assistant open the app/add-on store and add this repository: `https://github.com/Z0472/Allsky-ha-addon`.
2. Install **Allsky runtime preview**, or refresh the store and update the existing repository app to **0.0.33**.
3. Keep Protection Mode enabled. Start and open the Web UI.
4. On a new installation, use the camera wizard. An existing installation keeps its native configuration.

Version 0.0.33 repairs first-start provisioning (required native `lastchanged`) and waits for evidence of a successful ZWO exposure before redirecting. Immediate capture exit is reported as a startup failure. Container acceptance uses simulated camera hardware; physical first-start acceptance is pending.

Version 0.0.32 fixes **Test Module** in the original Module Manager, including real Publish Data MQTT tests. Save module settings with **Save** in the dialog and then the floppy-disk button in the Module Manager toolbar.

Includes the original Allsky WebUI, camera settings, Overlay Editor, Module Manager, Highcharts and native Publish Data MQTT Discovery. See [documentation](allsky_runtime/DOCS.md) for first start, MQTT, updates and limits.

USB ZWO on aarch64 HAOS; CSI and host OS administration are outside this release. This exact version still needs physical acceptance on your hardware. The separate public presentation remains read-only; full external administration is not enabled by updating this app.

## Screenshots — physical HAOS lab

The following are real screenshots from a Raspberry Pi 4 running Home Assistant OS with a USB ZWO ASI120MM Mini, captured on 8 December 2026 unless otherwise noted. Cropping and redaction remove private interface details; sensor values and camera images have not been fabricated or altered. These show observed runtime functionality, not completed overnight or CSI-camera acceptance.

[Browse all seven original screenshots](https://github.com/Z0472/Allsky-ha-addon/tree/1cf5f65a7144cf17f8459c88de9e3983fcb6a10d/screenshots).

### Home Assistant MQTT entities

The original Allsky Publish Data module exposes native variables through MQTT Discovery. The device page shows actual exposure, gain, mean pixel value, image dimensions, day/night status and sensor temperature. Nighttime-only sky measurements are not yet available in this daytime example.

[![Home Assistant MQTT Discovery and actual Allsky sensor values](https://raw.githubusercontent.com/Z0472/Allsky-ha-addon/1cf5f65a7144cf17f8459c88de9e3983fcb6a10d/screenshots/ha-mqtt-entities.webp)](https://github.com/Z0472/Allsky-ha-addon/blob/1cf5f65a7144cf17f8459c88de9e3983fcb6a10d/screenshots/ha-mqtt-entities.webp)

### Original Allsky WebUI

The original Live View is running inside Home Assistant Ingress with a real ZWO camera image.

[![Original Allsky Live View inside Home Assistant](https://raw.githubusercontent.com/Z0472/Allsky-ha-addon/1cf5f65a7144cf17f8459c88de9e3983fcb6a10d/screenshots/native-live-view.webp)](https://github.com/Z0472/Allsky-ha-addon/blob/1cf5f65a7144cf17f8459c88de9e3983fcb6a10d/screenshots/native-live-view.webp)

### Original Module Manager

Native Allsky processing flows and the original Publish Data module are available directly in the embedded WebUI.

[![Original Allsky Module Manager inside HAOS](https://raw.githubusercontent.com/Z0472/Allsky-ha-addon/1cf5f65a7144cf17f8459c88de9e3983fcb6a10d/screenshots/native-module-manager.webp)](https://github.com/Z0472/Allsky-ha-addon/blob/1cf5f65a7144cf17f8459c88de9e3983fcb6a10d/screenshots/native-module-manager.webp)

<details>
<summary>More screenshots — HA app, Control Deck and read-only presentation</summary>

### Standard Home Assistant app (0.0.33)

[![HA-Allsky 0.0.33 running as a Home Assistant app](https://raw.githubusercontent.com/Z0472/Allsky-ha-addon/1cf5f65a7144cf17f8459c88de9e3983fcb6a10d/screenshots/ha-addon-running.webp)](https://github.com/Z0472/Allsky-ha-addon/blob/1cf5f65a7144cf17f8459c88de9e3983fcb6a10d/screenshots/ha-addon-running.webp)

### Optional Control Deck

[![Allsky Control Deck showing live capture and camera telemetry](https://raw.githubusercontent.com/Z0472/Allsky-ha-addon/1cf5f65a7144cf17f8459c88de9e3983fcb6a10d/screenshots/ha-control-deck.webp)](https://github.com/Z0472/Allsky-ha-addon/blob/1cf5f65a7144cf17f8459c88de9e3983fcb6a10d/screenshots/ha-control-deck.webp)

### Runtime status

[![HA-Allsky 0.0.33 runtime status](https://raw.githubusercontent.com/Z0472/Allsky-ha-addon/1cf5f65a7144cf17f8459c88de9e3983fcb6a10d/screenshots/ha-runtime-status.webp)](https://github.com/Z0472/Allsky-ha-addon/blob/1cf5f65a7144cf17f8459c88de9e3983fcb6a10d/screenshots/ha-runtime-status.webp)

### Optional read-only public presentation

A separate, read-only view captured on 6 December 2026, from an earlier development version. Administrative access remains private through HA Ingress.

[![Read-only Allsky presentation and live camera telemetry](https://raw.githubusercontent.com/Z0472/Allsky-ha-addon/1cf5f65a7144cf17f8459c88de9e3983fcb6a10d/screenshots/public-presentation.webp)](https://github.com/Z0472/Allsky-ha-addon/blob/1cf5f65a7144cf17f8459c88de9e3983fcb6a10d/screenshots/public-presentation.webp)

</details>

## Image provenance

`ghcr.io/z0472/allsky-ha-addon-aarch64:0.0.33`

Verified immutable image: `ghcr.io/z0472/allsky-ha-addon-aarch64@sha256:26f5e020fe0e8f4dc52b4cfdde2450859e44cd5eb90be3b862d238ef0707120d`.

Source commit: `c5b580865f609d886904ff8a42a1352e1c767630`.
[Release CI](https://github.com/Z0472/ha-allsky/actions/runs/47940823992).

The integration's code is MIT licensed; upstream and third-party notices apply. See [third-party information](THIRD-PARTY-NOTICES.md).
