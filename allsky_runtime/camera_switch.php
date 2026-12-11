<?php
// Home Assistant adapter only: explicit camera-backend switch. Never modify
// native upstream Allsky pages, scripts or profile files from the WebUI process.
header('Cache-Control: no-store');
$state = '/data/ha-allsky-runtime';
$config = $state . '/config/settings.json';
$settings = json_decode((string)@file_get_contents($config), true);
$token = trim((string)@file_get_contents('/run/ha-allsky/settings-token'));
$method = $_SERVER['REQUEST_METHOD'] ?? '';
if (!in_array($method, ['GET', 'POST'], true)) {
    header('Allow: GET, POST'); http_response_code(405); exit('Method not allowed');
}
if (!is_array($settings) || !in_array($settings['cameratype'] ?? '', ['ZWO', 'RPi'], true)) {
    http_response_code(409); exit('A supported native camera profile is required.');
}
if (strlen($token) !== 64) { http_response_code(503); exit('Camera service unavailable.'); }
$backend = $settings['cameratype'];
$target = $backend === 'ZWO' ? 'RPi' : 'ZWO';
$result = '';
$ok = null;
if ($method === 'POST') {
    // A real user request, with the same per-start anti-CSRF token as the
    // original HA adapter. Only a fixed backend target is accepted.
    if (array_keys($_POST) !== ['csrf_token', 'backend'] ||
        !is_string($_POST['csrf_token'] ?? null) ||
        !hash_equals($token, $_POST['csrf_token']) ||
        ($_POST['backend'] ?? null) !== $target) {
        http_response_code(403); exit('Invalid camera-switch request.');
    }
    set_time_limit(260);
    $argv = ['/usr/bin/python3', '/opt/ha-web/native_camera.py',
             '--restart', 'switch', $target];
    $proc = proc_open($argv, [
        0 => ['file', '/dev/null', 'r'],
        1 => ['pipe', 'w'],
        2 => ['redirect', 1],
    ], $pipes);
    if (!is_resource($proc)) {
        $ok = false; $result = 'Camera service unavailable.';
    } else {
        $result = trim(stream_get_contents($pipes[1]));
        fclose($pipes[1]);
        $ok = proc_close($proc) === 0;
        if ($result === '') $result = $ok ? 'Camera switched.' : 'Camera switch failed.';
    }
    if ($ok) {
        // Read the active profile again after native worker transaction.
        $settings = json_decode((string)@file_get_contents($config), true) ?: $settings;
    }
}
function h($value) { return htmlspecialchars((string)$value, ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8'); }
?>
<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>HA-Allsky camera setup</title><link rel="stylesheet" href="./dashboard.css"></head>
<body><main><h1>Camera setup</h1><section class="panel"><div class="pad">
<p>Current native camera: <strong><?= h($settings['cameratype'] ?? '') ?> / <?= h($settings['cameramodel'] ?? '') ?></strong></p>
<p>The original Allsky WebUI and upstream capture programs are unchanged.
This adapter can switch one existing ZWO camera and one Raspberry Pi HQ (IMX477).
The previously configured model profile is preserved for rollback.</p>
<?php if ($ok !== null): ?>
<p role="status"><?= h($result) ?></p>
<?php endif; ?>
<?php if ($ok === true): ?>
<p>Verify the next captured image in the Control Deck. If the camera is not
available, inspect the app log before attempting another switch.</p>
<?php else: ?>
<p>Switching stops the active capture and selects the detected camera using
the original Allsky profile generator. A failed operation restores the old
native configuration. Switching back to ZWO requires exactly one USB ZWO.</p>
<form method="post">
<input type="hidden" name="csrf_token" value="<?= h($token) ?>">
<input type="hidden" name="backend" value="<?= h($target) ?>">
<button type="submit">Switch to <?= $target === 'RPi' ? 'Raspberry Pi HQ / IMX477' : 'USB ZWO' ?></button>
</form>
<?php endif; ?>
<p><a href="./dashboard.php">Control Deck</a> ·
<a href="./native/index.php?page=configuration">Original Allsky Settings</a> ·
<a href="./index.php">App overview</a></p>
</div></section></main></body></html>
