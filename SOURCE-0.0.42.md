# Public source release — Allsky for Home Assistant OS v0.0.42

Version 0.0.42 fixes a physical HAOS Raspberry Pi 4 camera-inventory anomaly
while preserving the unchanged original Allsky and Allsky Modules source
revisions from version 0.0.41.

## Reviewed source and image provenance

- App version: `0.0.42`.
- Reviewed development snapshot: `Z0472/ha-allsky` commit `2c2c934b30dafd897cc37e2fc6624aacc2d1ba42`.
- Successful release, ARM64 regression, migration and registry workflow:
  [GitHub Actions #143](https://github.com/Z0472/ha-allsky/actions/runs/48850086442).
- Published ARM64 tag: `ghcr.io/z0472/allsky-ha-addon-aarch64:0.0.42`.
- Immutable GHCR image digest: `sha256:61d492c42b16a1ff47b9f9b3bc46ff9b8d64316b1eef80793ec0bdd97f103528`, independently verified by the
  release workflow's pull-back inspection.
- Pinned original Allsky checkout: `AllskyTeam/allsky` commit
  `a3d160569849a883be8edce4c8e0106bd5e4197d`.
- Pinned original Modules checkout: `AllskyTeam/allsky-modules` commit
  `f4630db572c3e9e0edde3ed2365d5115ad14ac1c`.
- Existing build-time upstream compatibility adapter `patch-runtime.py`
  is unchanged. No new upstream Allsky source modifications.
- Public runtime mirrors the reviewed HA adapter source except repository
  URL/image distribution metadata and the pre-existing anonymized
  `allsky_runtime/tests/test_presentation.py` fixture.

## Verified changes

- Real HAOS Raspberry Pi 4 `rpicam-still --list-cameras` recognized a single
  genuine `imx477` / Raspberry Pi HQ at index zero.
- The original pinned `getRPiCameraInfo.sh` produced one valid `camera RPi`
  row and eight empty records for indices 1–8.
- The **HA integration**, not upstream, now recognizes the exact empty-slot
  format and excludes these phantom entries. Real second cameras, duplicate
  indices, malformed metadata, unknown sensor models and incorrect dimensions
  are still checked, not silently accepted.
- The HA camera-switch adapter also sanitizes the persistent inventory if
  the original native camera profile generator reintroduces empty rows.
- Native ZWO profiles and a durable rollback journal remain supported.
  Original Allsky WebUI, native capture programs, MQTT, saved configuration
  and archive data are unchanged.

## Tested scope and limitations

ARM64 CI tests include the actual 17-field blank CSI inventory format,
positive single-HQ and negative multi-camera/invalid scenarios,
ZWO-to-HQ simulated backend switching, native profile creation and rollback,
WebUI, original module processing, MQTT, persistent settings, restart and
cold migration. Image provenance and OCI registry pull were verified.

**Physical HQ image acquisition after switching the existing installation
remains unverified until tested on the actual HAOS host.** The current
experimental support scope is one HQ/IMX477 at camera index zero on a
64-bit ARM64 HAOS installation. Raspberry Pi 3 and Raspberry Pi 5 host
camera compatibility has not been physically accepted, even though HAOS
supports those boards. Protection Mode should remain enabled.

## Source and independent build

- [Home Assistant adapter and application code](allsky_runtime/)
- [Original upstream compatibility adapter](allsky_runtime/patch-runtime.py)
- [Camera selection and rollback tests](allsky_runtime/tests/)
- [Install and update guide](allsky_runtime/DOCS.md)
- [Third-party notices](THIRD-PARTY-NOTICES.md)

```bash
docker buildx build --platform linux/arm64 --load \
  -t allsky-ha-local:0.0.42 \
  -f allsky_runtime/Dockerfile allsky_runtime
```

Locally rebuilt image digests can differ due to base-image or package
availability. The Home Assistant application uses the separately tested,
published immutable GHCR image.
