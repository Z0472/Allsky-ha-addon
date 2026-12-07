# Allsky for Home Assistant

Unofficial experimental integration of [Allsky](https://github.com/AllskyTeam/allsky) into Home Assistant OS. Allsky was originally created by Thomas Jacquin and is maintained by Allsky Team.

## Install or update

Version **0.0.31** is available as a prebuilt ARM64 image. It passed container CI and an anonymous registry pull.

1. In Home Assistant open the app/add-on store and add this repository: `https://github.com/Z0472/Allsky-ha-addon`.
2. Install **Allsky runtime preview**, or refresh the store and update the existing repository app to **0.0.31**.
3. Keep Protection Mode enabled. Start and open the Web UI.
4. On a new installation, use the camera wizard. An existing installation keeps its native configuration.

Includes the original Allsky WebUI, camera settings, Overlay Editor, Module Manager, Highcharts and native Publish Data MQTT Discovery. See [documentation](allsky_runtime/DOCS.md) for first start, MQTT, updates and limits.

USB ZWO on aarch64 HAOS; CSI and host OS administration are outside this release. This exact version still needs physical acceptance on your hardware. The separate public presentation remains read-only; full external administration is not enabled by updating this app.

## Image provenance

`ghcr.io/z0472/allsky-ha-addon-aarch64:0.0.31`

Verified immutable image: `ghcr.io/z0472/allsky-ha-addon-aarch64@sha256:af3a04ea798e3b79df49d409868aae84ca5193a91e4121e522aa0d1ff80f5970`.

Source commit: `0233890e3d937ef9023cbc75ff30d6f48cf4c0e9`.
[Release CI](https://github.com/Z0472/ha-allsky/actions/runs/47880892288).

The integration's code is MIT licensed; upstream and third-party notices apply. See [third-party information](THIRD-PARTY-NOTICES.md).
