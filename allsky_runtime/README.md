# Allsky runtime preview

Version **0.0.45** shows RPi HQ gain and image mean in Control Deck. It keeps ZWO gain zero visible, uses native measurements from the active camera and clears old readings when capture restarts. Keep the existing camera profile when updating.

Version **0.0.44** validates camera metadata on every launch and fixes the missing configuration timestamp when switching between USB ZWO and Raspberry Pi HQ. Use the **Camera setup** link next to Camera Type to switch back. **Refresh** applies to USB ZWO only. The first genuine HQ exposure on HAOS still needs hardware verification. [Camera support](DOCS.md#camera-support).

Version **0.0.43** fixes a real HQ/IMX477 backend change that returned 139 after native camera metadata was re-enumerated. Only the HA adapter changes the orchestration: it provides one validated CSI inventory to the original native install-mode settings generator. No new upstream changes. Physical HQ capture acceptance remains pending. [Camera support](DOCS.md#camera-support).

Version **0.0.42** fixes HAOS HQ/IMX477 detection when the original metadata helper emits empty phantom camera slots. The Home Assistant adapter filters only proven-empty entries and preserves strict single-camera checks, ZWO rollback, the original Allsky WebUI and upstream pins. Real HQ capture still requires physical confirmation. [Camera support](DOCS.md#camera-support).

Version **0.0.41** adds scoped HAOS video and DMA device access for experimental Raspberry Pi HQ / IMX477 capture and a reversible HA-only camera setup route to switch an existing ZWO profile to HQ or back. The pinned upstream Allsky and modules are unchanged. Physical HQ capture remains unverified. Keep Protection Mode enabled. [Camera support](DOCS.md#camera-support).

Version **0.0.40** labels upstream Allsky version notifications in the native WebUI as informational and directs app updates through Home Assistant. The original Allsky and modules remain pinned to their 0.0.39 commits; no camera changes. [Updates](DOCS.md#updates).

Version **0.0.39** restores the original **Allsky Website**, its native configuration editor and persistent local galleries. It also repairs old System Messages links, disables the standalone Logout action under Home Assistant, and documents the original archive retention and existing disk-space guard. [Website setup](DOCS.md#original-allsky-website) · [Storage and retention](DOCS.md#storage-and-retention).

Version **0.0.38** adds the experimental original Allsky RPi backend alongside USB ZWO. The initial CSI scope is **one official Raspberry Pi HQ / IMX477 at index 0**. Native setup, capture and processing passed software tests with synthetic camera input; **physical CSI access and genuine acquisition on HAOS remain unverified**. Other CSI sensors, multiple CSI cameras, CSI Refresh and switching an existing profile between backends are outside the accepted scope. [Camera support and limits](DOCS.md#camera-support).

USB ZWO native profile creation, capture lifecycle and native camera refresh/model selection passed regression tests. Version 0.0.37 introduced refresh and model selection in the original WebUI. [Change the camera after setup](DOCS.md#changing-the-camera-after-initial-setup).

Unofficial experimental Home Assistant OS app for original Allsky acquisition on ARM64 Raspberry Pi. Version 0.0.36 fixes the app's capture supervisor rejecting native Allsky hemisphere coordinates on restart and handles signed coordinates in day/night calculations. Version 0.0.35 adds a local dashboard camera image from the native Allsky capture process. The original **Settings → Editor** opens the app's local log list. **System → System** shows the configured camera, capture status and archive space. Network controls are marked as managed by Home Assistant and link to **Settings → System → Network**. Version 0.0.34 repairs Clear messages and native Help links. It restores Getting Support for existing local archives and the six original Helper Tools pages, including diagnostic reports, media browsing and command previews. It includes a graphical camera setup wizard, original WebUI, native settings, overlays, Module Manager, Highcharts and native Publish Data MQTT Discovery.

Install the prebuilt image using https://github.com/Z0472/Allsky-ha-addon and keep Protection Mode enabled. Camera capture starts after explicit setup. See the Documentation tab for installation, updates and the current hardware/host-operation limits.

To show the latest exposure on your dashboard, follow the [local camera setup guide](https://github.com/Z0472/Allsky-ha-addon/blob/main/allsky_runtime/DOCS.md#local-camera-image-for-a-home-assistant-dashboard).
