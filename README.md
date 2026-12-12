# Allsky for Home Assistant OS

**Run the original Allsky on Home Assistant OS — with its native WebUI, capture and processing, without installing a separate Raspberry Pi OS machine.**

This is an **unofficial, experimental Home Assistant App (formerly add-on)** that packages the pinned [Allsky project](https://github.com/AllskyTeam/allsky) for ARM64 HAOS. Allsky was created by Thomas Jacquin and is maintained by Allsky Team. The goal is to **preserve the complete upstream Allsky experience wherever it is compatible with a supervised container**, not to reimplement the application.

**Latest published release: 0.0.45** · [Install](#install-or-update) · [Screenshots](#screenshots--physical-haos-lab) · [Full app documentation](allsky_runtime/DOCS.md) · [Original Allsky documentation](https://allskyteam.github.io/allsky/allsky_guide/) · [Report an issue](https://github.com/Z0472/Allsky-ha-addon/issues)

## What is included — original Allsky functionality

The app includes the **full original Allsky software stack and its principal native interfaces**. These are not custom substitutes: the pinned upstream implementations are reused, with narrowly scoped adaptations for Home Assistant's authentication, storage paths, service lifecycle and device constraints.

| Original Allsky component | Included in the HA app |
| --- | --- |
| **Live View and Allsky WebUI** | Native camera settings, day/night status, notices, help and original administration screens through authenticated HA Ingress |
| **Image capture** | Native ZWO ASI USB acquisition, plus experimental native Raspberry Pi HQ / IMX477 CSI backend |
| **Image processing** | Original day/night and focus/dark workflows, post-processing pipeline and saved native modules |
| **Image products and archive** | Original daily keograms, startrails, timelapses, thumbnails and dated image archive |
| **Overlay Editor** | Original graphical overlay editing, configuration and activation, retained across app restarts |
| **Module Manager** | Original day/night flow editor, module settings and Test Module action |
| **MQTT and integrations** | Original Publish Data module, MQTT/HA Discovery and the module's native output capabilities |
| **Charts and statistics** | Original Highcharts-based Chart Manager and SQLite-backed history |
| **Original Allsky Website** | Local Website with its original pages, galleries and configuration Editor; native Remote Website installer and upload scripts |
| **Help and diagnostics** | Original bundled documentation, Helper Tools and accessible existing support archives |

**Home Assistant-specific integration:** prebuilt ARM64 image, first-camera setup wizard, sidebar/Ingress access, persistent app data, camera preview, optional latest-image export to HA Local file, and an optional separate read-only presentation. Protection Mode stays enabled.

### Compatibility: packaged does not mean every host feature is available

The table describes **what ships and what was exercised in software tests**, not universal feature parity with a Raspberry Pi OS installation. We intentionally keep original Allsky source and behavior, but the following limits matter:

- **Verified physical lab:** USB ZWO on a Raspberry Pi 4 running HAOS. Release CI also exercises original first install, camera selection/refresh, WebUI, image products, MQTT, Local/Remote Website (including isolated FTP), migration and rollback using controlled fixtures.
- **Experimental CSI** supports one Raspberry Pi HQ (IMX477) at index 0. On a physical Raspberry Pi 4 running HAOS, 0.0.44 switched from ZWO to HQ, captured a daytime frame and produced a new frame after an app restart. This test used a bare sensor. Night capture, optics, other boards and other CSI models remain unverified.
- **Host-only operations:** GPIO/I²C accessories, Raspberry Pi OS-specific systemd/network/power operations and hardware support-archive generation are not generally available inside HAOS. Network and host management belong to Home Assistant.
- **Some auxiliary actions remain limited:** four Helper Tools generators and standalone host support collection have documented restrictions; the native Remote Website installation requires a one-time shell action. Other upload protocols are included upstream but only FTP was exercised end to end in release CI.
- **Storage policy remains upstream:** automatic end-of-night archive cleanup and separate Website retention settings remain original Allsky. The app stops capture below its 2 GiB free-space threshold; this is not a storage quota or automatic cleanup/recovery service.

See [full compatibility details](allsky_runtime/DOCS.md#scope), [storage and retention](allsky_runtime/DOCS.md#storage-and-retention) and [0.0.45 release source](SOURCE-0.0.45.md). **This is not an official Allsky Team or Home Assistant release.**

## Complete app source and reuse

**The full Home Assistant adapter source for the published 0.0.45 image is available in this repository**, including the [Dockerfile](allsky_runtime/Dockerfile), startup and provisioning scripts, [upstream compatibility adaptations](allsky_runtime/patch-runtime.py), WebUI/Ingress integration, MQTT and image export, and [automated tests](allsky_runtime/tests/). This is a source release, not just an App Store manifest.

- You may **clone or fork** this project, review the implementation and use or modify it under the MIT license while retaining all required copyright and third-party notices.
- **Upstream Allsky and Allsky Modules are not vendored here.** The Dockerfile fetches the corresponding projects at pinned commit IDs. This project integrates the originals rather than replacing their WebUI and processing modules.
- **Public repo is a distribution/source snapshot.** Maintainer-controlled releases are the only releases of this app; third-party forks and their own version numbers cannot overwrite our published GHCR image or alter an installed app.
- The runtime code matches the tested 0.0.45 release. The public distribution includes its own app metadata, release notes and an anonymized test fixture. It excludes private lab notes, internal infrastructure and release workflows.
- This is **unofficial** and remains experimental. External contributions and independent follow-on development are welcome, but there is no promise of automatic merging, ongoing maintenance or transfer of release credentials.

See [source release and build notes](SOURCE-0.0.45.md) for precise provenance, dependencies and independent-build instructions.

## Install or update

**Stop the app and create a backup before updating.** Keep the existing camera profile. After starting 0.0.45, open **Control Deck** and check for a new frame. Compare the gain with the overlay for the same exposure. Reload an old dashboard tab if necessary.

1. In Home Assistant open the app/add-on store and add this repository: `https://github.com/Z0472/Allsky-ha-addon`.
2. Install **Allsky runtime preview**, or refresh the store and update the existing repository app to **0.0.45**.
3. Keep Protection Mode enabled. Start and open the Web UI.
4. On a new installation, use the camera wizard. An existing installation keeps its native profile; to switch from ZWO to one Raspberry Pi HQ, open **Camera setup** in the app. A failed switch restores the prior native configuration. Do not use the original ZWO-only **Refresh** action to change backend.

To focus the lens, open **Camera setup → Control Deck**, or choose **Open Allsky Control Deck** on the app landing page. The preview checks for a new camera frame every five seconds. [Focusing the camera](allsky_runtime/DOCS.md#focusing-the-camera).

## Original Allsky Website

In the original WebUI, enable **Use Local Website** under **Settings → Allsky Settings → Websites and Remote Server Settings**, then complete **configuration.json (local Allsky Website)** in **Settings → Editor**. Open **View** beside **Local: Enabled**. The Website remains inside authenticated Home Assistant Ingress; enabling it does not expose a public port. Remote Website uses its original destination settings, installer and upload scripts. [Configuration and publishing guide](allsky_runtime/DOCS.md#original-allsky-website).

## Add the Allsky image to your dashboard

Starting with 0.0.35, Home Assistant can read the latest completed Allsky exposure, including its overlays, from a local file.

1. Open **Settings → Apps → Allsky runtime preview → Configuration**. Enable `dashboard_snapshot_enabled`, save and restart the app. Wait for Allsky to finish its next exposure so the image file exists.
2. Open **Settings → Devices & services → Add integration**, choose **Local file**, and enter the path for your Allsky image format. Use `/media/allsky/latest.jpg` for JPEG or `/media/allsky/latest.png` for PNG.
3. Edit your dashboard, add a **Picture entity** card, and select the camera created by **Local file**. Save the card.

[Example card YAML, refresh timing and troubleshooting](allsky_runtime/DOCS.md#local-camera-image-for-a-home-assistant-dashboard).

## Release notes

Version **0.0.45** fixes missing or stale gain and image mean in Control Deck and the optional read-only dashboard. For Raspberry Pi HQ, gain now appears with two decimals. A USB ZWO gain of zero remains visible. Existing camera profiles and capture settings are preserved. [Source and test details](SOURCE-0.0.45.md).

Version **0.0.44** fixes the startup failure after a ZWO to Raspberry Pi HQ switch. The HA adapter now records a missing configuration timestamp, checks the native profile link and passes fresh camera data to capture without reintroducing empty slots. Use the Camera setup link next to Camera Type to switch between HQ and ZWO. Refresh is available only for ZWO. The ARM64 test covers a saved synthetic HQ frame and the return to USB ZWO. Physical HQ capture still needs verification on HAOS. [Source and test details](SOURCE-0.0.44.md).

Version **0.0.43** changes only the HA adapter's call to the original pinned camera profile generator. A physical HAOS Raspberry Pi 4 identified one HQ/IMX477 plus eight empty metadata rows; the 0.0.42 WebUI-mode switch rescanned that native inventory and exited with code 139. The adapter now uses the original install-mode camera profile path and previously validated metadata, with rollback to the original ZWO configuration and bounded native diagnostic logging. An ARM64 native profile integration test covers the same scenario. Actual HQ exposure still requires verification on HAOS. [Camera support](allsky_runtime/DOCS.md#camera-support).

Version **0.0.42** fixes a real HAOS Raspberry Pi 4 HQ/IMX477 detection problem: the unchanged upstream camera-info helper returned one valid sensor at index 0 and eight empty slots 1–8. The HA integration validates and removes only those empty records, including after native camera setup, without changing upstream source. ZWO profile rollback, WebUI, MQTT, archive, persistence and existing CSI/DMA grants remain intact. Raspberry Pi 3/5 and genuine HQ image capture are not yet verified. [Camera support](allsky_runtime/DOCS.md#camera-support).

Version **0.0.41** enables CSI video access and DMA heap devices in the HAOS adapter and adds a protected **Camera setup** switch between one existing USB ZWO and a Raspberry Pi HQ / IMX477. Camera selection uses the original pinned Allsky native profile generator and a crash-recoverable rollback journal. The native upstream WebUI, MQTT, archive, and installed data are preserved. The first genuine HQ exposure and physical camera switching still require testing on Home Assistant OS. [Camera support](allsky_runtime/DOCS.md#camera-support).

Version **0.0.40** adds a brief update-route notice next to the original Allsky version number inside authenticated HA WebUI. It does not update the pinned upstream, modify capture, or enable in-place upgrades; use the Home Assistant Apps store to update the packaged app.

Version **0.0.39** uses the original Allsky Website, galleries, settings editor, Remote Website installer and upload scripts, with Home Assistant paths and authentication. Existing Website settings, completed products and the latest local frame persist across app restart. Internal System Messages links also work for already-saved warnings; Logout is inactive because Home Assistant owns the session. Capture and Website retention continue to use the original Allsky policies. [Enable the original Website](allsky_runtime/DOCS.md#original-allsky-website) · [Storage and retention](allsky_runtime/DOCS.md#storage-and-retention).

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

`ghcr.io/z0472/allsky-ha-addon-aarch64:0.0.45`

Immutable release image: `ghcr.io/z0472/allsky-ha-addon-aarch64@sha256:f77a0fa1d0b87125e0b0c8910988f7fe9b12294cdf08d18d2255e5921ce7e3b6`.

Reviewed source commit: `745014e3a29c981a8bf370dafeb8b94925f6efbb`.
[Release CI](https://github.com/Z0472/ha-allsky/actions/runs/48959524709).
The [public verification workflow](.github/workflows/verify-image.yaml) checks anonymous pull, exact digest, ARM64 architecture, the presence of the HAOS camera adapters and the `rpicam-still` DMA capability. It also compares the shipped telemetry endpoint and dashboard with this public release.

The integration uses the MIT license. Upstream and third-party notices apply. See [third-party information](THIRD-PARTY-NOTICES.md).
