# Public source release — Allsky for Home Assistant OS v0.0.40

This source update packages the original Allsky inside the HAOS app, with an explicit update-route notice in the native original WebUI. It does **not** update Allsky itself or replace its WebUI.

## Source and image provenance

- App version: `0.0.40`.
- Reviewed development snapshot: `Z0472/ha-allsky` commit `4fdd706dab75fc63d4af0c40dd3dfd229a3b2f44`.
- Published ARM64 tag: `ghcr.io/z0472/allsky-ha-addon-aarch64:0.0.40`.
- Immutable image digest: `sha256:cff8190d71c379ab2e828579aa7d2ee3b7c2999834f49cea8dc953d705024e48`, verified by the main release workflow's pull-back check.
- Original Allsky checkout: `AllskyTeam/allsky` commit `a3d160569849a883be8edce4c8e0106bd5e4197d` (unchanged from 0.0.39).
- Original Modules checkout: `AllskyTeam/allsky-modules` commit `f4630db572c3e9e0edde3ed2365d5115ad14ac1c` (unchanged from 0.0.39).
- Public runtime matches the reviewed adapter files except for the pre-existing anonymized private-LAN fixture in `allsky_runtime/tests/test_presentation.py` and public repository URLs/metadata.

## Scope of the update

- Preserve original Allsky release checking, while displaying `Updates via HA Apps only` beside its version through a narrowly scoped build-time HAOS patch.
- Update the app version and documentation; keep the original Allsky and Modules commits, capture behavior, local storage, device access and app slug unchanged.
- Verify native WebUI presentation, camera setup, MQTT, archive production, migrations and rollback through ARM64 CI.
- Physical HQ/IMX477 support remains experimental and requires testing with actual camera hardware.

## Browse and independently build

- [Home Assistant adapter and application code](allsky_runtime/)
- [Upstream compatibility patch](allsky_runtime/patch-runtime.py)
- [Camera setup and native WebUI tests](allsky_runtime/tests/)
- [Installation guide and update policy](allsky_runtime/DOCS.md)
- [Third-party notices](THIRD-PARTY-NOTICES.md)

```bash
docker buildx build --platform linux/arm64 --load \
  -t allsky-ha-local:0.0.40 \
  -f allsky_runtime/Dockerfile allsky_runtime
```

A locally rebuilt image may have a different digest because of package and base-image changes, even with identical pinned original sources. Use the separately tested and published image for HAOS installations. Preserve third-party license notices.
