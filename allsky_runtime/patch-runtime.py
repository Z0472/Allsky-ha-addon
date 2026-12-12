"""Narrow, fail-closed adaptations to the pinned upstream shell runtime."""
from pathlib import Path
import re
root = Path("/opt/upstream")
p = root / "allsky.sh"
s = p.read_text()
pattern = r"(?ms)^\treset_usb\(\)[^\n]*\n\t\{\n.*?^\t\}\n(?=\nelse\s*# RPi)"
s, n = re.subn(pattern, '\treset_usb()\n\t{\n\t\techo "HAOS: USB hub reset disabled; inspect camera connection" >&2\n\t\tset_allsky_status "${ALLSKY_STATUS_ERROR}"\n\t\texit "${ALLSKY_EXIT_RESET_USB}"\n\t}\n', s)
assert n == 1, "Upstream USB reset function changed"
old = 'get_connected_cameras_info "true" > "${ALLSKY_CONNECTED_CAMERAS_INFO}"'
assert s.count(old) == 1
s = s.replace(old, '''if [[ ${CAMERA_TYPE} == "RPi" ]]; then
    # The HA worker already performed a fresh isolated metadata probe.
    # Running getRPiCameraInfo here would overwrite its sanitized inventory.
    csi_hash="$(sha256sum < "${ALLSKY_CONNECTED_CAMERAS_INFO}")" || exit "${ALLSKY_EXIT_NO_CAMERA}"
    if [[ -z "${HA_ALLSKY_CSI_SHA256:-}" || "${csi_hash%% *}" != "${HA_ALLSKY_CSI_SHA256}" ]]; then
        echo "HAOS: missing or changed CSI camera inventory" >&2
        exit "${ALLSKY_EXIT_NO_CAMERA}"
    fi
else
    "${ALLSKY_BIN}/zwo-inventory" > "${ALLSKY_CONNECTED_CAMERAS_INFO}" || exit "${ALLSKY_EXIT_ERROR_STOP}"
fi''')
s = s.replace('sudo chgrp "${WEBSERVER_GROUP}"', 'chgrp allsky').replace('sudo chmod 775', 'chmod 775')
assert 'uhubctl' not in s
p.write_text(s)

# The pinned sidebar emits a stray quote in "/docs'". A relative link follows
# the same Ingress base as the original page and module help links.
p = root / "html/index.php"
s = p.read_text()
old = '''"href" => "/docs'",'''
assert s.count(old) == 1, "Upstream documentation menu link changed"
p.write_text(s.replace(old, '"href" => "docs/index.html",', 1))

# Native Test Module uses the installed flow runner as the existing unprivileged
# web/camera user. Bound runtime and retain the original runner and MQTT module.
p = root / "html/includes/moduleutil.php"
s = p.read_text()
old = """        $argv = [
            '/usr/bin/sudo',
            $this->allsky_scripts . '/test_flow.sh',"""
assert s.count(old) == 1, "Upstream module test command changed"
s = s.replace(old, """        $argv = [
            '/usr/bin/timeout', '--kill-after=5s', '30s', '/bin/bash',
            $this->allsky_scripts . '/test_flow.sh',""", 1)
p.write_text(s)

p = root / "scripts/test_flow.sh"
s = p.read_text()
old = 'python3 "${PY_SCRIPT}" --test'
assert s.count(old) == 1, "Upstream module test runner changed"
s = s.replace(old, '"${ALLSKY_HOME}/venv/bin/python3" "${PY_SCRIPT}" --test', 1)
p.write_text(s)
p = root / "scripts/functions.sh"
s = p.read_text()
# get_connected_camera_models --full supplies allsky.sh with the physical index.
# Formatting the literal "ZWO" as %d silently reports zero for every camera.
old = r'printf("%s\t%d\t%s\n", camera_type, camera_type, model);'
assert s.count(old) == 1, "Upstream ZWO inventory index handling changed"
s = s.replace(old, r'printf("%s\t%d\t%s\n", camera_type, camera_number, model);', 1)
# Follow the HA config directory symlink only, never nested symlinks.
# Otherwise get_links misses valid pairs and tries to relink them at each start.
old = 'find "${DIRNAME}" -inum "${INODE}" "!" -path "${x}${FILE}"'
assert s.count(old) == 1, "Upstream native hardlink lookup changed"
s = s.replace(old, 'find -H "${DIRNAME}" -maxdepth 1 -inum "${INODE}" "!" -path "${x}${FILE}"', 1)
old_start = 'sudo systemctl start allsky 2> /dev/null'
old_stop = 'sudo systemctl stop allsky 2> /dev/null'
assert s.count(old_start) == 1 and s.count(old_stop) == 1
s = s.replace(old_start, 'echo "HAOS: restart the app explicitly" >&2; return 1')
s = s.replace(old_stop, 'touch /run/ha-allsky/stop-request')
p.write_text(s)

# USB-only core must not initialize GPIO/I2C merely by importing shared helpers.
# getGPIOPin already imports board locally. Move the other imports into create_device.
p = root / "scripts/modules/allsky_shared.py"
s = p.read_text()
old = "import board\nimport busio\n"
assert s.count(old) == 1, "Upstream shared hardware imports changed"
s = s.replace(old, "", 1)
old = "    # Define SCL/SDA pins for each bus\n    I2C_BUS_PINS = {"
assert s.count(old) == 1, "Upstream I2C constructor changed"
s = s.replace(old, "    # Optional hardware: load Blinka only when an I2C device is requested.\n    try:\n        import board\n        import busio\n    except (ImportError, NotImplementedError, RuntimeError, OSError) as exc:\n        raise RuntimeError('I2C hardware is unavailable in this container') from exc\n\n" + old, 1)
compile(s, str(p), "exec")
p.write_text(s)

# Both PHP-FPM and acquisition run under the same unprivileged user in this image.
# Publish that identity even in scripts that only source variables.sh, not the installer helper.
p = root / "variables.sh"
s = p.read_text()
old = '\tALLSKY_VARIABLE_SET="true"'
assert s.count(old) == 1, "Upstream variables initialization changed"
s = s.replace(old, '\tALLSKY_OWNER="allsky"\n\tALLSKY_GROUP="allsky"\n\tALLSKY_WEBSERVER_OWNER="allsky"\n\tALLSKY_WEBSERVER_GROUP="allsky"\n' + old, 1)
old = 'ALLSKY_WEBSITE="${ALLSKY_WEBUI}/allsky"'
assert s.count(old) == 1, "Upstream Local Website directory changed"
s = s.replace(old, 'ALLSKY_WEBSITE="/data/ha-allsky-runtime/website"', 1)
p.write_text(s)
p = root / "scripts/installUpgradeFunctions.sh"
s = p.read_text()
old = 'export ALLSKY_WEBSERVER_OWNER="www-data"'
assert s.count(old) == 1, "Upstream web owner declaration changed"
s = s.replace(old, 'export ALLSKY_WEBSERVER_OWNER="allsky"', 1)
old = '\t\t\tsudo chown "${ALLSKY_OWNER}":"${ALLSKY_WEBSERVER_GROUP}" "${ALLSKY_WEBSITE_CONFIGURATION_FILE}"\n\t\t\tsudo chmod 664 "${ALLSKY_WEBSITE_CONFIGURATION_FILE}"'
assert s.count(old) == 1, "Upstream Local Website configuration permissions changed"
s = s.replace(old, '\t\t\tchmod 664 "${ALLSKY_WEBSITE_CONFIGURATION_FILE}"', 1)
p.write_text(s)

# Preserve the original Remote Website installer. Its local code tree contains
# managed source symlinks, so reverse mirror must send their file contents.
p = root / "remoteWebsiteInstall.sh"
s = p.read_text()
old = 'sudo chgrp "${WEBSERVER_GROUP}" "${ALLSKY_REMOTE_WEBSITE_CONFIGURATION_FILE}"'
assert s.count(old) == 1, "Upstream remote Website downloaded configuration permissions changed"
s = s.replace(old, 'chgrp allsky "${ALLSKY_REMOTE_WEBSITE_CONFIGURATION_FILE}"', 1)
old = '\t\t\tsudo chown "${ALLSKY_OWNER}":"${ALLSKY_WEBSERVER_GROUP}" "${DEST_FILE}"\t\n\t\t\tsudo chmod 664 "${DEST_FILE}"'
assert s.count(old) == 1, "Upstream remote Website configuration permissions changed"
s = s.replace(old, '\t\t\tchmod 664 "${DEST_FILE}"', 1)
old = 'mirror --reverse --no-perms --verbose --overwrite --ignore-time --transfer-all'
assert s.count(old) == 1, "Upstream remote Website mirror command changed"
s = s.replace(old, 'mirror --reverse --dereference --no-perms --verbose --overwrite --ignore-time --transfer-all', 1)
p.write_text(s)

# Upstream uses the container hostname for HA Discovery and the broker username
# as client ID. An app reinstall/upgrade can change the former and shared broker
# credentials can collide. Only override the HA-managed instance's identity.
p = Path("/opt/allsky/modules/allsky_publishdata.py")
s = p.read_text()
old = "return os.uname().nodename"
assert s.count(old) == 1, "Upstream Publish Data device identity changed"
s = s.replace(old, "return self.get_param('haDeviceId', '', str, True) or os.uname().nodename", 1)
old = "client_id=connection['username']"
assert s.count(old) == 1, "Upstream Publish Data client identity changed"
s = s.replace(old, "client_id=self.get_param('haDeviceId', '', str, True) or connection['username']", 1)
compile(s, str(p), "exec")
p.write_text(s)

# Native installer runs only as the existing unprivileged container camera user.
p = root / "scripts/makeChanges.sh"
s = p.read_text()
old = 'sudo chgrp "${WEBSERVER_GROUP}" "${ALLSKY_SETTINGS_FILE}"'
assert s.count(old) == 1, "Upstream camera settings permission command changed"
p.write_text(s.replace(old, 'chgrp allsky "${ALLSKY_SETTINGS_FILE}"', 1))

# Keep upstream's session and CSRF mechanism active under authenticated HA Ingress.
# Other users of the original PHP functions are unaffected.
p = root / "html/includes/functions.php"
s = p.read_text()
old = "$useLogin = toBool(getVariableOrDefault($settings_array, 'uselogin', \"true\"));"
assert s.count(old) == 1, "Upstream login initialization changed"
s = s.replace(old, old + "\n\tif (defined('HA_ALLSKY_NATIVE_INGRESS')) $useLogin = true;", 1)
p.write_text(s)


# Original variable picker uses the same Python environment as native acquisition.
# Both native UI and capture run as allsky, so the upstream sudo chown is unnecessary.
p = root / "html/includes/utilbase.php"
s = p.read_text()
old = "'/usr/bin/python3',\n            ALLSKY_HOME . '/scripts/modules/allskyvariables/allskyvariables.py',"
assert s.count(old) == 1, "Upstream native variable picker changed"
s = s.replace(old, "ALLSKY_HOME . '/venv/bin/python3',\n            ALLSKY_HOME . '/scripts/modules/allskyvariables/allskyvariables.py',", 1)
old = """        $user = get_current_user();
        return $this->runProcess([
            '/usr/bin/sudo',
            '/usr/bin/chown',
            '--',
            $user,
            $filename,
        ]);"""
assert s.count(old) == 1, "Upstream module ownership helper changed"
s = s.replace(old, """        $ok = is_file($filename) && !is_link($filename) && is_writable($filename);
        return ['error' => !$ok, 'message' => $ok ? '' : 'File is not writable by the Allsky container user', 'code' => $ok ? 0 : 1];""", 1)
p.write_text(s)

# Use the same persisted HA identity for native-configured and legacy-managed
# Publish Data flows, without adding UI fields or modifying the discovery algorithm.
p = Path("/opt/allsky/modules/allsky_publishdata.py")
s = p.read_text()
old = "return self.get_param('haDeviceId', '', str, True) or os.uname().nodename"
assert s.count(old) == 1
s = s.replace(old, """identity = self.get_param('haDeviceId', '', str, True)
		if identity:
			return identity
		try:
			with open('/data/ha-allsky-runtime/mqtt-device-id.json') as f:
				identity = json.load(f)
			if isinstance(identity, str) and re.fullmatch(r'ha-[0-9a-f]{32}', identity):
				return identity
		except (OSError, ValueError):
			pass
		return os.uname().nodename""", 1)
old = "client_id=self.get_param('haDeviceId', '', str, True) or connection['username']"
assert s.count(old) == 1
s = s.replace(old, "client_id=self._get_device_name()", 1)
compile(s, str(p), "exec")
p.write_text(s)


# Original settings writer and validators run as the existing Allsky user.
# Camera selection and service management use the container's camera worker.
p = root / "html/includes/allskySettings.php"
s = p.read_text()
old = '"sudo --user=" . ALLSKY_OWNER . " "'
assert s.count(old) == 2, "Upstream settings command prefix changed"
s = s.replace(old, '""')

# Let the upstream form perform CSRF and mixed-change validation first.
# The camera worker serializes SDK access and runs native provisioning; it
# reports the result and honors the same form's restart checkbox.
old = "if ( $ok && ($changesMade || $fromConfiguration) ) {"
assert s.count(old) == 1, "Upstream settings save boundary changed"
s = s.replace(old, """if ($cameraChanged && defined('HA_ALLSKY_NATIVE_INGRESS')) {
				// A review flag from the old camera must not save into its
				// profile before the worker validates the new camera.
				$fromConfiguration = false;
			}
			""" + old, 1)
old = """					if ($msg !== "")
						$status->addMessage($msg, 'info');
				}
			}

			if ($ok) {"""
assert s.count(old) == 1, "Upstream camera status reporting changed"
s = s.replace(old, old.replace('if ($msg !== "")',
    "if ($msg !== \"\" && !defined('HA_ALLSKY_NATIVE_INGRESS'))"), 1)
old = """				} else if ($changes !== "") {
					$moreArgs = "";"""
assert s.count(old) == 1, "Upstream camera change dispatch changed"
s = s.replace(old, """				} else if ($cameraChanged && defined('HA_ALLSKY_NATIVE_INGRESS')) {
					$model = $newCameraModel !== '' ? $newCameraModel : ($settings_array['cameramodel'] ?? '');
					$ok = ha_native_camera_change($refreshingCameraType, $model, (string)$newCameraNumber,
						getVariableOrDefault($_POST, 'restart', '') !== '');
					$options_array = readOptionsFile();
					$settings_array = readSettingsFile();
					$lastChanged = $settings_array[$lastChangedName] ?? '';
					$needsConfiguration = ($lastChanged === '');
					$restartRequired = $stopRequired = $reReadSettings = false;
					$msg = '';
""" + old, 1)

for old, action in [("sudo /bin/systemctl reload-or-restart allsky.service", "restart"),
                    ("sudo /bin/systemctl stop allsky.service", "stop")]:
    assert s.count(old) == 1, "Upstream settings service command changed"
    s = s.replace(old, "/usr/bin/python3 /opt/ha-web/native_service.py " + action)
# Reuse the renderer's existing read-only branch for its interactive WebUI asset.
# The original standalone Website view has neither WebUI asset helpers nor jQuery.
old = "\techo addAsset('js/settings.js');"
assert s.count(old) == 1, "Upstream settings page asset changed"
s = s.replace(old, "\tif (! $formReadonly) {\n\t\techo addAsset('js/settings.js');\n\t}", 1)
p.write_text(s)

p = root / "html/includes/uiutil.php"
s = p.read_text()
old = "['sudo', '-n', '/bin/systemctl', $action, 'allsky']"
assert s.count(old) == 1, "Upstream UI service command changed"
s = s.replace(old, "['/usr/bin/python3', '/opt/ha-web/native_service.py', $action === 'start' ? 'restart' : $action]")
p.write_text(s)


# The pinned original Clear messages form predates its CSRF-protected handlers.
# Preserve upstream's file-time check and display; in HA Ingress only, use the
# already-authenticated session, unprivileged fixed-path deletion and local return.
p = root / "html/index.php"
s = p.read_text()
old = "\tif (isset($_POST['clear'])) {\n\t\t$t = @filemtime(ALLSKY_MESSAGES);"
assert s.count(old) == 1, "Upstream clear-message handler changed"
s = s.replace(old, "\tif (isset($_POST['clear'])) {\n\t\tif (defined('HA_ALLSKY_NATIVE_INGRESS') && ! CSRFValidate()) ha_native_reject(403);\n\t\t$t = @filemtime(ALLSKY_MESSAGES);", 1)
old = '\t\t\t\t$cmd = "sudo rm -f " . ALLSKY_MESSAGES;\n\t\t\t\texec($cmd, $result, $retcode);'
assert s.count(old) == 1, "Upstream clear-message command changed"
s = s.replace(old, """				if (defined('HA_ALLSKY_NATIVE_INGRESS')) {
					$cmd = 'clear Allsky system messages';
					$retcode = (!is_link(ALLSKY_MESSAGES) &&
						(@unlink(ALLSKY_MESSAGES) || !file_exists(ALLSKY_MESSAGES))) ? 0 : 1;
					$result = ['Unable to remove the Allsky messages file'];
				} else {
					$cmd = "sudo rm -f " . ALLSKY_MESSAGES;
					exec($cmd, $result, $retcode);
				}""", 1)
old = "\t\t$redirect = $_SERVER['HTTP_REFERER'] ?? '/';"
assert s.count(old) == 1, "Upstream clear-message redirect changed"
s = s.replace(old, """		$redirect = defined('HA_ALLSKY_NATIVE_INGRESS')
			? $_SERVER['PHP_SELF'] . '?page=' . rawurlencode($_POST['page'])
				. ($_POST['page'] === 'helper' ? '&helper=' . rawurlencode($_POST['helper']) : '')
			: ($_SERVER['HTTP_REFERER'] ?? '/');""", 1)
old = '\t\t\t\t\t\techo "<input type=\'hidden\' name=\'filetime\' value=\'$t\'>";'
assert s.count(old) == 1, "Upstream clear-message form changed"
s = s.replace(old, old + """
						if (defined('HA_ALLSKY_NATIVE_INGRESS')) {
							if ($p === 'helper') {
								echo '<input type="hidden" name="helper" value="' .
									htmlspecialchars($_GET['helper'], ENT_QUOTES) . '">';
							}
							echo '<input type="hidden" name="csrf_token" value="' .
								htmlspecialchars($_SESSION['csrf_token'], ENT_QUOTES) . '">';
						}""", 1)
p.write_text(s)

# Support archives belong in private, persisted app data. The upstream generator
# invokes privileged Raspberry Pi diagnostics and is not shipped in this image.
p = root / "variables.sh"
s = p.read_text()
old = 'ALLSKY_SUPPORT_DIR="${ALLSKY_WEBUI}/support"'
assert s.count(old) == 1, "Upstream support location changed"
p.write_text(s.replace(old, 'ALLSKY_SUPPORT_DIR="/data/ha-allsky-runtime/support"'))

p = root / "html/includes/support.php"
s = p.read_text()
start = s.index("if (! is_dir(ALLSKY_SUPPORT_DIR)) {")
end = s.index("  global $pageHeaderTitle", start)
assert s[start:end].count("sudo mkdir") == 1, "Upstream support bootstrap changed"
s = s[:start] + s[end:]
old = '<button type="button" class="btn btn-danger" id="as-support-generate">Generate</button>'
assert s.count(old) == 1, "Upstream support controls changed"
s = s.replace(old, '<button type="button" class="btn btn-danger" disabled>Generate</button>')
old = '<table id="as-support-files"'
assert s.count(old) == 1
s = s.replace(old, '<p class="alert alert-info">For Home Assistant app diagnostics, open Settings &rarr; Apps &rarr; Allsky runtime preview &rarr; Log. '
              'Generating a Raspberry Pi support archive requires a standalone Allsky installation.</p>\n\t\t\t\t' + old)
p.write_text(s)

p = root / "html/js/allsky-support/allsky-support.js"
s = p.read_text()
old = 'href="/docs/allsky_guide/using/support.html#supportErrors"'
assert s.count(old) == 1, "Upstream support troubleshooting link changed"
p.write_text(s.replace(old, 'href="docs/allsky_guide/using/support.html#if-the-automatic-process-does-not-work"'))

p = root / "html/includes/supportutils.php"
s = p.read_text()
old = "        $this->issueDir = ALLSKY_SUPPORT_DIR;"
assert s.count(old) == 1
s = s.replace(old, old + """
        if (realpath($this->issueDir) !== '/data/ha-allsky-runtime/support') {
            $this->send404("Support directory is unavailable.");
        }
        if (in_array($_GET['request'] ?? '', ['ChangeGithubId', 'DeleteLog'], true)) {
            // Serialize archive changes from different admin sessions.
            $this->archiveLock = fopen($this->issueDir, 'r');
            if (!$this->archiveLock || !flock($this->archiveLock, LOCK_EX)) {
                $this->send500("Cannot lock support archives.");
            }
        }""")
old = '    private string $issueDir;'
s = s.replace(old, old + '\n    private $archiveLock;')
old = '        $name = basename($name);'
assert s.count(old) == 1
s = s.replace(old, """        if (!preg_match('~^support-[a-zA-Z0-9_]+-(?:type|discussion|issue)-(?:none|[0-9]+)-[0-9]{14}[.]zip$~D', $name)
            || is_link($this->issueDir . '/' . $name)) return null;
""" + old)
old = "            if (!is_file($full)) continue;"
assert s.count(old) == 1
s = s.replace(old, '            if ($this->safePathFromBasename($file) === null || !is_file($full)) continue;')
old = '        if (rename($path, $newPath) === false) {'
assert s.count(old) == 1
s = s.replace(old, """        if ($newPath !== $path && file_exists($newPath)) {
            $this->sendHTTPResponse("An archive with this name already exists.", 409);
        }
""" + old)
old = "if (!preg_match('/^[a-zA-Z0-9_-]+$/', $repo)) {"
assert s.count(old) == 1
p.write_text(s.replace(old, "if (!in_array($repo, ['AS','ASM'], true)) {"))

# Two formulas in the bundled lens guide use the CDN-only MathJax renderer.
# Preserve the original expressions as readable HTML in the offline copy.
p = root / "html/docs/allsky_guide/hardware/lens.html"
s = p.read_text()
for tex, html in [
    (r"(sensor\_width \times sensor\_width) + (sensor\_height \times sensor\_height)",
     "(<var>sensor_width</var> × <var>sensor_width</var>) + (<var>sensor_height</var> × <var>sensor_height</var>)"),
    (r"(6.3\,\text{mm} \times 6.3\,\text{mm}) + (4.7\,\text{mm} \times 4.7\,\text{mm}) = 7.86\,\text{mm}",
     "(6.3&thinsp;mm × 6.3&thinsp;mm) + (4.7&thinsp;mm × 4.7&thinsp;mm) = 7.86&thinsp;mm"),
]:
    old = '<div class="arithmatex">\\[\n' + tex + '\n\\]</div>'
    assert s.count(old) == 1, "Upstream lens formula changed"
    s = s.replace(old, '<div class="arithmatex">' + html + '</div>')
p.write_text(s)

# Preserve the six original helper pages and restrict command execution to the
# three fixed reports the add-on can run as its existing Allsky account.
p = root / "html/includes/helperutils.php"
s = p.read_text()
anchor = "return $this->buildAllskyConfigCommand($commandArgs);"
assert s.count(anchor) == 1, "Upstream helper command builder changed"
s = s.replace(anchor, """if ($helperId === 'timelapse_settings' && ($commandArgs[0] ?? '') === 'compare_timelapse') {
			// The pinned allsky-config requires the plural spelling.
			$commandArgs[0] = 'compare_timelapses';
		}
		""" + anchor, 1)
anchor = "\t\t$descriptors = ["
assert s.count(anchor) == 1, "Upstream helper process launcher changed"
s = s.replace(anchor, """		if (defined('HA_ALLSKY_NATIVE_INGRESS')) {
			// helpers.json is persistent and editable. Never execute its command.
			// Match the exact stock argv before selecting a fixed image-owned script.
			$args = match (array_slice($argv, 3)) {
				['check_allsky', '--fromWebUI'] => ['checkAllsky.sh', '--fromWebUI'],
				['bad_images_info', '--html'] => ['utilities/badImagesInfo.sh', '--html'],
				['get_startrails_info'] => ['utilities/getStartrailsInfo.sh'],
				default => null,
			};
			if ($args === null) ha_native_reject(405);
			$args[0] = ALLSKY_SCRIPTS . '/' . $args[0];
			$argv = array_merge(['/usr/bin/timeout', '--kill-after=2s', '20s',
				'/usr/bin/env', 'ALLSKY_HOME=' . ALLSKY_HOME,
				'PATH=' . ALLSKY_HOME . '/venv/bin:/usr/local/bin:/usr/bin:/bin',
				'/bin/bash'], $args);
		}
""" + anchor, 1)
anchor = "return '/images/' . implode('/', $parts);"
assert s.count(anchor) == 1, "Upstream helper picker URLs changed"
s = s.replace(anchor, """$base = defined('HA_ALLSKY_NATIVE_INGRESS') ? rtrim($_SERVER['HTTP_X_INGRESS_PATH'], '/') . '/native' : '';
		return $base . '/images/' . implode('/', $parts);""")
p.write_text(s)

p = root / "html/includes/helper.php"
s = p.read_text()
anchor = "\t\t$warning = (string) ($submit['warningHtml'] ?? '');"
assert s.count(anchor) == 1, "Upstream helper buttons changed"
s = s.replace(anchor, anchor + """
		$guide = defined('HA_ALLSKY_NATIVE_INGRESS') ? match ($this->helperId) {
			'startrails_settings' => 'startrails',
			'stretch_settings' => 'image_stretch',
			'timelapse_settings' => 'timelapse',
			'constellation_overlay' => 'constellation_overlay',
			default => null,
		} : null;
		$notice = '';
		if ($guide !== null) {
			$reason = $guide === 'constellation_overlay'
				? 'Generating the calibration images and updating an Allsky Website are unavailable from this Home Assistant app.'
				: 'Generating comparison files needs the standalone Allsky helper, which manages its own output directory.';
			$notice = "<p class='alert alert-info'>" . $reason
				. " <a href='docs/allsky_guide/howtos/helper_tools/" . $guide . ".html'>Allsky helper guide</a></p>";
		}""", 1)
anchor = """			. '<span class="helper-submit-primary"><input ' . $this->attrs([
				'type' => 'submit',
				'class' => 'btn btn-primary js-helper-run',"""
assert s.count(anchor) == 1, "Upstream helper submit markup changed"
s = s.replace(anchor, """			. $notice
			. '<span class="helper-submit-primary"><input ' . ($guide === null ? '' : 'disabled ')
			. $this->attrs([
				'type' => $guide === null ? 'submit' : 'button',
				'class' => $guide === null ? 'btn btn-primary js-helper-run' : 'btn btn-primary',""", 1)
anchor = "'data-images-url' => '/images',"
assert s.count(anchor) == 1
s = s.replace(anchor, """'data-images-url' => defined('HA_ALLSKY_NATIVE_INGRESS') ? rtrim($_SERVER['HTTP_X_INGRESS_PATH'], '/') . '/native/images' : '/images',""", 1)
p.write_text(s)

p = root / "html/js/helpers_tool.js"
s = p.read_text()
anchor = "            this.run();\n        });"
assert s.count(anchor) == 1
p.write_text(s.replace(anchor, "            if (this.runButtonElement.length) this.run();\n        });", 1))

p = root / "html/js/jquery-allskydirectorybrowser/jquery-allskydirectorybrowser.js"
s = p.read_text()
anchor = 'endpoint: "/includes/uiutil.php?request=DirectoryBrowserList"'
assert s.count(anchor) == 1
p.write_text(s.replace(anchor, 'endpoint: "includes/uiutil.php?request=DirectoryBrowserList"', 1))

# Native helper definitions, including saved copies, link to two older heading IDs.
# Keep the current headings and add the original fragment targets at the same place.
for filename, section, old_id in [
    ("howtos/startrails.html", "startrails-settings", "brightnessthreshold"),
    ("settings/allsky.html", "Timelapse-settings", "dailytimelapse"),
]:
    p = root / "html/docs/allsky_guide" / filename
    s = p.read_text()
    heading = f'<h2 id="{section}">'
    assert s.count(heading) == 1 and f'id="{old_id}"' not in s, "Upstream helper heading changed"
    p.write_text(s.replace(heading, heading + f'<span id="{old_id}"></span>', 1))

# Keep upstream menu labels and headers. Host management belongs to Home Assistant OS.
# HA links use target=_top without the upstream "external" flag, which forces _blank.
p = root / "html/index.php"
s = p.read_text()
old = "\t$pageHelp = getPageHelp($p);\n\n\tswitch ($p) {"
assert s.count(old) == 1, "Upstream native page dispatch changed"
s = s.replace(old, "\t$pageHelp = getPageHelp($p);\n"
              "\tif (defined('HA_ALLSKY_NATIVE_INGRESS') && ha_native_host_page($p)) return;\n\n"
              "\tswitch ($p) {", 1)
old = "\tif ($jsHandler === null) {\n\t\techo \"<li>\";"
assert s.count(old) == 1, "Upstream native sidebar renderer changed"
s = s.replace(old, """    if (defined('HA_ALLSKY_NATIVE_INGRESS') &&
        ($p === 'auth_conf' || in_array($p, HA_NATIVE_NETWORK_PAGES, true))) {
        echo "<li class='disabled'><span id='$p' class='dropdown-header' role='link' aria-disabled='true'"
            . " title='Managed by Home Assistant'><i class='$icon'></i> $title (Home Assistant)</span></li>";
        if ($p === 'auth_conf') {
            echo "<li><a href='/profile' target='_top'>Home Assistant profile</a></li>";
        }
        return;
    }
""" + old, 1)
old = "insertMenuItem('wifi', \"\", \"dropdown\");"
assert s.count(old) == 1, "Upstream native Networking submenu changed"
s = s.replace(old, old + """
                                    if (defined('HA_ALLSKY_NATIVE_INGRESS')) {
                                        echo "<li><a href='/config/network' target='_top'>Home Assistant network settings</a></li>";
                                    }""", 1)
# HA owns authentication; keep the native Logout label without a submit action.
old = '''\t\t\t\t\t\t\t\t\t<form class="sidebar-logout-form" method="post" action="index.php?page=logout">
\t\t\t\t\t\t\t\t\t\t<input type="hidden" name="csrf_token" value="<?= htmlspecialchars($csrf_token, ENT_QUOTES) ?>">
\t\t\t\t\t\t\t\t\t\t<button id="logout" class="sidebar-logout-button" type="submit">
\t\t\t\t\t\t\t\t\t\t\t<i class="fa fa-right-from-bracket fa-fw"></i>
\t\t\t\t\t\t\t\t\t\t\t<span class="menu-text"> Logout</span>
\t\t\t\t\t\t\t\t\t\t</button>
\t\t\t\t\t\t\t\t\t</form>'''
assert s.count(old) == 1, "Upstream native Logout form changed"
s = s.replace(old, '''\t\t\t\t\t\t\t\t\t<?php if (defined('HA_ALLSKY_NATIVE_INGRESS')) { ?>
\t\t\t\t\t\t\t\t\t\t<button id="logout" class="sidebar-logout-button" type="button" disabled aria-disabled="true" tabindex="-1" title="Authentication is managed by Home Assistant" style="cursor: not-allowed; opacity: .55;">
\t\t\t\t\t\t\t\t\t\t\t<i class="fa fa-right-from-bracket fa-fw"></i>
\t\t\t\t\t\t\t\t\t\t\t<span class="menu-text"> Logout (Home Assistant)</span>
\t\t\t\t\t\t\t\t\t\t</button>
\t\t\t\t\t\t\t\t\t<?php } else { ?>
''' + old + '''
\t\t\t\t\t\t\t\t\t<?php } ?>''', 1)
p.write_text(s)

# The native Allsky version check is informational in a Home Assistant app.
# Keep the upstream version/availability styling, but make the supported
# upgrade route explicit on every native WebUI page.  Never launch install.sh.
p = root / "html/index.php"
s = p.read_text()
old = '\treturn "<span $more>" . ALLSKY_VERSION . "</span>";'
assert s.count(old) == 1, "Upstream native version renderer changed"
s = s.replace(old, """\tif (defined('HA_ALLSKY_NATIVE_INGRESS')) {
        return "<span $more>" . ALLSKY_VERSION . "</span>"
            . '<span class="ha-allsky-app-update-guidance" '
            . 'title="The bundled Allsky version is pinned to the Home Assistant app image. A newer upstream release cannot be installed from this WebUI. Back up and update the app in Home Assistant Settings - Apps when a tested app release is available." '
            . 'style="font-size:0.72em;opacity:.85;margin-left:6px;white-space:nowrap;">'
            . 'Updates via HA Apps only</span>';
    }
""" + old, 1)
p.write_text(s)

# Keep the common native status bar, while skipping the standalone host probes
# that target elements in the upstream System diagnostics page.
p = root / "html/js/allsky.js"
s = p.read_text()
old = "this.#initTimers(this.#allskyPage);"
assert s.count(old) == 1, "Upstream native System polling changed"
p.write_text(s.replace(old, "if (!document.getElementById('ha-native-host-panel')) " + old, 1))

# Publish the same fully processed frame that the original Allsky website consumes.
# Preserve the upstream move outcome, capture flow and failure reporting.
p = root / "scripts/saveImage.sh"
s = p.read_text()
old = 'mv "${CURRENT_IMAGE}" "${WEBSITE_FILE}" || echo "ERROR: ${ME} Unable to rename current image to final name." >&2'
assert s.count(old) == 1, "Upstream final native image publication changed"
p.write_text(s.replace(old, '''if mv "${CURRENT_IMAGE}" "${WEBSITE_FILE}"; then
    if [[ ${CAMERA_TYPE} == RPi && ${HA_ALLSKY_CAPTURE_ID:-} =~ ^[0-9a-f]{32}$ ]]; then
        printf '%s\\n' "${HA_ALLSKY_CAPTURE_ID}" > /run/ha-allsky/csi-frame.ready
    fi
    if [[ -f /run/ha-allsky/dashboard-snapshot.enabled ]]; then
        /usr/bin/timeout --kill-after=1s 4s /usr/bin/python3 /opt/ha-web/dashboard_snapshot.py "${WEBSITE_FILE}" || :
    fi
else
    echo "ERROR: ${ME} Unable to rename current image to final name." >&2
fi''', 1))

# Focus mode has an independent upstream early-return publication path.
# Preserve the original move exit status; only a successfully published focus
# frame may satisfy CSI readiness. Do not call ordinary postprocessing in focus.
s = p.read_text()
old = '\tmv "${CURRENT_IMAGE}" "${WEBSITE_FILE}"\n\texit $?'
assert s.count(old) == 1, "Upstream focus frame publication changed"
p.write_text(s.replace(old, '''\tif mv "${CURRENT_IMAGE}" "${WEBSITE_FILE}"; then
\t\tif [[ ${CAMERA_TYPE} == RPi && ${HA_ALLSKY_CAPTURE_ID:-} =~ ^[0-9a-f]{32}$ ]]; then
\t\t\tprintf '%s\\n' "${HA_ALLSKY_CAPTURE_ID}" > /run/ha-allsky/csi-frame.ready
\t\tfi
\t\texit 0
\telse
\t\texit $?
\tfi''', 1))

# Dark-frame capture exits before ordinary image publication. The original
# helper returns only after a saved/averaged dark and exits on a failed move.
s = p.read_text()
old = '\tsource "${ALLSKY_SCRIPTS}/darkCapture.sh"\n\texit 0'
assert s.count(old) == 1, "Upstream native dark-frame completion changed"
p.write_text(s.replace(old, '''\tsource "${ALLSKY_SCRIPTS}/darkCapture.sh"
\tif [[ ${CAMERA_TYPE} == RPi && ${HA_ALLSKY_CAPTURE_ID:-} =~ ^[0-9a-f]{32}$ ]]; then
\t\tprintf '%s\\n' "${HA_ALLSKY_CAPTURE_ID}" > /run/ha-allsky/csi-frame.ready
\tfi
\texit 0''', 1))

# Adapt the original Settings > Editor to the stock files persisted by HA.
# The core UI, CodeMirror/Jedison, schema and the authenticated AJAX routes are upstream.
import json
p = root / "config_repo/monitorable_logs.json.repo"
logs = json.loads(p.read_text())
assert {entry["id"] for entry in logs["logs"]} == {
    "lighttpd", "allsky", "allsky1", "allskyperiodic", "allskyserver"
}, "Upstream default monitorable logs changed"
logs["logs"] = [entry for entry in logs["logs"] if entry["id"] not in ("allsky1", "allskyserver")]
next(entry for entry in logs["logs"] if entry["id"] == "lighttpd")["location"] = "/run/ha-allsky/lighttpd.log"
logs["logs"].append({"id": "phpfpm", "description": "PHP-FPM Log",
                     "location": "/run/ha-allsky/php-fpm.log", "default": False})
p.write_text(json.dumps(logs, indent=2) + "\n")

p = root / "html/includes/uiutil.php"
s = p.read_text()
old = "$configFile = self::getEditorFilesConfigPath();"
assert s.count(old) == 1, "Upstream editor registry changed"
s = s.replace(old, """$configFile = defined('HA_ALLSKY_NATIVE_INGRESS')
            ? '/opt/upstream/config_repo/editor_files.json.repo'
            : self::getEditorFilesConfigPath();""", 1)
old = "$files = [];\n\t        foreach ($config as $key => $definition)"
assert s.count(old) == 1, "Upstream editor file selection changed"
s = s.replace(old, """if (defined('HA_ALLSKY_NATIVE_INGRESS')) {
                $paths = [
                    'local' => '/data/ha-allsky-runtime/website/configuration.json',
                    'remote' => '/data/ha-allsky-runtime/config/remote_configuration.json',
                    'monitorable_logs' => '/data/ha-allsky-runtime/config/myFiles/monitorable_logs.json',
                ];
                $config = array_intersect_key($config, $paths);
                foreach ($paths as $key => $path) $config[$key]['path'] = $path;
            }
            """ + old, 1)
old = "$home = realpath((string)ALLSKY_HOME);"
assert s.count(old) == 1, "Upstream editor directory boundary changed"
s = s.replace(old, """$home = defined('HA_ALLSKY_NATIVE_INGRESS')
                ? '/data/ha-allsky-runtime'
                : realpath((string)ALLSKY_HOME);
            if (defined('HA_ALLSKY_NATIVE_INGRESS') && (@lstat($realPath)['nlink'] ?? 0) !== 1) {
                $file['error'] = 'Linked files cannot be edited.';
                return $file;
            }""", 1)
old = "$configDir = realpath((string)ALLSKY_CONFIG);"
assert s.count(old) == 1, "Upstream editor schema directory changed"
s = s.replace(old, """$configDir = defined('HA_ALLSKY_NATIVE_INGRESS')
                ? '/opt/upstream/config_repo' : realpath((string)ALLSKY_CONFIG);""", 1)
old = "$written = @file_put_contents($file['path'], $contents, LOCK_EX);"
assert s.count(old) == 1, "Upstream editor save changed"
s = s.replace(old, """if (defined('HA_ALLSKY_NATIVE_INGRESS') && $key === 'monitorable_logs') {
                $data = json_decode($contents, true);
                $defaults = json_decode(file_get_contents('/opt/upstream/config_repo/monitorable_logs.json.repo'), true);
                $locations = array_column($defaults['logs'], 'location');
                if (!is_array($data['logs'] ?? null) || !array_is_list($data['logs'])) {
                    throw new RuntimeException('Expected a list of logs.');
                }
                foreach ($data['logs'] as $log) {
                    if (!in_array($log['location'] ?? null, $locations, true)) {
                        throw new RuntimeException('Select an add-on log: ' . implode(', ', $locations));
                    }
                }
                $directory = dirname($file['path']);
                $tmp = tempnam($directory, '.monitorable_logs.');
                if ($tmp === false) throw new RuntimeException('Unable to create the editor save file.');
                try {
                    if (dirname($tmp) !== $directory
                        || file_put_contents($tmp, $contents) !== strlen($contents)
                        || !rename($tmp, $file['path'])) {
                        throw new RuntimeException('Unable to save the local log list.');
                    }
                } finally {
                    if (is_file($tmp)) unlink($tmp);
                }
                $written = strlen($contents);
            } else {
                """ + old + """
            }""", 1)
old = """$cmd = 'sudo -u ' . escapeshellarg(ALLSKY_OWNER)
	            . ' ' . escapeshellarg(ALLSKY_SCRIPTS . '/upload.sh')"""
assert s.count(old) == 1, "Upstream remote Website editor upload changed"
s = s.replace(old, """$cmd = (defined('HA_ALLSKY_NATIVE_INGRESS') ? '' : 'sudo -u ' . escapeshellarg(ALLSKY_OWNER) . ' ')
	            . escapeshellarg(ALLSKY_SCRIPTS . '/upload.sh')""", 1)
p.write_text(s)

# Keep the original read-only settings renderer while preventing PHP includes
# from persistent Website data. The original postData copies remain available
# for native Remote Website publication.
p = root / "html/allsky/functions.php"
s = p.read_text()
old = '\tob_implicit_flush(true);\n\tfor ($i = 0; $i < ob_get_level(); $i++)'
assert s.count(old) == 1, "Upstream Website gallery streaming changed"
p.write_text(s.replace(old, '\tob_implicit_flush(true);\n\tif (defined(\'HA_ALLSKY_NATIVE_INGRESS\')) return;\n\tfor ($i = 0; $i < ob_get_level(); $i++)', 1))

p = root / "html/allsky/viewSettings.php"
s = p.read_text()
old = '$settingsScript = "$vSDir/allskySettings.php";'
assert s.count(old) == 1, "Upstream Website settings renderer changed"
p.write_text(s.replace(old, """$settingsScript = defined('HA_ALLSKY_NATIVE_INGRESS')
        ? '/opt/upstream/html/includes/allskySettings.php' : "$vSDir/allskySettings.php";""", 1))

p = root / "html/allsky/index.php"
s = p.read_text()
old = '$footer = "myFiles/footer.php";'
assert s.count(old) == 1, "Upstream Website footer changed"
s = s.replace(old, """$footer = defined('HA_ALLSKY_NATIVE_INGRESS')
        ? '/opt/upstream/html/allsky/myFiles/footer.php' : "myFiles/footer.php";""", 1)
old = 'include_once("myFiles/analyticsTracking.js");'
assert s.count(old) == 1, "Upstream Website analytics include changed"
s = s.replace(old, """if (defined('HA_ALLSKY_NATIVE_INGRESS')) {
            readfile("myFiles/analyticsTracking.js");
        } else {
            include_once("myFiles/analyticsTracking.js");
        }""", 1)
p.write_text(s)
