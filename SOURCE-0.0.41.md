# Public source release — Allsky for Home Assistant OS v0.0.41

Version 0.0.41 adds Home Assistant OS-specific camera device access and explicit
ZWO ↔ Raspberry Pi HQ / IMX477 switching in the HA integration layer. The
upstream Allsky and Modules revisions are **unchanged** from 0.0.40. This
release does not update the upstream software or replace its original WebUI.

## Reviewed source and image provenance

- App version: `0.0.41`.
- Reviewed development snapshot: `Z0472/ha-allsky` commit `ee713a395c656697f105d8404156adf4ebdb7843`.
- Successful ARM64 release, regression, migration, and registry workflow:
  [GitHub Actions #139](https://github.com/Z0472/ha-allsky/actions/runs/48838912961).
- Published ARM64 tag: `ghcr.io/z0472/allsky-ha-addon-aarch64:0.0.41`.
- Immutable GHCR image digest: `sha256:e53110b737009af2ee87a73340689182fa99dbb68904df4761d77908674b93cb`, verified by the
  release workflow's pull-back inspection.
- Pinned original Allsky checkout: `AllskyTeam/allsky` commit
  `a3d160569849a883be8edce4c8e0106bd5e4197d`.
- Pinned original Modules checkout: `AllskyTeam/allsky-modules` commit
  `f4630db572c3e9e0edde3ed2365d5115ad14ac1c`.
- The established build-time HAOS compatibility patch mechanism is retained
  unchanged in `patch-runtime.py`; no new upstream modifications were
  introduced for 0.0.41.
- The public source mirrors the reviewed HA adapter/runtime files, except
  the public repository URL/image declaration and the existing anonymized
  test fixture for `allsky_runtime/tests/test_presentation.py`.

## Release changes

- Enable Supervisor `video: true`, with narrowly listed DMA heap devices
  for IMX477 / libcamera. The camera process acquires the detected CSI-video
  group; web workers keep their separate non-camera identity.
- Grant `cap_dac_override=ep` only to the packaged `rpicam-still`
  executable for root-owned DMA heap allocation, without running original
  Allsky capture or WebUI as root.
- A configured USB ZWO installation can use the separate HA **Camera setup**
  page to select one detected Raspberry Pi HQ/IMX477. Switching back to a
  single USB ZWO is also supported by the adapter.
- The original pinned Allsky native profile generator and
  crash-recoverable settings journal preserve the previous model profile
  and allow rollback after interrupted or failed changes.
- Preserve the original Allsky WebUI, MQTT modules, website, archive,
  capture pipeline, app slug, and persistent data.

## Validation scope

ARM64 CI exercises software acquisition and profile-switch simulations,
native settings, ZWO camera workflows, MQTT, archive, storage, website
integrations, migration, rollback, and container restarts. The registry
workflow verifies the exact image digest.

**The first physical HQ exposure, CSI permissions on a real Home Assistant OS
host, and gain/exposure controls remain experimental until validated on
actual Raspberry Pi hardware.** Do not interpret software tests as
physical-camera acceptance.

## Browse and independently build

- [Home Assistant adapter and application code](allsky_runtime/)
- [Existing upstream compatibility adapter](allsky_runtime/patch-runtime.py)
- [Camera setup and native WebUI tests](allsky_runtime/tests/)
- [Installation guide and update policy](allsky_runtime/DOCS.md)
- [Third-party notices](THIRD-PARTY-NOTICES.md)

```bash
docker buildx build --platform linux/arm64 --load \
  -t allsky-ha-local:0.0.41 \
  -f allsky_runtime/Dockerfile allsky_runtime
```

A locally rebuilt image can have a different digest because of package and
base-image changes. Home Assistant installs the separately verified,
published image. Respect the original MIT and third-party license notices.
