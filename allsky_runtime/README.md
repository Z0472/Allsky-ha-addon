# Allsky runtime preview

Version **0.0.37** restores camera refresh and model selection for USB ZWO in the original WebUI. [Change the camera after setup](DOCS.md#changing-the-camera-after-initial-setup).

Unofficial experimental Home Assistant OS app for original Allsky USB ZWO acquisition on ARM64 Raspberry Pi. Version 0.0.36 fixes the app's capture supervisor rejecting native Allsky hemisphere coordinates on restart and handles signed coordinates in day/night calculations. Version 0.0.35 adds a local dashboard camera image from the native Allsky capture process. The original **Settings → Editor** opens the app's local log list. **System → System** shows the configured camera, capture status and archive space. Network controls are marked as managed by Home Assistant and link to **Settings → System → Network**. Version 0.0.34 repairs Clear messages and native Help links. It restores Getting Support for existing local archives and the six original Helper Tools pages, including diagnostic reports, media browsing and command previews. It includes a graphical camera setup wizard, original WebUI, native settings, overlays, Module Manager, Highcharts and native Publish Data MQTT Discovery.

Install the prebuilt image using https://github.com/Z0472/Allsky-ha-addon and keep Protection Mode enabled. Camera capture starts after explicit setup. See the Documentation tab for installation, updates and the current hardware/host-operation limits.

To show the latest exposure on your dashboard, follow the [local camera setup guide](https://github.com/Z0472/Allsky-ha-addon/blob/main/allsky_runtime/DOCS.md#local-camera-image-for-a-home-assistant-dashboard).
