# Changelog

## 1.0.1 — stable

- Raspberry Pi HQ uses neutral red and blue gains for a manual white balance of zero on both channels. This keeps the camera from switching to automatic white balance during long exposures. Automatic mode and explicit nonzero values are preserved.
- Restarting capture from the WebUI now stops the active HQ camera command along with its capture session. The original exposure timeout remains in force.
- Restore warning images using the bundled Liberation Sans Bold font. The **Bad Images Info Help Tool** link also works in warnings saved before the update.
- The update leaves stored camera profiles, day and night timings, image rejection thresholds, MQTT settings, permissions and the two upstream revisions unchanged.

## 1.0.0 — stable

- **Allsky for HA** replaces **Allsky runtime preview** in the store and sidebar. Update in place to keep the current camera profile, options and archive. Keep Protection Mode enabled.
- The first stable release brings together USB ZWO ASI and Raspberry Pi HQ (IMX477) capture. Both cameras can remain connected. Use **Camera setup** to switch between them, with one active at a time.
- The guide covers setup, switching, checking the first image, Control Deck telemetry and recovery. The capture code, camera settings, upstream revisions and access permissions are unchanged from 0.0.45.

## 0.0.45 — experimental

- Fix missing or stale **Reported Gain** and **Reported Image Mean** for Raspberry Pi HQ (IMX477) in Control Deck and the optional read-only presentation.
- Show HQ gain with two decimals, retain integer USB ZWO gain including zero, and distinguish measured brightness from the target.
- Match native camera metadata to exposure starts for manual HQ capture. Discard readings from prior capture sessions. No changes to camera settings, upstream pins, capture programs or native WebUI.
- Test both native log formats, the dashboard display and native software capture through PHP on ARM64.

## 0.0.44 — experimental

- In the Home Assistant WebUI, open **Camera setup** directly from Camera Type to switch between HQ and ZWO. Hide the unsupported Refresh option on HQ. Preserve ZWO Refresh.
- Fix a second Raspberry Pi HQ startup failure observed after a successful ZWO to HQ profile switch. The HA worker now supplies its freshly checked inventory to native capture on every launch. The startup script verifies it and avoids a second metadata scan.
- Remove the synthetic Flip control paired with each known empty CSI slot. Keep the actual HQ controls and reject unsupported or ambiguous cameras.
- Set a missing `lastchanged` after the selected profile passes validation, before restarting capture. Keep existing timestamps and model-specific hardlinks. Fix link detection through the HA config directory symlink.
- Extend ARM64 testing through the first saved synthetic frame after a backend switch with eight empty slots. Real IMX477 capture on HAOS still requires hardware verification. Original Allsky, Modules and camera binaries are unchanged.

## 0.0.43 — experimental

- Fix real HAOS Raspberry Pi HQ / IMX477 backend switching after native `makeChanges.sh` returned exit 139. The adapter now passes a validated single-camera inventory through the original Allsky install-mode camera profile generator instead of invoking a second unsanitized CSI rescan from the native WebUI mode.
- Preserve original Allsky and Modules pins, upstream source, native capture binaries, native WebUI, USB ZWO setup and camera rollback. Existing setup still uses the original Allsky scripts and native model-specific profile files.
- Capture the bounded native script stderr/stdout in the HA app log when provisioning fails, instead of exposing only an opaque process return code.
- Add native ARM64 integration coverage for switching an existing synthetic ZWO profile to original HQ capabilities using the real `capture_RPi`, with synthetic physical-camera enumeration that intentionally produces eight phantom entries before adapter filtering.
- Physical HQ image acquisition remains unverified on HAOS; the real-world status of other Raspberry Pi models must be validated separately.

## 0.0.42 — experimental

- Fix real Raspberry Pi HQ / IMX477 camera switching after HAOS hardware discovery passed: the pinned original metadata helper can emit eight empty `camera RPi` records after the one valid sensor. Ignore only validated empty slots in the HA adapter while rejecting duplicate, malformed and genuinely multiple cameras.
- Validate and sanitize the adapter-generated camera inventory without editing original Allsky sources; preserve the native camera model and capabilities, other backend records, and rollback of an existing ZWO profile.
- Include regression tests based on the observed `0=imx477` and eight blank slots, plus malformed/duplicate and two-real-camera cases. Retain the proven CSI/DMA grants of 0.0.41, the pinned upstream revisions and all native WebUI/MQTT/storage behavior.
- Physical HQ image capture remains to be verified on actual HAOS hardware. Raspberry Pi 3/5 and other CSI sensor models are not claimed as tested.

## 0.0.41 — experimental

- HAOS CSI diagnostics: RPi HQ / IMX477 was detected by host Unicam, but the existing app failed with `Could not open any dmaHeap device`. The app requests Supervisor VIDEO rules and explicit DMA heap device rules; the camera worker receives the host CSI group, and only the external `rpicam-still` executable receives narrowly scoped DAC override for HAOS root-owned DMA heaps.
- Add an explicit HA-only camera-setup path to switch an existing ZWO profile to a single detected HQ camera, or back to one USB ZWO, using the original pinned Allsky native profile generator and a crash-recoverable rollback journal. The native Allsky WebUI and upstream sources remain pinned and untouched by this release.
- Keep capture, media, MQTT, installation identity, and WebUI configuration persistent. Existing ZWO refresh/model selection remains available. Keep Protection Mode enabled.
- Physical HQ image capture and cross-backend switching require verification on real HAOS hardware; CI tests use simulated cameras.

## 0.0.40 — experimental

- Keep the original Allsky source and modules pinned to the same commits as 0.0.39; no camera/CSI or capture change.
- Show **Updates via HA Apps only** alongside the pinned Allsky version in the original WebUI. The upstream new-release indicator remains informational; do not run in-place Allsky upgrades inside HAOS.
- Apply the HA-only version guidance at image build using the exact upstream anchor, with a matching native Ingress regression test. Upstream files are never modified in the upstream repository.
- Keep the existing app slug, data/backup behavior, Protection Mode and all original camera settings; physical CSI hardware acceptance remains pending.

## 0.0.39 — experimental

- Restore the original Allsky Local Website through authenticated Home Assistant Ingress, including its native configuration editor, latest image, galleries and persistent Website data. Retain the original Remote Website installer and upload scripts.
- Repair internal links in System Messages, including Startrails Settings and messages saved before this update. Resolve the current Ingress path when rendering; keep true external links unchanged.
- Show Logout as inactive in the original WebUI because Home Assistant manages authentication.
- Retain the original Allsky archive and Website retention settings and end-of-night cleanup. The app keeps its existing 2 GiB capture reserve; this release does not introduce another archive-deletion policy or automatic camera-restart policy.
- Include native Website/FTP, historical-message, Logout and exact-0.0.38 upgrade/rollback regression gates. Camera inputs in CI remain synthetic; physical HQ/IMX477 support on HAOS remains unverified.

## 0.0.38 — experimental

- Include the original Allsky RPi capture backend and pinned Raspberry Pi camera userspace alongside USB ZWO. Initial CSI scope is one official HQ / IMX477 at index 0; physical CSI operation on HAOS remains unverified.
- Select cameras by identity in first setup. List CSI cameras without taking an exposure before confirmation, then use native capability and profile generation.
- Recover interrupted fresh installation after restart and preserve existing camera profiles. Complete CSI setup only after a saved frame from the current capture session, including native focus and dark-frame modes.
- Retain the original RPi settings form and native session/CSRF checks. Reject control characters in capture values, apostrophes in quoted filenames/tuning paths and arbitrary extra capture arguments.
- Pass software acceptance for native CSI setup/capture with synthetic input, USB ZWO regression, WebUI, MQTT, archive products and exact-0.0.37 cold migration/independent rollback. These tests do not establish physical CSI support or actual HA Supervisor backup/restore.
- Keep existing Protection Mode, device/group/port grants, image package, persistent paths and app slug. CSI Refresh, multiple CSI cameras, other sensors and replacement between ZWO/RPi backends remain outside the accepted scope.

## 0.0.37

- Restore **Camera Type → Refresh** in the original Allsky WebUI for an existing USB ZWO installation. The app reads the connected cameras again when you save.
- Select a connected ZWO with **Camera Model** and save to use its native Allsky profile. Check **Last Frame** in Control Deck for the first new exposure.

## 0.0.36

- Fix the app's capture supervisor rejecting valid Allsky hemisphere coordinates on restart. First-camera setup now saves the location in the same format.
- Pass signed coordinates to the bundled `sunwait` tool in hemisphere format for day/night calculations. The original WebUI continues to accept explicit signs or hemisphere letters with a decimal point. The app's first-start wizard also accepts a decimal comma.
- Use the Home Assistant time zone for the WebUI solar times and transition countdown.

## 0.0.35

- Add an optional local dashboard camera image. The original capture process exports its completed frame to the shared media directory for Home Assistant’s Local file camera.
- Restore the native Settings editor for the local log list and the System status page. Mark host networking and power controls as managed by Home Assistant.

## 0.0.34

- Fix **Clear messages** in the original Allsky WebUI behind Home Assistant Ingress. If new messages arrive while the page is open, refresh before clearing them.
- Restore the original Documentation, Chart Manager, Module Manager and Publish Data Help links inside Home Assistant Ingress, including the bundled manual and its search index.
- Restore the six original Helper Tools pages, three diagnostic reports, archive browsing and command previews. The four generators link to their original guides and explain which operations require standalone Allsky.
- Restore Getting Support for listing, downloading, associating and removing local support ZIP archives. The page points to the Home Assistant app log for diagnostics.

## 0.0.33

- Complete native first-camera provisioning with verified `lastchanged`, camera and location metadata without overwriting existing configuration.
- Wait for a fresh successful ZWO SDK exposure read before completing the first-start wizard; report early process exit as failure, not success.
- Regression tests cover fresh upstream bootstrap with simulated hardware, hardlinks, configuration preservation and early failure. Physical camera acceptance is pending.

## 0.0.32

- Fix the original Module Manager Test Module action through authenticated HA Ingress.
- Run the native test flow as the existing unprivileged container user, with a timeout and serialized temporary files.
- Return a readable error when an Ingress request is rejected.
- Add HTTP-to-MQTT acceptance using the real native flow runner, saved credentials and an isolated authenticated broker.

## 0.0.31

- Graphical first-start wizard: detect/select USB ZWO camera, enter coordinates, provision using original Allsky scripts, persist capture consent.
- Original Allsky WebUI through authenticated HA Ingress, including Highcharts.
- Native camera-settings save and app-local capture start/stop/restart with original CSRF validation.
- Original Overlay Editor, Module Manager and chart configuration writes; preserved persistent configuration.
- Original Publish Data configuration and variable selection for MQTT Discovery; stable device identity across container replacements.
- Retain the existing slug, protected execution and optional read-only presentation. CSI and host OS administration remain outside this release.

## 0.0.30 (candidate)

- Single-step first-camera setup: enter coordinates and enable capture once; native provisioning automatically precedes capture. Existing setup-only mode remains optional.
- First-start instructions in private Control Deck; no automatic capture without explicit opt-in.
- Decimal comma coordinates, HTML MIME and direct archive link.

- Optional public native Star Count and Clear Sky panel, independently disabled by default.
- Typed allowlist, stale/invalid output suppression and no administrative links; no public archive or settings access.
- Separate trusted-proxy HTTP acceptance and negative tests; physical deployment not authorized.

## 0.0.29 (CI #67 passed)

- Persist supported original text-field position, top-left position, rotation, font size, opacity, fill and stroke alongside literal labels. Bound values and preserve all other native source properties. Active template remains untouched; image management and activation remain open.
- HTTP tests cover invalid geometry, valid layout, source isolation and restart persistence.

## 0.0.28 (CI #66 passed)

- Exclude unused upstream Highcharts from the final image at build time, guarded by pinned tree and native editor manifest checks. Original upstream analytics UI is not included in this candidate; existing sky telemetry and native processing retained.

## 0.0.27 (CI #62 passed)

- Build-time substitution of pinned Microsoft system fonts with Debian Liberation 2; retain legacy font names for template compatibility. Webdings unsupported, approximate alternatives for other non-equivalent families.
- Include Liberation and HA-Allsky license notices; existing persistent user font files are untouched.
- Verify original source inventory, HTTP font bytes and native Pillow font loading. No public image publication yet.

## 0.0.26 (CI #59–61 passed)

- Private original editor save for literal text drafts only; native source and active settings unchanged.
- Optimistic revision check, CSRF, private durable storage and restart persistence test.
- Layout, image uploads and restart-time activation of draft contents remain unsupported.

## 0.0.25 (CI #58 passed)

- Build original Overlay Editor markup and manifest-selected JS/CSS within the self-contained app context; private read-only preview using explicit day/night selection.
- Native AJAX read routes for template/config, original field catalog and audited Arial font. No save, upload, deletion or runtime activation through the editor yet.
- Verify exact packaged bytes, HTTP access and denial of administrative routes; hardware and integrated browser acceptance still pending.

## 0.0.24

- Private native overlay template catalog and configuration bundle reads; strict template and ingress checks.
- Staged selection with restart-time application; original capture settings preserved.
- Existing native archive, selected settings, module editing and MQTT integration retained.
- Source-only ARM64 runtime candidate CI [#55](https://github.com/Z0472/ha-allsky/actions/runs/47803222965) passed. Full native editor and physical acceptance remain open.

Entries marked as candidates describe earlier development milestones.
