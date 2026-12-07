# Allsky for Home Assistant

Unofficial experimental integration of [Allsky](https://github.com/AllskyTeam/allsky) into Home Assistant OS. Allsky was originally created by Thomas Jacquin and is maintained by the Allsky Team. This independent project is not endorsed by Allsky Team or Home Assistant.

## Installation status

Version 0.0.28, ARM64 (aarch64), has passed container CI and has been uploaded to GitHub Container Registry. The image was verified by authenticated pull. It was still private at the last verification; the repository is prepared for installation, but Home Assistant cannot pull the image anonymously until the package owner makes it accessible. Do not attempt installation until the package is available.

## Install from Home Assistant

1. Open Settings → Apps (Add-ons) → Install app → menu → Repositories.
2. Add `https://github.com/Z0472/Allsky-ha-addon`.
3. Install **Allsky runtime preview**. It uses a prebuilt ARM64 image, not a local build.
4. Keep Protection Mode enabled. Leave setup, capture, MQTT and presentation disabled for first start.
5. Start and open the Web UI via Home Assistant Ingress.

See [documentation](allsky_runtime/DOCS.md) for camera provisioning, upgrades and current limits.

This is a test release: USB ZWO only. Full native administration, original analytics, CSI acquisition and complete graphical overlay editing/activation are still in development. Existing local app data is not automatically migrated.

## Image

`ghcr.io/z0472/allsky-ha-addon-aarch64:0.0.28`

Verified registry digest: `sha256:7aed64f8bde2db336df4a68362563a3c85203600933cc6a4ea95df515b281ea5`.

The integration's own code is MIT licensed; upstream and third-party licenses apply. See [third-party information](THIRD-PARTY-NOTICES.md). The package is not represented as fully cleared for public redistribution.
