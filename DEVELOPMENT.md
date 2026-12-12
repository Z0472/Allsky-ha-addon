# Developing Allsky for HA

The app runs the original Allsky capture and processing stack under Home Assistant OS. The goal is to keep camera behaviour and user settings in Allsky and confine host integration to a small set of inspectable files. This repository contains the source distribution for the app. You can build it without access to the development repository.

## Start here

| If you want to understand… | Read |
| --- | --- |
| The HA app, hardware access, Ingress, data mounts and optional services | [config.yaml](allsky_runtime/config.yaml) |
| The ARM64 build and exact upstream inputs | [Dockerfile](allsky_runtime/Dockerfile) |
| Container startup, environment and persistent data | [start.sh](allsky_runtime/start.sh), [bootstrap.sh](allsky_runtime/bootstrap.sh), [launcher.py](allsky_runtime/launcher.py) and [supervisor.py](allsky_runtime/supervisor.py) |
| Discovery and first installation | [camera_inventory.py](allsky_runtime/camera_inventory.py), [first_start.py](allsky_runtime/first_start.py), [first_camera_transaction.py](allsky_runtime/first_camera_transaction.py) and [provision.py](allsky_runtime/provision.py) |
| Switching an existing installation | [camera_switch.php](allsky_runtime/camera_switch.php), [native_service.py](allsky_runtime/native_service.py) and [native_camera.py](allsky_runtime/native_camera.py) |
| Integration with the native WebUI | [native-prepend.php](allsky_runtime/native-prepend.php) and [lighttpd.conf](allsky_runtime/lighttpd.conf) |
| Control Deck, camera readings and HA dashboard export | [dashboard.php](allsky_runtime/dashboard.php), [dashboard.js](allsky_runtime/dashboard.js), [telemetry.php](allsky_runtime/telemetry.php) and [dashboard_snapshot.py](allsky_runtime/dashboard_snapshot.py) |
| Optional read-only presentation | [presentation.py](allsky_runtime/presentation.py) and [sky.php](allsky_runtime/sky.php) |

## Upstream boundary

The build fetches [Allsky](https://github.com/AllskyTeam/allsky/tree/a3d160569849a883be8edce4c8e0106bd5e4197d) and [Allsky Modules](https://github.com/AllskyTeam/allsky-modules/tree/f4630db572c3e9e0edde3ed2365d5115ad14ac1c) at specific commits. The [release record](SOURCE-1.0.1.md) identifies the tested image. The original WebUI, capture binaries, processing scripts and Publish Data module provide the core functionality.

Review [patch-runtime.py](allsky_runtime/patch-runtime.py) for the guarded build-time changes and [zwo-camera-count.patch](allsky_runtime/zwo-camera-count.patch) for the existing ZWO enumeration adjustment. [editor_build](allsky_runtime/editor_build/) prepares the editor assets and font substitutions. These adaptations are applied to the container build. Keep each change explicit and test it again when moving either upstream pin. Use the Home Assistant app update mechanism so the UI, binaries, dependencies and adapter stay together.

### HQ capture in 1.0.1

The [supervisor](allsky_runtime/supervisor.py) adds [a small GNU timeout adapter](allsky_runtime/csi-bin/timeout) to the search path of the validated HQ capture session only. It keeps the camera in the session’s process group and passes neutral gains for the zero manual pair. GNU timeout still enforces the original deadline. The adapter passes unrelated commands through unchanged. [Command tests](allsky_runtime/tests/test_csi_command.py) cover explicit gains, automatic white balance, deadline expiry, group cleanup and isolation from other services.

The image maps the notification font to the immutable copy of Liberation Sans Bold supplied by the existing build. The WebUI adapter normalizes the exact bad-image warning URL when rendering it. The stored message and request allowlist stay intact.

## How switching works

1. **Camera setup** lists supported cameras before first use. On a configured system the same entry opens the switch form. The switch request goes to the worker that owns camera access.
2. `switch_backend()` validates the target and saves the previous configuration under the provisioning lock. A single HQ at CSI index 0 and a single ZWO on USB can stay attached. Only one capture process is active.
3. The worker stops capture and passes the validated inventory to the original `makeChanges.sh`. The RPi path uses the upstream installer mode to avoid a second scan that can introduce empty camera slots. The ZWO path uses WebUI mode.
4. Preserve the hard links between the active settings and model-specific files. Keep the existing rollback journal and restart recovery when changing profile handling. A prepared profile confirms configuration. A fresh completed exposure confirms image acquisition.

For a new board, verify that the host sees the sensor first. See [Raspberry Pi HQ boot setup](allsky_runtime/DOCS.md#raspberry-pi-hq-boot-setup). The container leaves the host boot partition untouched. The optional [Advanced SSH & Web Terminal helper](tools/README.md) is maintained separately and runs only when invoked by a host administrator.

## Check the source

Use a Linux checkout with Python 3.11 or newer, Node.js 20 or newer and GNU coreutils. Start from the repository root. The checksum list covers the public app directory, repository metadata and root license. Verify it before making local changes.

```bash
git clone https://github.com/Z0472/Allsky-ha-addon.git
cd Allsky-ha-addon
sha256sum --check SOURCE-MANIFEST.sha256
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=allsky_runtime python3 -m unittest discover -s allsky_runtime/tests
node allsky_runtime/tests/test_setup_ui.js
node allsky_runtime/tests/test_overlay_selection_ui.js
python3 -B tools/test_haos_imx477.py
```

The Python and JavaScript checks run without a camera. The other `verify_*.py` helpers in [tests](allsky_runtime/tests/) include checks that need a built container, upstream assets or dedicated test fixtures.

## Build a local ARM64 image

Use Docker Buildx on a native ARM64 host, or configure ARM64 emulation before building. The build downloads the pinned source trees, Debian packages, camera libraries and Python dependencies. Use a separate local image tag.

```bash
docker buildx build --platform linux/arm64 --load \
  --tag allsky-ha-local:1.0.1 \
  --file allsky_runtime/Dockerfile allsky_runtime

docker run --rm --network none --read-only --entrypoint /bin/bash \
  allsky-ha-local:1.0.1 -ec '
    test -x /opt/upstream/bin/capture_RPi
    test -x /opt/upstream/bin/capture_ZWO
    test -x /usr/bin/rpicam-still
    test -r /opt/upstream/html/index.php
  '
```

The base image and some dependencies can change over time, so an independent build can have a different digest. The public [verification workflow](.github/workflows/verify-image.yaml) checks the released image and selected shipped files. The app manifest points to the published GHCR image. If you distribute a fork with your own changes, build and reference your own image and use a separate test installation.

## Hardware checklist for a fork

- Back up the stopped app and keep Protection Mode enabled. Avoid concurrent access from another camera service.
- Test first setup from empty app data. Verify the selected model, a genuine frame and a second frame after restart.
- Switch ZWO → HQ → ZWO. Check the correct profile, location, fresh frame, exposure, gain and mean after each switch. Compare the same exposure. Test recovery from a missing target.
- Check normal capture, day/night processing, MQTT, media export, overlays and archive retention on your hardware. Verify backup and restore separately on a test installation.
- Remove credentials, coordinates, serial numbers and private network details from diagnostics before sharing.

You are welcome to use, modify and build on the [MIT-licensed adapter](LICENSE). Keep the copyright notices and review the [third-party licenses](THIRD-PARTY-NOTICES.md) before redistribution.
