# Allsky for HA 1.0.1

Maintenance release of the unofficial Home Assistant OS app for ARM64. The app ID, permissions and pinned Allsky and Modules revisions are unchanged.

## Changes since 1.0.0

- HQ capture now sends neutral red and blue gains when manual white balance has both gains at zero. This avoids unintended automatic balancing during long exposures. The stored profile stays intact. If you have already set both values to 1, keep them. Automatic white balance and custom gain pairs still work as configured.
- Restarting capture during an HQ exposure now stops the camera command with its parent and waits for the device to be released. The original timeout still applies.
- ImageMagick uses the packaged Liberation Sans Bold for notification images. The Bad Images Info Help Tool link opens from current and previously saved warnings through Home Assistant Ingress.

A rejected frame and a camera timeout have different meanings. [Read the guide](allsky_runtime/DOCS.md#hq-exposure-and-warnings) for details. Brightness thresholds and the interval between exposures remain under your control.

## Update and rollback

Back up the stopped app and update it in place through Home Assistant. Keep Protection Mode enabled. Check a fresh frame, the active profile and your MQTT data. To revert, restore the previous backup. The update requires no boot edits or new host permissions.

## What was built

| Item | Identifier |
| --- | --- |
| Published tag | `ghcr.io/z0472/allsky-ha-addon-aarch64:1.0.1` |
| Immutable image | `ghcr.io/z0472/allsky-ha-addon-aarch64@sha256:7ce8281100f268d3b5aecae9875791c104782ac6dff699a1693d876373b081e4` |
| Development source commit | `7c23d641a8df78da9e7b48ab891f272b2fda1bb3` |
| Allsky | [a3d160569849a883be8edce4c8e0106bd5e4197d](https://github.com/AllskyTeam/allsky/tree/a3d160569849a883be8edce4c8e0106bd5e4197d) |
| Allsky Modules | [f4630db572c3e9e0edde3ed2365d5115ad14ac1c](https://github.com/AllskyTeam/allsky-modules/tree/f4630db572c3e9e0edde3ed2365d5115ad14ac1c) |
| Development branch checks | ARM64 #162 (49005358087), source #104 (49005358061) |
| Development main checks | ARM64 #163 (49006970285), source #105 (49006970250) |
| Public verification | [Verify public ARM64 image](https://github.com/Z0472/Allsky-ha-addon/actions/workflows/verify-image.yaml) |

The development runs are recorded for traceability. The public verification job checks the manifest, verifies the image digest after an anonymous pull and compares the main HA camera, telemetry and UI source files to the installed copies.

## Source distribution

The [checksum list](SOURCE-MANIFEST.sha256) covers the 106 distributed app, license and repository files. The public snapshot uses public repository and store metadata, links to the public terminal guide from the app documentation and anonymises an address in a test fixture. The runtime adapter files match the tested development snapshot. The optional helper and its tests are distributed separately under [tools](tools/). They are outside the container and do not run during app installation.

See the [Dockerfile](allsky_runtime/Dockerfile), [build and test instructions](DEVELOPMENT.md), [MIT license](LICENSE) and [third-party notices](THIRD-PARTY-NOTICES.md). An independent rebuild may produce a different digest as base images and package repositories change.

## Test coverage

The ARM64 tests exercise real Allsky binaries and PHP with simulated camera inputs. They cover blocked HQ exposure and restart with exclusive device access, automatic and manual white balance, ZWO to HQ switching and return, day and night capture, image telemetry, MQTT, archive, migration, rollback, notification rendering and the link from a saved warning under two Ingress paths.

On a Pi 4 running 1.0.0, a user reported a successful HQ exposure of 41.1 seconds after setting manual gains to 1 and restarting the app. This supported the choice of neutral defaults. Physical acceptance of this exact image, overnight operation, Raspberry Pi 5 and a Supervisor backup restore remain separate checks.
