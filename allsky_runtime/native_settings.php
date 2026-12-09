<?php
// Render original Allsky settings in its existing read-only mode.
// Do not expose the native admin controller, shell actions or env.json.
header('Cache-Control: no-store');
if ($_SERVER['REQUEST_METHOD'] !== 'GET') {
    header('Allow: GET');
    http_response_code(405);
    exit('Read-only native settings');
}
if (!is_file('/opt/runtime/allsky/config/settings.json') ||
    !is_file('/opt/runtime/allsky/config/options.json')) {
    http_response_code(409);
    exit('Allsky camera is not configured.');
}
chdir('/opt/upstream/html');
require 'includes/functions.php';
require 'includes/status_messages.php';
$status = new StatusMessages();
$lastChangedName = 'lastchanged';
$page = 'configuration';
$ME = 'native_settings.php';
$formReadonly = 'readonly';
$pageHeaderTitle = 'Allsky Settings';
$pageIcon = '';
$pageHelp = '';
$saveChangesLabel = '';
$forceRestart = false;
$allsky_status = ALLSKY_STATUS_NOT_RUNNING;
$debug = false;
initialize_variables();
// HA Ingress authenticates this read-only route. Do not change upstream login settings.
$useLogin = false;
require 'includes/allskySettings.php';
?><!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Allsky Settings – read-only</title>
<link rel="stylesheet" href="./css/bootstrap.min.css"><link rel="stylesheet" href="./css/allsky.css">
</head><body style="padding:1rem"><p><a href="./">HA-Allsky</a> · Original settings · selected acquisition fields editable</p>
<div id="ha-settings-editor" style="padding:12px;border:1px solid #aac5d4;margin:12px 0"><b>HA-Allsky acquisition settings</b><p>Selected native fields can be saved for the next app restart. Other settings remain read-only. Focus mode is temporary; restore normal settings before unattended capture.</p><button id="ha-save" type="button" class="btn btn-primary" disabled>Stage changes</button> <span id="ha-save-status" role="status">Loading…</span></div>
<?php
ob_start();
DisplayAllskyConfig();
$html=ob_get_clean();
// Native command/help paths are not available in this read-only route.
// Avoid routing browser clicks to the Home Assistant root.
$html=preg_replace('~(href\s*=\s*)(["\x27])/(?:execute\.php|index\.php|docs/)[^"\x27]*\2~i','$1"#"',$html);
echo $html;
?>
<script src="./settings_editor.js" defer></script></body></html>
