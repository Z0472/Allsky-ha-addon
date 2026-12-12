# Allsky for HA

**Version 1.0.1** · Unofficial Home Assistant OS app · ARM64

Run Allsky on the Raspberry Pi that hosts Home Assistant OS. You can leave a USB ZWO ASI and a Raspberry Pi HQ connected at the same time and switch between them. The app runs one capture session at a time.

[Install](#new-installation) · [Change camera](#changing-the-camera-after-initial-setup) · [Check a frame](#checking-the-first-frame) · [Focus](#focusing-the-camera) · [Update](#updates) · [Release history](https://github.com/Z0472/Allsky-ha-addon/blob/main/allsky_runtime/CHANGELOG.md)

## New installation

1. On a 64-bit Home Assistant OS system, add `https://github.com/Z0472/Allsky-ha-addon` to the app store repositories and install **Allsky for HA**. Keep **Protection Mode** enabled.
2. For a CSI camera, read [Raspberry Pi HQ boot setup](#raspberry-pi-hq-boot-setup) before connecting it. Connect your camera with the Pi powered off. Stop any other instance using it. Start the app and open its Web UI.
3. Choose **Camera setup**, select the detected camera and enter the latitude and longitude. The wizard accepts a decimal point or comma. Select **Configure and start**. Allsky creates the native profile and the app remembers the choice across restarts.
4. Allow the wizard to finish. Open **Control Deck** to check the first frame and **Original Allsky WebUI** for Live View, camera settings, the image archive, Overlay Editor, Module Manager and charts.

For manual first-time USB setup, enter coordinates in the HA app options and set `capture_enabled` to `true`. Use the wizard for first-time HQ selection. To disable guided capture persistently, set both `guided_setup` and `capture_enabled` to `false` and restart the app.

## Raspberry Pi HQ boot setup

For an existing HAOS installation, see the optional [Advanced SSH & Web Terminal guide and script](https://github.com/Z0472/Allsky-ha-addon/blob/main/tools/README.md). Start with the read-only check. The standard Terminal & SSH app is insufficient for this method. The offline procedure below works without terminal access.

This step applies to **Raspberry Pi 4 with the HQ (IMX477) on CSI**. USB ZWO needs no CSI settings. If **Camera setup** already lists the HQ, leave the boot configuration alone. Reinstalling the app on the same HAOS installation does not change it.

The Pi firmware loads the camera driver configuration when the host boots. The app installer cannot edit the boot partition. On a fresh HAOS image you can prepare it on your computer before the first boot. On an existing system, check detection first.

1. For an existing installation, make a backup, shut down the **whole host** and disconnect power before handling the CSI ribbon or boot media. Connect the HQ to the camera connector.
2. On your computer, open the **hassos-boot** partition of the HAOS boot card or drive. Ignore any request to format other partitions. Save a separate copy of the original `config.txt`. Edit the existing file at the root of **hassos-boot** as plain text. Keep its original name and all unrelated settings.
3. For an explicit HQ configuration, put these two settings under the final `[all]` section. Reuse an existing section and update any existing camera entries in place. Avoid duplicate or conflicting settings.

```ini
[all]
camera_auto_detect=0
dtoverlay=imx477
```

4. Save, eject the drive, put it back in the Pi and power on. A full host boot applies the change. Restarting only the app cannot apply firmware settings.
5. In **Camera setup**, look for **RPi / HQ** at index 0. Select it, start capture and check a new frame. If the camera remains absent, review the app log, check the ribbon with the Pi powered off and restore your saved `config.txt` if needed.

Automatic detection is an alternative. If `camera_auto_detect=1` already detects your camera, keep it and omit the manual overlay. The setting `camera=true` is not used. Neither method belongs in Home Assistant's `configuration.yaml` or the app's options.

[HAOS boot partition](https://contributors.home-assistant.io/os/operating-system/partitions/) · [Raspberry Pi camera overlays](https://www.raspberrypi.com/documentation/accessories/camera-software.html) · [Firmware settings](https://www.raspberrypi.com/documentation/computers/config_txt.html)

## Changing the camera after initial setup

1. Open **Camera setup** on the app overview. From Control Deck, choose **Diagnostics & tools → Camera setup**. The original WebUI also has a **Camera setup** link next to **Camera Type** under **Settings → Allsky Settings → Camera**.
2. Check **Current native camera**. Choose **Switch to Raspberry Pi HQ / IMX477** or **Switch to USB ZWO**. Leave both cameras connected. The switch pauses capture, selects the target and uses Allsky's native profile generator. The adapter keeps the previous profile for recovery if the switch fails or is interrupted.
3. After the profile is ready, open **Control Deck**. Verify the camera name, a new **Last Frame** time and a real image from the selected camera. Check the app log if the image does not arrive. Avoid repeated switches while capture is starting.

### Camera support

| Camera | Connection | Selection |
| --- | --- | --- |
| ZWO ASI | USB | The bundled ZWO SDK must recognise the model. Connect exactly one USB ZWO when switching back from HQ. |
| Raspberry Pi HQ | CSI | One official IMX477 at camera index 0. The native RPi capture program uses `rpicam-still` and `libcamera`. |

Other CSI sensors, multiple CSI cameras and simultaneous exposures from two cameras are outside the scope of this app. The broader [upstream requirements](https://github.com/AllskyTeam/allsky/blob/a3d160569849a883be8edce4c8e0106bd5e4197d/README.md#requirements) also cover other installations.

### HQ exposure and warnings

With **Auto White Balance** off and **Red Balance** and **Blue Balance** both set to zero, the HA adapter passes neutral gains of 1 and 1 to the HQ camera for that exposure. Saved values stay as entered. This applies to daytime and nighttime capture. Automatic mode and custom gains pass through unchanged.

When **Consistent Delays Between Images** is on, a 60-second maximum exposure and 30-second delay give a nominal 90-second interval even for short exposures. Allow several frames after a large change in light. A **Bad Image** message means that the camera returned a frame outside your brightness limits. Follow **Bad Images Info Help Tool** in the warning or open **Helper Tools** to review rejected frames. A camera timeout is a separate error.

### Replacing a USB ZWO with another ZWO

**Refresh** updates the USB camera list for an active ZWO profile. Use **Camera setup** for HQ ↔ ZWO switching. The HA integration hides **Refresh** on HQ.

For an existing USB ZWO profile, open **Original Allsky WebUI → Settings → Allsky Settings**. After connecting or disconnecting a USB ZWO camera, select **Refresh** under **Camera Type**. Leave **Restart Allsky after saving changes, if needed?** checked and click **Save changes**. Submit the camera change on its own.

Refresh keeps the current model when it is still connected. If you replace it with a single different USB ZWO, check the new **Camera Model** after the refresh. With several different ZWO models connected, choose the one you want under **Camera Model** and save again. Verify a new image under **Open Allsky Control Deck → Last Frame**. If you deliberately clear the restart checkbox, use **Manage Allsky → Start** when you are ready to resume capture. If the same model is connected twice, disconnect one before choosing it. The app identifies models and camera numbers and cannot distinguish identical units by serial number.

## Checking the first frame

- **Allsky is starting up** can remain on screen while automatic exposure settles, initial frames are skipped or Allsky rejects very dark or overexposed frames. Check **Settings → Apps → Allsky for HA → Log**. Look for recent `STARTING EXPOSURE`, `GOT IMAGE` and any `Bad Image` entries. Check the lens cap, illumination and exposure before changing image rejection thresholds.
- Leave native diagnostic logging at its default level of 1 for USB setup. The wizard uses the capture log for ZWO and a completed save from the current session for CSI. An interrupted initial setup can recover on restart.
- **Control Deck → Acquisition Telemetry** shows the measured gain and image mean for Raspberry Pi HQ. A gain of one appears as **1.00** on HQ. USB ZWO keeps its integer gain, including **0**.
- The panel uses the original camera measurements. It matches the HQ metadata file to the exposure start, including for manual exposures. It can also read the native auto-exposure log. During the next exposure the panel retains the last complete reading. A dash means no measurement is available yet. Processing or rejection of an image can leave the preview behind the latest measurement.
- Compare the overlay and panel for the **same exposure**. When capture restarts, the panel drops measurements from the previous session. If the screen looks out of date after an upgrade, reload it.

## Focusing the camera

1. Open the app's Web UI in Home Assistant and select **Camera setup**. Once capture starts, the wizard opens **Control Deck**. If you are on the setup form, follow **Control Deck** at the bottom. You can also choose **Open Allsky Control Deck** directly on the app landing page.
2. In **Current Camera Frame**, select **Full screen** if helpful. The preview checks for the latest image every five seconds. After turning the focus ring a little, wait for **Last Frame** to change before judging sharpness. A long exposure can span several preview checks.
3. To display a focus score, open **Original Allsky WebUI → Settings → Allsky Settings**. In **Both Day and Night Settings**, enable **Focus Mode**, leave **Restart Allsky after saving changes, if needed?** checked and select **Save changes**. Return to Control Deck. Each focus image shows `Focus Mode, metric = …` and `Frame: …`. With the same target and lighting, adjust the lens for the highest score. At night, use a bright, unsaturated star and adjust it to its smallest apparent size.
4. When finished, switch **Focus Mode** off and save to resume normal image processing, archiving and uploads.

## Camera location and capture restart

In the original Allsky WebUI, open **Settings → Allsky Settings → Both Day and Night Settings**. Under **Temperature Units**, enter **Latitude** and **Longitude** with a decimal point. Choose one format for each coordinate.

- Append a hemisphere letter, for example `49.123N` and `16.456E`. Use `N` or `S` for latitude and `E` or `W` for longitude.
- Enter an explicit sign, for example `+49.123` and `+16.456`. Use `-` for south or west.

Once a camera is configured, edit its location in the original Allsky WebUI. The latitude and longitude in the app's Configuration tab are for manual first-time setup. They can remain empty for an existing camera.

The app's first-start wizard also accepts unprefixed positive numbers and a decimal comma, for example `49,123` and `16,456`. It saves the camera location in Allsky's hemisphere format.

Leave **Restart Allsky after saving changes, if needed?** checked and select **Save changes** at the top. If capture is already stopped, open the arrow beside the version in the upper-left status bar and choose **Manage Allsky → Start**. The status bar shows the day or night mode calculated for the saved location. Open **Capture Mode** to see dawn, sunrise, midday, sunset, dusk and the next transition in the time zone supplied by Home Assistant. The **Angle** setting controls when capture changes mode. At the default of −6°, the transitions coincide with civil dawn and dusk.

## Settings editor, system and network

**Settings → Editor** opens the original Allsky editor for local/remote Website configuration and the app's `monitorable_logs.json`. The configured logs can refer to Allsky capture, periodic processing, Lighttpd and PHP-FPM.

**System → System** shows the Allsky version, capture state, configured camera and available archive space. Host power controls and network settings belong to Home Assistant OS. In **Networking**, the Ethernet and Wi-Fi controls are marked as managed by Home Assistant. Use the link to **Settings → System → Network**. Existing links to the standalone network pages open an explanation.

## Original settings, overlays and charts

The original settings form saves native settings. Its restart checkbox and the original start/stop controls address the app-local camera worker; they do not manage the HA host. Capture must already have been enabled by the wizard or app options. The original overlay and chart handlers persist their configuration. Original Module Manager edits the native processing flows.

For RPi capture settings, text values must fit on one line. Image filenames and day/night tuning paths cannot contain apostrophes or control characters; arbitrary extra capture arguments remain disabled. These checks also apply when capture starts from a saved profile.

The Control Deck's older restricted draft editor remains separate. For native overlay editing use **Original Allsky WebUI → Overlay Editor**. Highcharts is included for the original Chart Manager.

## Local camera image for a Home Assistant dashboard

1. Open the Allsky app's **Configuration** tab, enable `dashboard_snapshot_enabled`, save, and restart the app. Allow Allsky to finish a normal exposure. Its original `saveImage.sh` publishes the processed image, including any overlays applied by the capture flow. The dashboard copy is updated at most once per 30 seconds for each image format.
2. In **Settings → Devices & services → Add integration**, choose **Local file**. Enter `/media/allsky/latest.jpg` for JPEG captures or `/media/allsky/latest.png` for PNG. The first file must exist before setup. Local file reads the image from the shared media directory on the HAOS host.
3. Edit your dashboard and add a **Picture entity** card. Select the camera created by **Local file** and save the card. If you use the manual card editor, replace `camera.latest` in the example below with the entity ID shown for your camera under **Settings → Devices & services → Local file**.

```yaml
type: picture-entity
entity: camera.latest
name: Allsky
camera_view: auto
show_name: true
show_state: false
```

The last completed copy remains visible while capture is stopped or the option is disabled. The optional IIS presentation and MQTT sensor settings are independent. If you have customized Home Assistant's media directories and Local file rejects the path, allow the existing `/media/allsky` directory under `homeassistant.allowlist_external_dirs`.

## Home Assistant entities via MQTT

Use **Original Allsky WebUI → Module Manager → Publish Data to Redis/MQTT/REST/influxDB**. Set the MQTT broker, port, authentication and TLS as appropriate; enable MQTT and HA Discovery. Select native variables under **Extra data to export** and add Publish Data to the intended processing flow, after the modules producing those variables. Enable Star Count/Clear Sky in the night flow to obtain their results.

Home Assistant must have its MQTT integration connected to the same broker. Native Publish Data emits sensor/binary_sensor discovery and values. The default installation identity persists across container replacements. An explicit device ID overrides it. The original module does not publish an image entity or a separate availability topic.

Leave the HA option mqtt_enabled=false when configuring native flows. The older mqtt_enabled mode is a separate convenience configuration; disable it and restart before editing native Publish Data flows. Do not mix the two modes.

For automatic updates, choose **Daytime Capture** or **Nighttime Capture** in Module Manager. In the selected flow, turn on **Enabled** for Publish Data and **Publish to MQTT** in its settings. Save the settings dialog and then click the toolbar disk to save that flow. Repeat for the other phase if you want updates both day and night. The next normally processed frame reads the saved flow.

The Day/Night buttons beside **Test Module** choose the context for that manual test. To confirm automatic updates in Home Assistant, listen on the configured MQTT state topic and compare the `utc` values of two messages from successive frames.

The native Test Module action runs the installed Allsky test flow as the same unprivileged user as capture. Tests are serialized and limited to 30 seconds; rejected requests display an error. Publish Data tests can send real MQTT messages.

A broker can run on another Home Assistant machine. Use its LAN address and MQTT credentials. The standard Mosquitto app accepts Home Assistant users as well as local broker accounts, so a separate non-administrator account can be created on the broker's Home Assistant without changing existing credentials.

For the official Mosquitto app on the same Home Assistant machine, use MQTT Host `core-mosquitto`, port `1883` and SSL off for the internal non-TLS listener. Create a dedicated login in the broker's Logins options or use an account on that Home Assistant. Enter the same credentials in Publish Data and connect Home Assistant's MQTT integration to this broker. Do not use `localhost`, which would address the Allsky container itself.

## Original Allsky Website

The **Local** and **Remote** badges in the original WebUI refer to the optional presentation Websites. They do not indicate camera availability or access to Home Assistant. The running camera and native administration UI work with both Websites disabled. The separate `presentation_enabled` option is independent of these original Website badges.

### Enable the local Website

1. Open **Settings → Allsky Settings → Websites and Remote Server Settings** in the original WebUI.
2. Enable **Use Local Website** and save. This creates the original default Website configuration.
3. Open **Settings → Editor** and select **configuration.json (local Allsky Website)**. Complete entries marked `XX_NEED_TO_UPDATE_XX`, review the location, owner, lens and display options, and save.
4. Open **View** beside the **Local: Enabled** badge. The original Website opens inside the authenticated app and displays its current image and available galleries.

The original image/constellation presentation, gallery renderers and native Website settings are used. Local Website access remains restricted to the same Home Assistant administrator session. Enabling it does not expose a new network port or create a public Internet site. The native Settings Editor also retains the app's monitorable-log list.

Website data are stored under the app's persistent data directory. On update, the app reconnects the original Website code from the new image to the saved data. It does not execute PHP stored in the writable Website data directories. The local current-image directory is persistent; a retained frame is still an old frame until capture produces a new one.

### Remote Website

Set the original **Remote Website** server, protocol, port, user, password, URL and destination directory in **Settings → Allsky Settings → Websites and Remote Server Settings**. Configure the target before enabling transfers. The remote server must serve the original Website with PHP and allow the selected upload method.

The original installer is available inside the app at `/opt/runtime/allsky/remoteWebsiteInstall.sh`. It uses the saved destination and can run in automatic text mode with `--auto --text`. Invoke it as the existing `allsky` service user, with `ALLSKY_HOME=/opt/runtime/allsky` and `TERM=xterm`, so its configuration files remain writable by the original WebUI. As in upstream Allsky, this one-time installation uses a shell inside the app; the native WebUI does not provide an installer button. It transfers the original Website files and enables the Remote Website after installation; it does not create hosting or a domain. Use the original **remote_configuration.json (remote Allsky Website)** editor entry for later configuration changes so the native uploader sends them to the destination.

The release test installs the original remote Website on a disposable PHP server through FTP, then checks native configuration/media uploads and persistence across app restart. This is a controlled software test, not a connection to a user's hosting provider. Other upload protocols keep their upstream implementation and have not received this same end-to-end test.

### Website storage

Local and Remote Websites have their own **Days To Keep** settings. Their original default is **0**, meaning keep all Website products. The capture archive's `daystokeep` does not limit those copies. Choose the Website retention to match the available space on each destination. The original end-of-night processing applies these Website policies separately from capture archive retention.

## Storage and retention

In **Settings → Allsky Settings**, the original **Days To Keep** setting (`daystokeep`) controls the capture archive. Its original default is **14**; the app respects the value already saved in an existing installation. **0 keeps all archive dates.** Changing this setting can make older capture folders eligible for deletion.

Cleanup is the original Allsky code: when capture transitions from night to day, it runs `endOfNight.sh`, generates the night's products, and removes archive folders exceeding the configured number of retained dates. This retains a number of existing capture dates, not a byte quota. Local and Remote Website copies have their own settings, described above. This app does not run a separate replacement for the native cleanup algorithm.

The app's existing free-space check runs approximately every five seconds. Below **2 GiB** on the archive or configuration filesystem, capture and periodic processing stop. The WebUI remains available. This avoids continuing ordinary capture into the reserved space, but it does not reserve capacity against other Home Assistant services or enforce a quota on the whole disk.

A stopped camera cannot reach the next native night-to-day transition. If the retained nights themselves use too much space, free capacity or review **Days To Keep** before using the original **Manage Allsky → Start** action. Do not expect automatic cleanup of every kind of stored file or an automatic restart after low space.

The existing capture/periodic log maintenance keeps the final **5 MiB** when either log exceeds **10 MiB**. The dashboard export updates `latest.jpg` or `latest.png` in place rather than creating another chronological archive. Existing support ZIPs and saved messages are not automatically deleted by archive retention. The native database retains its upstream purge settings and behavior. In the pinned upstream, a global `daystokeep=0` is not a keep-forever setting for database tables without their own `purge_days` override: their cutoff is the current time. Do not equate archive retention and database-history retention. The original implementation is retained; see [native purge behavior](https://github.com/AllskyTeam/allsky/blob/a3d160569849a883be8edce4c8e0106bd5e4197d/scripts/modules/allsky_shared.py#L2026-L2135).

Open **System → System** in the original WebUI to see archive free space and capture state. Actual free capacity and retention depend on the installation; no fixed number of nights guarantees sufficient space for every camera resolution and capture interval.

## Optional presentation

Presentation port 8100 is unmapped by default. presentation_enabled and an explicit presentation_proxy_ip enable the existing read-only reverse-proxy presentation. presentation_sky_enabled optionally includes native star/clear-sky results. Administrative access remains through authenticated HA Ingress.

For **Native Sky Analysis**, enable `presentation_sky_enabled`, save and restart the app. Allow GET and HEAD for `sky.php` under the same public path as `telemetry.php`. For an IIS rewrite rule with a filename allowlist, add `sky[.]php` immediately after `health[.]php` in the existing alternatives. Opening `/allsky/sky.php` on a site mounted at `/allsky/` should return HTTP 200 and JSON containing `server_time`, `starcount` and `clearsky`, even before the first measurement.

Enable **Star Count** and **Clear Sky Indicator** in **Module Manager → Nighttime Capture** to calculate results from night frames. **No native module output** means no readable result file is available. **Stale** means the result timestamp is outside the ten-minute freshness window. If both labels show **Unavailable**, check the public `sky.php` response first.

## Native Help, Helper Tools and Getting Support

Open **Documentation** in the sidebar or **Help** on the current page to read the bundled Allsky manual inside Home Assistant. The manual includes its own search.

**Helper Tools** opens all six original pages. **Check Allsky** and **Bad Images** display their diagnostic reports. **Get Startrails Info** is available on the Startrails settings page. The comparison and calibration pages retain their controls, archive browsing and command previews. Their guides explain how to generate comparison files or update a website using standalone Allsky.

**Getting Support** lists existing ZIP archives in the app's private support directory. Administrators can download an archive, associate it with a GitHub issue or discussion, and delete it. For current app diagnostics, open **Settings → Apps → Allsky for HA → Log** in Home Assistant.

## Updates

The original Allsky WebUI can still report that a **newer upstream Allsky version** exists. This is informational only: the native version header displays **Updates via HA Apps only**. Allsky and its modules are pinned inside the tested app image. Do **not** run the original Allsky install/upgrade scripts inside this container. A newer upstream release does not change the running app until a new image has been built, checked and published.

Update through the Home Assistant app store, not Allsky's host installer/updater. Stop the app and create a backup before updating. Restart after the update and open the Web UI. The existing allsky_runtime slug and persistent data paths are unchanged. Installing this repository app alongside an older local app creates separate storage; automatic transfer between their Supervisor IDs is not implemented. Do not run both with the same camera or MQTT identity.

If you previously installed **Allsky runtime preview** from this repository, update it in place. The same app now appears as **Allsky for HA** in the store and sidebar. You can keep the existing profile. After restarting, verify the selected camera and a new image.

## Scope

**Physical tests.** A Raspberry Pi 4 running Home Assistant OS captured images with a USB ZWO ASI120MM Mini. Switching back to ZWO was confirmed during development. On 0.0.44 the same host switched from ZWO to the HQ and produced a daytime frame, then another after an app restart. The IMX477 was tested without a lens. These checks cover sensor acquisition and profile persistence. Outdoor image quality, a full night on HQ, Raspberry Pi 5 and other CSI sensors remain unverified.

**Software tests.** ARM64 tests exercise native capture with simulated camera input, both switching directions, profile recovery, day and night processing, focus and dark frames, gain and mean reporting, the WebUI, MQTT, archives, cold migration and rollback. Physical checks on earlier versions and software tests on the release image cover different conditions. Confirm your own camera and backup restore on your HAOS installation.

**Host boundaries.** Home Assistant OS manages the host, network and power. Use the app store for updates. Installing additional modules and running the Raspberry Pi OS installer inside the app are outside this integration's scope.

Liberation fonts retain legacy font names for compatibility; appearance can differ. Existing user fonts are preserved. Upstream and third-party notices remain applicable.
