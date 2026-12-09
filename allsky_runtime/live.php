<?php
// Expose only upstream's read-only current image page, not its admin commands.
header('Cache-Control: no-store');
if (!is_file('/opt/runtime/allsky/config/settings.json')) {
    http_response_code(409);
    echo 'Allsky camera is not configured.';
    exit;
}
$lastChangedName = 'lastchanged';
chdir('/opt/upstream/html');
require '/opt/upstream/html/public.php';
