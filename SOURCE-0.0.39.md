# Public source release — Allsky for Home Assistant OS v0.0.39

This repository publishes the complete **Home Assistant-specific runtime and adapter source** corresponding to release **0.0.39** for independent review, reuse and further development. It contains the Dockerfile, runtime services, upstream integration patches, original-WebUI bridge, camera handling, local/remote Website integration, MQTT, dashboards and tests.

## Source and image provenance

- App version: `0.0.39`.
- Reviewed development snapshot: `Z0472/ha-allsky` commit `b6fd206eef6de67c6e64c18ac20a9a1f488225c6`.
- Published ARM64 image: `ghcr.io/z0472/allsky-ha-addon-aarch64:0.0.39`.
- Immutable image digest: `sha256:363d6337b6cc038cb766a3b0c128b1a88ce0d0b6da08c698870a589a762b4d9f`.
- Original Allsky checkout: `AllskyTeam/allsky` commit `a3d160569849a883be8edce4c8e0106bd5e4197d`.
- Original modules checkout: `AllskyTeam/allsky-modules` commit `f4630db572c3e9e0edde3ed2365d5115ad14ac1c`.
- Public sources match the reviewed adapter files except for a **sanitized private-LAN IP fixture** in `allsky_runtime/tests/test_presentation.py`. The test intent is unchanged.

**Not included:** private development history, internal network/IIS configurations, unfinished prototypes, and private CI workflows. The original Allsky sources are **fetched from upstream during image builds**, rather than duplicated under this repository.

## Browse and build

- [Home Assistant adapter and application code](allsky_runtime/)
- [Dockerfile](allsky_runtime/Dockerfile)
- [Upstream integration patching](allsky_runtime/patch-runtime.py)
- [Native camera](allsky_runtime/native_camera.py), [initial setup](allsky_runtime/first_start.py), [WebUI bootstrap](allsky_runtime/bootstrap.sh)
- [Tests and regression fixtures](allsky_runtime/tests/)
- [Installation and compatibility documentation](allsky_runtime/DOCS.md)
- [Third-party notices](THIRD-PARTY-NOTICES.md)

From a clean checkout with Docker Buildx and an ARM64 builder (or working ARM64 emulation), the local build entry point is:

```bash
docker buildx build --platform linux/arm64 --load \
  -t allsky-ha-local:0.0.39 \
  -f allsky_runtime/Dockerfile allsky_runtime
```

This is a **developer build command**, not a substitute for installing the tested published release. A new build may differ in its resulting digest because the base image and external package repositories can change. It also does not verify physical camera access. The tested release image and its immutable digest remain the preferred user installation path.

## License, responsibility and collaboration

The HA integration files are licensed under MIT; the project retains Allsky/Allsky Team authorship and applicable upstream/third-party notices. This public repository is intended for reading, copying and forking. No maintainer credentials or release automation have been transferred. Forks can publish their own builds, but cannot modify the releases or GHCR packages maintained here.

The original Allsky Team and independent app developers are welcome to reuse the work or carry on development in a separate repository. Experimental CSI support and HAOS host-operation restrictions are documented in the main README and [app documentation](allsky_runtime/DOCS.md).
