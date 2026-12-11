# Public source release — Allsky for Home Assistant OS v0.0.43

Version **0.0.43** fixes a native exit 139 during the transition from an
existing ZWO ASI120MM Mini profile to Raspberry Pi HQ / IMX477 in Home
Assistant OS. The HA integration no longer invokes a second unvalidated
CSI inventory scan before original `capture_RPi` capability generation.

## Exact source and image provenance

- App version: `0.0.43`.
- Reviewed development snapshot: `Z0472/ha-allsky` commit `732d13a076b0b88b6233f8c53c4e6e4b2b578bb5`.
- Successful ARM64 release, regression, cold migration and registry workflow:
  [GitHub Actions #150](https://github.com/Z0472/ha-allsky/actions/runs/48873139922).
- Prior source-branch acceptance:
  [GitHub Actions #149](https://github.com/Z0472/ha-allsky/actions/runs/48867365974).
- Published ARM64 tag: `ghcr.io/z0472/allsky-ha-addon-aarch64:0.0.43`.
- Immutable GHCR image digest: `sha256:caad54a6d161409aecb93fbaf03adeb0b869efb2e95c9bedb1fe8aaef89b7177`, verified by the main
  release workflow's pull-back inspection.
- Original pinned Allsky source: `AllskyTeam/allsky` commit
  `a3d160569849a883be8edce4c8e0106bd5e4197d` (unchanged).
- Original pinned Modules source: `AllskyTeam/allsky-modules` commit
  `f4630db572c3e9e0edde3ed2365d5115ad14ac1c` (unchanged).
- The established build-time HAOS patch `patch-runtime.py` is unchanged
  by 0.0.43. No new upstream code modifications were introduced.
- Public runtime mirrors reviewed adapter sources except public repository
  metadata and the pre-existing anonymized
  `allsky_runtime/tests/test_presentation.py` fixture.

## Diagnosed failure and release change

- On real Raspberry Pi 4 / HAOS the `rpicam-still` CLI recognized exactly one
  real HQ/IMX477 sensor at index 0.
- The original `getRPiCameraInfo.sh` helper produced one valid
  `camera RPi` row and eight empty slots 1–8.
- 0.0.42 validated and removed empty rows at the HA adapter boundary, but
  switching via `makeChanges.sh --from WebUI` rescanned the sensor internally
  and passed the newly malformed inventory to native `capture_RPi`.
  The switch failed after a delay with exit code 139.
- For transitions **to RPi** only, the HA adapter now uses the original
  `makeChanges.sh --from install` mode and provides the camera model
  explicitly, so the native capability generator uses the already-validated
  camera inventory without rescanning.
- Existing ZWO profile, hardlinks and rollback journal stay intact until
  a complete native HQ profile has been validated. The former ZWO-only
  refresh workflow is not modified.
- Bounded stderr/stdout diagnostics are logged for native provisioning
  failures, rather than only reporting the process return code.
- Original WebUI, capture binaries, MQTT Discovery, archive products and
  persistent config are retained.

## Verification and limits

The release ARM64 CI tests include the original native
`capture_RPi` capability generator with synthetic IMX477 metadata and an
existing simulated ZWO profile, validating that the native HQ settings,
camera-specific hardlinks and original ZWO configuration survive. Unit tests
cover rejected camera inventories and rollback. Other regression checks
exercise HTTP/Ingress, module processing, MQTT, archive/Website features,
container restart, cold migration, independent rollback and registry pull.

**Physical HQ image acquisition after switching the existing installation
remains unverified until tested on the actual HAOS host.** Software acceptance
is not a claim that Raspberry Pi 3/5 or other CSI sensors were tested.

## Browse and independently build

- [Home Assistant adapter and application code](allsky_runtime/)
- [Pinned upstream compatibility adaptations](allsky_runtime/patch-runtime.py)
- [Camera setup and native WebUI tests](allsky_runtime/tests/)
- [Installation/update instructions](allsky_runtime/DOCS.md)
- [Third-party notices](THIRD-PARTY-NOTICES.md)

```bash
docker buildx build --platform linux/arm64 --load \
  -t allsky-ha-local:0.0.43 \
  -f allsky_runtime/Dockerfile allsky_runtime
```

Local image digests can differ because of base/image and package updates.
Home Assistant should pull the independently tested and published image.
Preserve all original upstream and third-party license notices.
