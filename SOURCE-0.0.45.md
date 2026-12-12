# Public source release — Allsky for Home Assistant OS v0.0.45

Version **0.0.45** fixes missing or stale gain and image mean in Control Deck and the optional read-only dashboard. For Raspberry Pi HQ, gain now appears with two decimals. A USB ZWO gain of zero remains visible. Existing camera profiles and capture settings are preserved.

## Exact source and image provenance

- App version: `0.0.45`.
- Reviewed development snapshot: `Z0472/ha-allsky` commit `745014e3a29c981a8bf370dafeb8b94925f6efbb`.
- Successful ARM64 release, regression, cold migration and registry workflow:
  [GitHub Actions #157](https://github.com/Z0472/ha-allsky/actions/runs/48959524709).
- Prior source-branch acceptance:
  [GitHub Actions #156](https://github.com/Z0472/ha-allsky/actions/runs/48958148499).
- Published ARM64 tag: `ghcr.io/z0472/allsky-ha-addon-aarch64:0.0.45`.
- Immutable GHCR image digest: `sha256:f77a0fa1d0b87125e0b0c8910988f7fe9b12294cdf08d18d2255e5921ce7e3b6`, verified by the main
  release workflow's pull-back inspection.
- Original pinned Allsky source: `AllskyTeam/allsky` commit
  `a3d160569849a883be8edce4c8e0106bd5e4197d` (unchanged).
- Original pinned Modules source: `AllskyTeam/allsky-modules` commit
  `f4630db572c3e9e0edde3ed2365d5115ad14ac1c` (unchanged).
- This release changes the HA telemetry endpoint and dashboard. The native camera programs, settings, WebUI and compatibility patches remain unchanged.
- The public source uses the release app metadata and includes an anonymized test fixture.

## What changed

The earlier Control Deck understood only USB ZWO image reports. After switching to Raspberry Pi HQ it could retain old measurements or display dashes. The HA adapter now reads the HQ auto-exposure log and matches native camera metadata to exposure starts for manual capture. The panel retains the latest complete measurement during another exposure and clears it when a new capture session begins.

The camera overlay and the dashboard can refer to different exposures while processing is underway or when Allsky rejects a frame. Compare the same exposure. A missing measurement appears as a dash.

## Verification and limits

The ARM64 workflow checks the PHP endpoint with both log formats and verifies the dashboard renderer. Daytime and nighttime software tests compare native HQ gain, mean and exposure with the HTTP response. Other checks cover the switch from ZWO to HQ and back, image processing, native WebUI, MQTT, migration and rollback.

Physical HAOS evidence for 0.0.44 includes a daytime frame from an IMX477 without a lens and another frame after restarting the app. The 0.0.45 verification uses simulated camera input. Physical validation of the corrected display is still pending.

## Browse and independently build

- [Home Assistant adapter and application code](allsky_runtime/)
- [Pinned upstream compatibility adaptations](allsky_runtime/patch-runtime.py)
- [Camera setup and native WebUI tests](allsky_runtime/tests/)
- [Installation/update instructions](allsky_runtime/DOCS.md)
- [Third-party notices](THIRD-PARTY-NOTICES.md)

```bash
docker buildx build --platform linux/arm64 --load \
  -t allsky-ha-local:0.0.45 \
  -f allsky_runtime/Dockerfile allsky_runtime
```

Local image digests can differ because of base/image and package updates.
Home Assistant should pull the independently tested and published image.
Preserve all original upstream and third-party license notices.
