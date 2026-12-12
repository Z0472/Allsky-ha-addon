# Allsky for Home Assistant — 0.0.45

Unofficial experimental ARM64 Home Assistant OS app based on the original Allsky runtime and WebUI. Install the prebuilt image through https://github.com/Z0472/Allsky-ha-addon; Raspberry Pi compilation is not required. Keep Protection Mode enabled.

## Changes in 0.0.45

- **Control Deck → Acquisition Telemetry** shows the measured gain and image mean for Raspberry Pi HQ. A gain of one appears as **1.00** on HQ. USB ZWO keeps its integer gain, including **0**.
- The panel uses the original camera measurements. It matches the HQ metadata file to the exposure start, including for manual exposures. It can also read the native auto-exposure log. During the next exposure the panel retains the last complete reading. A dash means no measurement is available yet. Processing or rejection of an image can leave the preview behind the latest measurement.
- Stop the app and back it up before updating through Home Assistant. Keep the existing profile and Protection Mode enabled. After capture resumes, check a new frame and compare gain with the overlay for that exposure. Reload the page if an old tab still shows the previous display.

## Changes in 0.0.44

- In **Settings → Allsky Settings → Camera**, use the **Camera setup** link next to **Camera Type** to change between RPi HQ and USB ZWO. Connect exactly one USB ZWO when switching back. **Refresh** is available for an active ZWO profile only. Reload an old settings page if it still shows Refresh for HQ.
- On HAOS, 0.0.43 successfully created an HQ profile but startup could stop on a missing first-save timestamp. Even after saving, a new unfiltered camera scan could cause a native capture crash. The adapter now sets the missing timestamp on validated switches and hands the fresh, cleaned camera data to the original capture program on every start. The adapter also checks native profile links through the runtime directory symlink.
- Stop the app and back it up before updating. Keep Protection Mode enabled. If HQ is already selected and saved, start the updated app with that profile. If an earlier incomplete setup still asks for configuration, review and confirm it once in **Settings → Allsky Settings**. Avoid resetting defaults. Use **Camera setup** for switching between camera types.
- Check **Control Deck → Last Frame** for a new exposure from the current session. A saved profile alone does not confirm capture. Physical IMX477 exposure and gain still require a test on the device.
- The ARM64 switch test now covers the first saved frame with simulated camera data. The original CLI metadata parser sees eight additional empty camera slots, each with a Flip control.

## Changes in 0.0.43

- On a physical HAOS Raspberry Pi 4, changing from ZWO to HQ stopped with `makeChanges.sh` exit 139. The native WebUI-mode backend change re-runs the original CSI helper, which can reintroduce eight empty metadata rows. The HA adapter now uses the upstream install-mode profile generator with a previously validated and sanitized single-HQ inventory. This avoids the second CSI rescan and leaves upstream code unchanged.
- The previous ZWO profile, hardlinks, native Allsky WebUI, MQTT and image archive are retained. The capture worker resumes the selected backend only after successful native configuration.
- Native setup failures are reported with exit codes and additional diagnostics in HA app logs. CI now runs the original `capture_RPi` capability generator with synthetic CSI metadata, in addition to Python unit tests.
- A successfully configured real HQ profile and first genuine HQ image are still pending physical verification. Do not retry repeatedly on 0.0.42 after a 139 failure.

## Changes in 0.0.42

- On actual HAOS Raspberry Pi 4, `rpicam-still --list-cameras` sees one HQ/IMX477 at index 0, but the original metadata helper produced eight empty additional `camera RPi` slots. The HA integration now ignores only these validated empty entries while continuing to reject an actual second camera and malformed metadata. The upstream helper itself remains unmodified.
- A configured USB ZWO camera can use **Camera setup** to switch to the detected HQ backend without discarding the original profile. Existing native camera settings, the WebUI, MQTT and image archive are preserved.
- Hardware acceptance: only actual IMX477 enumeration and metadata were confirmed on an HAOS Raspberry Pi 4; real HQ image acquisition remains pending. ARM64 HAOS also runs on Raspberry Pi 3 and 5, but this add-on's CSI access and capture on those boards have not been tested.

## Changes in 0.0.41

- Fix a confirmed Home Assistant OS CSI device-access problem: permit Supervisor video devices and selected `/dev/dma_heap` allocators, add the host CSI group to the non-root camera process only, and allow the external `rpicam-still` CLI to access root-owned DMA heaps without granting root to the native Allsky capture worker or WebUI.
- On a configured ZWO system, **Camera setup** now opens an HA-only explicit backend switch. The target camera must be detected: exactly one HQ/IMX477 at index 0 or exactly one USB ZWO when switching back. Native Allsky `makeChanges.sh` creates the new profile. A durable transaction preserves the previous profile and restores it after a failed switch or interrupted operation.
- Keep the original Allsky sources pinned, its native WebUI unchanged, and Protection Mode enabled. Real HQ capture and physical switching on HAOS are still unverified until tested on actual hardware.
- Existing native `Camera Type → Refresh` continues to work for ZWO models only. Do not select Refresh to switch backend; use the HA **Camera setup** link.

## Changes in 0.0.40

The native Allsky WebUI now shows **Updates via HA Apps only** next to its upstream version. A newer upstream Allsky release can still be announced, but it does not install in the HAOS app. Update the tested HA app via Home Assistant. The pinned original Allsky and modules, physical camera behavior, and persistent storage layout remain unchanged from 0.0.39.

## Changes in 0.0.39

This update restores the original Local Website behind Home Assistant Ingress and the original local/remote Website configuration editor. Its code remains the pinned Allsky Website; configuration, completed products and the latest local image survive app restarts. The original remote installer and upload scripts are retained.

System Messages now resolve internal page links through the active Ingress path, including messages saved by older versions. The original Logout button is inactive because authentication belongs to Home Assistant. Archive cleanup uses the original Allsky end-of-night processing and the app retains its existing low-space capture guard. See the Website and storage sections below.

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

## Changes in 0.0.38

The release includes the original RPi capture backend alongside USB ZWO. Its initial experimental CSI scope is **one official Raspberry Pi HQ / IMX477 at camera index 0**. Native first setup, capture, day/night processing, focus, dark frames, settings saves and container restarts passed software tests with synthetic camera input. USB ZWO regression tests also passed.

**Physical CSI device access, genuine images and exposure/gain behavior on Home Assistant OS have not been verified.** This release is available for experimentation; it does not guarantee that an HQ camera will work on a particular HAOS host. Other CSI sensors, multiple CSI cameras, CSI Refresh and switching an existing profile between ZWO and RPi are outside the accepted scope. Keep Protection Mode enabled; this update adds no host-device, group or port grants.

Before first-start confirmation the wizard only lists cameras. Native capability acquisition and profile creation follow the accepted request. A persistent installation journal allows an interrupted fresh setup to recover after restart without replacing an existing profile. CSI readiness requires a completed normal, focus or dark-frame save from the current capture session; an old image or startup notification cannot complete the wizard.

## Camera location and capture restart in 0.0.36

In the original Allsky WebUI, open **Settings → Allsky Settings → Both Day and Night Settings**. Under **Temperature Units**, enter **Latitude** and **Longitude** with a decimal point. Choose one format for each coordinate.

- Append a hemisphere letter, for example `49.123N` and `16.456E`. Use `N` or `S` for latitude and `E` or `W` for longitude.
- Enter an explicit sign, for example `+49.123` and `+16.456`. Use `-` for south or west.

Once a camera is configured, edit its location in the original Allsky WebUI. The latitude and longitude in the app's Configuration tab are for manual first-time setup. They can remain empty for an existing camera.

The app's first-start wizard also accepts unprefixed positive numbers and a decimal comma, for example `49,123` and `16,456`. It saves the camera location in Allsky's hemisphere format.

Leave **Restart Allsky after saving changes, if needed?** checked and select **Save changes** at the top. If capture is already stopped, open the arrow beside the version in the upper-left status bar and choose **Manage Allsky → Start**. The status bar shows the day or night mode calculated for the saved location. Open **Capture Mode** to see dawn, sunrise, midday, sunset, dusk and the next transition in the time zone supplied by Home Assistant. The **Angle** setting controls when capture changes mode. At the default of −6°, the transitions coincide with civil dawn and dusk.

In 0.0.35, the app's capture supervisor could stop at startup when it read valid coordinates such as `49.123N` from Allsky. Version 0.0.36 reads those values and passes hemisphere coordinates to the bundled `sunwait` tool when Allsky requests a solar calculation with signed values.

## Changes in 0.0.35

Enable `dashboard_snapshot_enabled` in the app configuration to display the latest completed Allsky exposure on a Home Assistant dashboard using the built-in **Local file** camera integration.

## Changes in 0.0.34

The **Clear messages** button works in the original Allsky WebUI opened through Home Assistant. If new messages arrive while the page is open, refresh the page before clearing them. The release also repairs native WebUI Help links.

## New installation

1. Connect the supported USB ZWO camera and stop any other app using it. For the experimental HQ path, use a single official IMX477 at CSI index 0 and read the [CSI limits](#camera-support) before proceeding.
2. Start this app and open its Web UI in Home Assistant.
3. In the first-start wizard choose the detected camera, enter latitude and longitude (decimal dot or comma), and confirm start. Original Allsky scripts create the camera configuration. The choice to capture persists across app restarts. Wait for the first successful exposure before the wizard redirects; long exposures can take time. If capture exits early the wizard reports failure instead of completion. USB ZWO readiness uses the native default diagnostic log level (1); disabling native logging can prevent that confirmation. CSI readiness uses the completed frame from the current capture session.
4. Open **Original Allsky WebUI** from Control Deck for Live View, camera settings, the image archive, Overlay Editor, Module Manager and Highcharts charts.

Existing configured installations retain their configuration and current capture options. For manual first-time USB setup, enter coordinates in the HA app options and set capture_enabled=true. Use the wizard for first-time HQ selection. To disable guided capture persistently, set both guided_setup and capture_enabled to false and restart the app.

## Focusing the camera

1. Open the app's Web UI in Home Assistant and select **Camera setup**. Once capture starts, the wizard opens **Control Deck**. If you are on the setup form, follow **Control Deck** at the bottom. You can also choose **Open Allsky Control Deck** directly on the app landing page.
2. In **Current Camera Frame**, select **Full screen** if helpful. The preview checks for the latest image every five seconds. After turning the focus ring a little, wait for **Last Frame** to change before judging sharpness. A long exposure can span several preview checks.
3. To display a focus score, open **Original Allsky WebUI → Settings → Allsky Settings**. In **Both Day and Night Settings**, enable **Focus Mode**, leave **Restart Allsky after saving changes, if needed?** checked and select **Save changes**. Return to Control Deck. Each focus image shows `Focus Mode, metric = …` and `Frame: …`. With the same target and lighting, adjust the lens for the highest score. At night, use a bright, unsaturated star and adjust it to its smallest apparent size.
4. When finished, switch **Focus Mode** off and save to resume normal image processing, archiving and uploads.

## Changing the camera after initial setup

For an existing USB ZWO profile, open **Original Allsky WebUI → Settings → Allsky Settings**. After connecting or disconnecting a USB ZWO camera, select **Refresh** under **Camera Type**. Leave **Restart Allsky after saving changes, if needed?** checked and click **Save changes**. Submit the camera change on its own.

Refresh keeps the current model when it is still connected. If you replace it with a single different USB ZWO, check the new **Camera Model** after the refresh. With several different ZWO models connected, choose the one you want under **Camera Model** and save again. Verify a new image under **Open Allsky Control Deck → Last Frame**. If you deliberately clear the restart checkbox, use **Manage Allsky → Start** when you are ready to resume capture. If the same model is connected twice, disconnect one before choosing it. The app identifies models and camera numbers and cannot distinguish identical units by serial number.

### Camera support

The ARM64 app retains USB ZWO ASI capture through its bundled SDK. Version 0.0.38 also includes the original **RPi** capture program, `rpicam-still` and `libcamera` for experimental first-time selection of **one official HQ / IMX477 at index 0**.

HQ software acceptance uses the real native program with explicitly synthetic camera metadata and image pixels. It does not verify HAOS device visibility, physical camera access or genuine sensor exposures. If the HQ is not listed or capture cannot start, inspect the app log; do not treat the presence of the RPi software as proof of hardware compatibility.

Normal settings for an existing HQ profile can be saved through the original WebUI. **CSI Refresh in the original Allsky WebUI remains unavailable.** Version 0.0.41 provides a separate HA adapter Camera setup backend switch for one supported HQ or a single ZWO; this still requires physical acceptance. Other Raspberry Pi or Arducam modules and multiple CSI cameras are outside this release's accepted scope, even when listed in the broader [upstream camera requirements](https://github.com/AllskyTeam/allsky/blob/a3d160569849a883be8edce4c8e0106bd5e4197d/README.md#requirements).

## Settings editor, system and network

**Settings → Editor** opens the original Allsky editor for local/remote Website configuration and the app's `monitorable_logs.json`. The configured logs can refer to Allsky capture, periodic processing, Lighttpd and PHP-FPM.

**System → System** shows the Allsky version, capture state, configured camera and available archive space. Host power controls and network settings belong to Home Assistant OS. In **Networking**, the Ethernet and Wi-Fi controls are marked as managed by Home Assistant. Use the link to **Settings → System → Network**. Existing links to the standalone network pages open an explanation.

## Original settings, overlays and charts

The original settings form saves native settings. Its restart checkbox and the original start/stop controls address the app-local camera worker; they do not manage the HA host. Capture must already have been enabled by the wizard or app options. The original overlay and chart handlers persist their configuration. Original Module Manager edits the native processing flows.

For RPi capture settings, text values must fit on one line. Image filenames and day/night tuning paths cannot contain apostrophes or control characters; arbitrary extra capture arguments remain disabled. These checks also apply when capture starts from a saved profile.

The Control Deck's older restricted draft editor remains separate. For native overlay editing use **Original Allsky WebUI → Overlay Editor**. Highcharts is included for the original Chart Manager.

## Native Help, Helper Tools and Getting Support

Open **Documentation** in the sidebar or **Help** on the current page to read the bundled Allsky manual inside Home Assistant. The manual includes its own search.

**Helper Tools** opens all six original pages. **Check Allsky** and **Bad Images** display their diagnostic reports. **Get Startrails Info** is available on the Startrails settings page. The comparison and calibration pages retain their controls, archive browsing and command previews. Their guides explain how to generate comparison files or update a website using standalone Allsky.

**Getting Support** lists existing ZIP archives in the app's private support directory. Administrators can download an archive, associate it with a GitHub issue or discussion, and delete it. For current app diagnostics, open **Settings → Apps → Allsky runtime preview → Log** in Home Assistant.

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

In 0.0.32 the native Test Module action runs the installed Allsky test flow as the same unprivileged user as capture. Tests are serialized and limited to 30 seconds; rejected requests display an error. Publish Data tests can send real MQTT messages.

A broker can run on another Home Assistant machine. Use its LAN address and MQTT credentials. The standard Mosquitto app accepts Home Assistant users as well as local broker accounts, so a separate non-administrator account can be created on the broker's Home Assistant without changing existing credentials.

For the official Mosquitto app on the same Home Assistant machine, use MQTT Host `core-mosquitto`, port `1883` and SSL off for the internal non-TLS listener. Create a dedicated login in the broker's Logins options or use an account on that Home Assistant. Enter the same credentials in Publish Data and connect Home Assistant's MQTT integration to this broker. Do not use `localhost`, which would address the Allsky container itself.

## Updates

The original Allsky WebUI can still report that a **newer upstream Allsky version** exists. This is informational only: the native version header displays **Updates via HA Apps only**. Allsky and its modules are pinned inside the tested app image. Do **not** run the original Allsky install/upgrade scripts inside this container. A newer upstream release does not change the running app until a new image has been built, checked and published.

Update through the Home Assistant app store, not Allsky's host installer/updater. Stop the app and create a backup before updating. Restart after the update and open the Web UI. The existing allsky_runtime slug and persistent data paths are unchanged. Installing this repository app alongside an older local app creates separate storage; automatic transfer between their Supervisor IDs is not implemented. Do not run both with the same camera or MQTT identity.

## Optional presentation

Presentation port 8100 is unmapped by default. presentation_enabled and an explicit presentation_proxy_ip enable the existing read-only reverse-proxy presentation. presentation_sky_enabled optionally includes native star/clear-sky results. Administrative access remains through authenticated HA Ingress.

For **Native Sky Analysis**, enable `presentation_sky_enabled`, save and restart the app. Allow GET and HEAD for `sky.php` under the same public path as `telemetry.php`. For an IIS rewrite rule with a filename allowlist, add `sky[.]php` immediately after `health[.]php` in the existing alternatives. Opening `/allsky/sky.php` on a site mounted at `/allsky/` should return HTTP 200 and JSON containing `server_time`, `starcount` and `clearsky`, even before the first measurement.

Enable **Star Count** and **Clear Sky Indicator** in **Module Manager → Nighttime Capture** to calculate results from night frames. **No native module output** means no readable result file is available. **Stale** means the result timestamp is outside the ten-minute freshness window. If both labels show **Unavailable**, check the public `sky.php` response first.

## Scope

The app supports USB ZWO capture on aarch64 HAOS and an experimental single Raspberry Pi HQ (IMX477) at index 0. A physical HAOS Raspberry Pi 4 on 0.0.44 switched from ZWO to HQ, captured a daytime frame and produced a new HQ frame after an app restart. This lensless test does not establish outdoor image quality, night performance or compatibility with other boards. Use Camera setup to switch camera types. The original WebUI retains USB ZWO Refresh and model selection. Host OS administration, module installation and upstream in-place upgrades remain outside the scope of this app.

Software acceptance exercises original native provisioning through Ingress, metadata and settings hardlinks, interrupted-install recovery, fresh CSI frame readiness, day/night/focus/dark processing, device-loss simulation and container restart. Native USB profile creation and camera replacement, native pages/assets, settings/overlay/chart/module writes, MQTT, archive products and persistent storage also pass their regression checks. Cold migration and independent rollback use the exact released 0.0.37 image and include negative corruption checks. These are isolated container tests, not an actual Supervisor backup/restore. Real camera acquisition, physical HA Ingress interaction, night products and Supervisor backup/restore still require acceptance on hardware for this exact version. Host functions remain managed by Home Assistant OS.

Liberation fonts retain legacy font names for compatibility; appearance can differ. Existing user fonts are preserved. Upstream and third-party notices remain applicable.
