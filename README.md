# Allsky for Home Assistant

Unofficial experimental integration of [Allsky](https://github.com/AllskyTeam/allsky) into Home Assistant OS. Allsky was originally created by Thomas Jacquin and is maintained by Allsky Team.

## Install or update

Version **0.0.32** is available as a prebuilt ARM64 image. It passed container CI and an anonymous registry pull.

1. In Home Assistant open the app/add-on store and add this repository: `https://github.com/Z0472/Allsky-ha-addon`.
2. Install **Allsky runtime preview**, or refresh the store and update the existing repository app to **0.0.32**.
3. Keep Protection Mode enabled. Start and open the Web UI.
4. On a new installation, use the camera wizard. An existing installation keeps its native configuration.

Version 0.0.32 fixes **Test Module** in the original Module Manager, including real Publish Data MQTT tests. Save module settings with **Save** in the dialog and then the floppy-disk button in the Module Manager toolbar.

Includes the original Allsky WebUI, camera settings, Overlay Editor, Module Manager, Highcharts and native Publish Data MQTT Discovery. See [documentation](allsky_runtime/DOCS.md) for first start, MQTT, updates and limits.

USB ZWO on aarch64 HAOS; CSI and host OS administration are outside this release. This exact version still needs physical acceptance on your hardware. The separate public presentation remains read-only; full external administration is not enabled by updating this app.

## Image provenance

`ghcr.io/z0472/allsky-ha-addon-aarch64:0.0.32`

Verified immutable image: `ghcr.io/z0472/allsky-ha-addon-aarch64@sha256:7a8ba5e8d59e31cad2faf7eb563cf50816400484ae25bbcfa2a71d8466632a78`.

Source commit: `e004f87e80f191d5541df19bc4cdf0f982da876c`.
[Release CI](https://github.com/Z0472/ha-allsky/actions/runs/47893130282).

The integration's code is MIT licensed; upstream and third-party notices apply. See [third-party information](THIRD-PARTY-NOTICES.md).
