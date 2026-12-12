# Allsky for HA

**1.0.1 · Stable** · Unofficial app for ARM64 Home Assistant OS

Run the original Allsky capture programs, WebUI and processing modules on the same host as Home Assistant. A USB ZWO ASI and a Raspberry Pi HQ (IMX477) can remain connected. Select one active camera in **Camera setup** and check the next frame in **Control Deck**.

- [Install and configure the app](DOCS.md#new-installation)
- [Switch cameras and check the first frame](DOCS.md#changing-the-camera-after-initial-setup)
- [Display an image in Home Assistant](DOCS.md#local-camera-image-for-a-home-assistant-dashboard)
- [Publish sensor readings via MQTT](DOCS.md#home-assistant-entities-via-mqtt)
- [Storage and retention](DOCS.md#storage-and-retention)
- [Update an existing installation](DOCS.md#updates)
- [Hardware coverage and limits](DOCS.md#scope)
- [Release history](CHANGELOG.md)

Install through the [public app repository](https://github.com/Z0472/Allsky-ha-addon). Stop the app and make a backup before updating. Keep Protection Mode enabled. The existing app ID and data paths are unchanged.

The [Dockerfile](Dockerfile) fetches pinned revisions of [Allsky](https://github.com/AllskyTeam/allsky) and [Allsky Modules](https://github.com/AllskyTeam/allsky-modules). Allsky was created by Thomas Jacquin and is maintained by Allsky Team. The app is independently maintained. See the [adapter license](LICENSE) and [third-party notices](https://github.com/Z0472/Allsky-ha-addon/blob/main/THIRD-PARTY-NOTICES.md).
