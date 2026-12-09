<?php
// Read-only, allowlisted observability. No credentials, coordinates or serials.
header('Content-Type: application/json');
header('Cache-Control: no-store');
if (!in_array($_SERVER['REQUEST_METHOD'] ?? '', ['GET','HEAD'], true)) {
    http_response_code(405); header('Allow: GET, HEAD'); exit;
}
function read_json($path) {
    $data = json_decode(@file_get_contents($path), true);
    return is_array($data) ? $data : [];
}
function number_or_null($v) { return is_numeric($v) && is_finite((float)$v) ? 0+$v : null; }
function text_or_null($v) { return is_string($v) ? substr($v, 0, 100) : null; }
$base = '/opt/runtime/allsky';
$cc = read_json($base.'/config/cc.json');
$settings = read_json($base.'/config/settings.json');
$state = read_json('/run/ha-allsky/status.json');
$file = $settings['filename'] ?? null;
$frame = null;
if (is_string($file) && preg_match('/^[A-Za-z0-9_-][A-Za-z0-9_.-]*[.](jpg|jpeg|png)$/D', $file)) {
    $path = $base.'/tmp/current_images/'.$file;
    if (is_file($path) && !is_link($path)) {
        $stat = @stat($path);
        if ($stat && $stat['size'] > 0) $frame = ['url'=>'current/'.$file,'mtime'=>$stat['mtime'],'bytes'=>$stat['size']];
    }
}
$log = '';
$fp = @fopen('/var/log/allsky.log','rb');
if ($fp) {
    $info = fstat($fp);
    if ($info && fseek($fp, max(0, $info['size'] - 32768)) === 0) $log = fread($fp, 32768) ?: '';
    fclose($fp);
}
$sample = ['mode'=>null,'exposure_s'=>null,'mean'=>null,'gain'=>null,'logged_at'=>null];
foreach (explode("\n", $log) as $line) {
    if (preg_match('/=== Starting (daytime|nighttime) capture ===/', $line, $m)) $sample['mode']=$m[1];
    if (preg_match('/STARTING EXPOSURE at:\s*(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})\s*@\s*([0-9.]+)\s*(ms|sec)\b/', $line, $m)) {
        $sample['logged_at']=$m[1];
        $sample['exposure_s']=(float)$m[2]/($m[3]==='ms'?1000:1);
    }
    if (preg_match('/GOT IMAGE @ mean\s+([0-9.]+),.*?gain\s+(-?[0-9]+)/i', $line, $m)) {
        $sample['mean']=(float)$m[1]; $sample['gain']=(int)$m[2];
    }
}
// Focus is an applied native setting, not a day/night log marker.
if (($state['capture']??false)===true && in_array($settings['focusmode']??false,[true,1,'true','1'],true)) {
    $sample['mode']='focus';
}
echo json_encode([
    'server_time'=>time(),
    'camera'=>[
        'model'=>text_or_null($cc['cameraModel'] ?? null),
        'type'=>text_or_null($cc['cameraType'] ?? null),
        'width'=>number_or_null($cc['sensorWidth'] ?? null),
        'height'=>number_or_null($cc['sensorHeight'] ?? null),
        'pixel_um'=>number_or_null($cc['pixelSize'] ?? null),
        'bit_depth'=>number_or_null($cc['bitDepth'] ?? null),
        'color'=>is_bool($cc['colorCamera'] ?? null)?$cc['colorCamera']:null
    ],
    'capture'=>($state['capture']??false)===true,
    'capture_state'=>text_or_null($state['capture_state']??null),
    'periodic'=>($state['periodic']??false)===true,
    'frame'=>$frame,
    'last_log_sample'=>$sample,
    'settings'=>[
        'day_delay_s'=>number_or_null($settings['daydelay']??null),
        'night_delay_s'=>number_or_null($settings['nightdelay']??null),
        'day_target'=>number_or_null($settings['daymean']??null),
        'night_target'=>number_or_null($settings['nightmean']??null)
    ]
], JSON_INVALID_UTF8_SUBSTITUTE);
