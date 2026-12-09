<?php
header('Content-Type: application/json');
header('Cache-Control: no-store');
require '/opt/upstream/html/includes/functions.php';
$db = new PDO('sqlite:' . ALLSKY_CONFIG . '/myFiles/ha-runtime-preview.db');
$runs = (int)$db->query('SELECT runs FROM startup WHERE id=1')->fetchColumn();
$binaries = [];
foreach (['capture_ZWO','keogram','startrails','zwo-inventory'] as $name) {
    $binaries[$name] = is_executable(ALLSKY_BIN . '/' . $name);
}
$ok = defined('ALLSKY_DATABASE') && $runs > 0 && !in_array(false, $binaries, true);
if (!$ok) http_response_code(503);
$service = json_decode(@file_get_contents('/run/ha-allsky/status.json'), true) ?: [];
echo json_encode(['status'=>$ok?'ok':'error','stage'=>'runtime-preview','upstream'=>ALLSKY_VERSION,'architecture'=>php_uname('m'),'capture'=>($service['capture']??false),'admin_ui'=>false,'native_settings_readonly'=>true,'camera_configured'=>($service['camera_configured']??false),'capture_state'=>($service['capture_state']??'initializing'),'periodic'=>($service['periodic']??false),'mqtt_configured'=>($service['mqtt_configured']??false),'sqlite_startups'=>$runs,'binaries'=>$binaries]);
