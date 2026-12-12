# Allsky for HA 1.0.0

**First stable release of the unofficial Home Assistant OS app** · Linux ARM64

This completes the original project to run Allsky on the Home Assistant host and switch between a USB ZWO ASI and a Raspberry Pi HQ (IMX477) over CSI. Both can stay connected. One camera captures at a time. This version number applies only to the Home Assistant integration.

## Changes since 0.0.45

- The app and sidebar are now called **Allsky for HA**. The store stage is `stable`. The app overview, Control Deck and the support page use the new name.
- The [installation guide](allsky_runtime/DOCS.md) covers the Pi 4 boot configuration, first capture, camera switching and upgrades. A separate [host helper](tools/README.md) is available for Advanced SSH & Web Terminal.
- The [developer guide](DEVELOPMENT.md) explains the integration, independent build, tests and reuse.
- Camera and processing code, access permissions, options, persistent storage, the `allsky_runtime` slug and the two upstream pins remain unchanged. Back up the stopped app and update in place. Keep Protection Mode enabled.

## What was built

| Item | Identifier |
| --- | --- |
| Published tag | `ghcr.io/z0472/allsky-ha-addon-aarch64:1.0.0` |
| Immutable image | `ghcr.io/z0472/allsky-ha-addon-aarch64@sha256:c963a14876bc5e1ee9b0f49a2d5d57d9e5458adbe3cbc6e6c36c513ab3da67f9` |
| Development source commit | `cf5136fb42c5c3dac0f46888e565dd1b3433ff73` |
| Allsky | [a3d160569849a883be8edce4c8e0106bd5e4197d](https://github.com/AllskyTeam/allsky/tree/a3d160569849a883be8edce4c8e0106bd5e4197d) |
| Allsky Modules | [f4630db572c3e9e0edde3ed2365d5115ad14ac1c](https://github.com/AllskyTeam/allsky-modules/tree/f4630db572c3e9e0edde3ed2365d5115ad14ac1c) |
| Development branch checks | ARM64 #159 (48964498221), source #101 (48964498189) |
| Development main checks | ARM64 #160 (48965893693), source #102 (48965893698) |
| Public verification | [Verify public ARM64 image](https://github.com/Z0472/Allsky-ha-addon/actions/workflows/verify-image.yaml) |

The development runs are recorded for traceability. The public verification job checks the manifest, verifies the image digest after an anonymous pull and compares the main HA camera, telemetry and UI source files to the installed copies.

## Source distribution

The [checksum list](SOURCE-MANIFEST.sha256) covers the 104 distributed app, license and repository files. The public snapshot uses public repository and store metadata, links to the public terminal guide from the app documentation and anonymises an address in a test fixture. The runtime adapter files match the tested development snapshot. The optional helper and its tests are distributed separately under [tools](tools/). They are outside the container and do not run during app installation.

See the [Dockerfile](allsky_runtime/Dockerfile), [build and test instructions](DEVELOPMENT.md), [MIT license](LICENSE) and [third-party notices](THIRD-PARTY-NOTICES.md). An independent rebuild may produce a different digest as base images and package repositories change.

## Test coverage

The ARM64 tests exercise native capture and processing with simulated camera inputs. They cover first setup, ZWO to HQ switching and return, startup and recovery, image telemetry, day and night processing, native WebUI, MQTT, media export, migration and rollback. The HA host helper has its own offline tests with simulated files and Docker arguments.

On an earlier physical Raspberry Pi 4 installation, a USB ZWO ASI120MM Mini captured images and switching back to ZWO worked. Version 0.0.44 switched to the HQ, captured a daytime frame from the bare IMX477 and captured again after an app restart. These observations establish that the sensor produced frames in that setup. Physical verification of this exact image, a full night on HQ, Raspberry Pi 5 and a Supervisor backup restore remain separate checks.
