# Public source release — Allsky for Home Assistant OS v0.0.44

Version **0.0.44** fixes the startup failure after a ZWO to Raspberry Pi HQ switch. The HA adapter now records a missing configuration timestamp, checks the native profile link and passes fresh camera data to capture without reintroducing empty slots. Use the Camera setup link next to Camera Type to switch between HQ and ZWO. Refresh is available only for ZWO. The ARM64 test covers a saved synthetic HQ frame and the return to USB ZWO. Physical HQ capture still needs verification on HAOS.

## Exact source and image provenance

- App version: `0.0.44`.
- Reviewed development snapshot: `Z0472/ha-allsky` commit `1ee7224fa7f479d1af0e89dd08e846998127ccf7`.
- Successful ARM64 release, regression, cold migration and registry workflow:
  [GitHub Actions #153](https://github.com/Z0472/ha-allsky/actions/runs/48950295933).
- Prior source-branch acceptance:
  [GitHub Actions #152](https://github.com/Z0472/ha-allsky/actions/runs/48948945071).
- Published ARM64 tag: `ghcr.io/z0472/allsky-ha-addon-aarch64:0.0.44`.
- Immutable GHCR image digest: `sha256:51562c889d72354f3c33354f69387c11dfda0dcd34be061f4bf6df7e437660b2`, verified by the main
  release workflow's pull-back inspection.
- Original pinned Allsky source: `AllskyTeam/allsky` commit
  `a3d160569849a883be8edce4c8e0106bd5e4197d` (unchanged).
- Original pinned Modules source: `AllskyTeam/allsky-modules` commit
  `f4630db572c3e9e0edde3ed2365d5115ad14ac1c` (unchanged).
- The audited build-time adapter in `patch-runtime.py` now verifies the CSI inventory at startup and follows the runtime config directory symlink for native hardlink checks.
- The native camera programs remain unchanged. The HA Ingress adapter adds a Camera setup link and omits the unsupported Refresh action for HQ without changing the original settings form source. Public files include the Home Assistant repository metadata, documentation and an anonymized test fixture.

## What changed

On a Raspberry Pi 4 running Home Assistant OS, 0.0.43 created an HQ profile but stopped on a missing `lastchanged`. After a manual save, the launch script regenerated eight empty CSI records. Native capture reported invalid camera fields and crashed before the first HQ frame.

The adapter now records a missing timestamp only after validating the selected profile during a switch. On each launch it performs fresh, isolated camera discovery. It removes the recognized empty records and their default Flip controls, preserves the real IMX477 controls and rejects ambiguous camera listings. A checksum protects this handoff to the native startup script. The runtime config directory is a symlink, so the profile lookup follows that directory when checking for matching hardlinks.

The public source now includes the same MIT license inside the Docker build context as the tested image. The root license is unchanged.

## Verification and limits

The ARM64 switch test starts with a configured synthetic ZWO device, uses the pinned metadata helper and introduces eight extra empty entries. It runs the original `capture_RPi` through startup and requires a newly saved simulated exposure, one HQ entry, one Flip control and the retained ZWO settings. The test then switches back to the original USB ZWO profile and checks acquisition with a simulated SDK. The suite also covers first setup, restarts, native WebUI, MQTT, archive products, migration and rollback.

**Physical IMX477 image acquisition remains unverified.** After a cold backup and update, use Camera setup if switching from USB ZWO. If HQ is already selected, keep the saved profile. Check for a new frame in Control Deck. Confirm another frame after a restart. No hardware testing of other models is implied.

## Browse and independently build

- [Home Assistant adapter and application code](allsky_runtime/)
- [Pinned upstream compatibility adaptations](allsky_runtime/patch-runtime.py)
- [Camera setup and native WebUI tests](allsky_runtime/tests/)
- [Installation/update instructions](allsky_runtime/DOCS.md)
- [Third-party notices](THIRD-PARTY-NOTICES.md)

```bash
docker buildx build --platform linux/arm64 --load \
  -t allsky-ha-local:0.0.44 \
  -f allsky_runtime/Dockerfile allsky_runtime
```

Local image digests can differ because of base/image and package updates.
Home Assistant should pull the independently tested and published image.
Preserve all original upstream and third-party license notices.
