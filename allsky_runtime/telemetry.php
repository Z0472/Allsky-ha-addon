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
// Manual RPi exposures can omit GOT IMAGE. Use the same native measurement
// as the overlay only when its image name matches a start in this session.
function hq_measurement($path) {
    if (is_link($path) || !is_file($path)) return null;
    $raw = @file_get_contents($path, false, null, 0, 131073);
    if ($raw === false || strlen($raw) > 131072) return null;
    $data = json_decode($raw, true);
    $name = $data['AS_CAMERAIMAGE']['value'] ?? null;
    $gain = number_or_null($data['AS_GAIN']['value'] ?? null);
    $mean = number_or_null($data['AS_MEAN']['value'] ?? null);
    $us = number_or_null($data['AS_EXPOSURE_US']['value'] ?? null);
    if (!is_string($name) || !preg_match('/-([0-9]{14})\.(?:jpe?g|png)$/iD', $name, $m)
        || $gain === null || $gain <= 0 || $mean === null || $mean < 0 || $mean > 1
        || $us === null || $us <= 0) return null;
    return ['stamp'=>$m[1], 'gain'=>$gain, 'mean'=>$mean, 'exposure_s'=>$us/1000000];
}

$type = $cc['cameraType'] ?? null;
$native = $type === 'RPi' ? hq_measurement($base.'/tmp/extra/allsky_camera.json') : null;
$empty = ['mode'=>null,'exposure_s'=>null,'mean'=>null,'gain'=>null,'logged_at'=>null];
$sample = $empty;
$pending = null;
foreach (explode("\n", $log) as $line) {
    $modeStart = preg_match('/=== Starting (daytime|nighttime) (?:capture|focus mode) ===/', $line, $m);
    if ($modeStart || str_contains($line, '***** Starting Allsky *****')) {
        $sample = $empty;
        $pending = null;
        if ($modeStart) $sample['mode'] = $m[1];
        continue;
    }
    if (preg_match('/STARTING EXPOSURE at:\s*(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})\s*@\s*(\d+(?:\.\d+)?)\s*(us|ms|sec)\b/', $line, $m)) {
        $seconds = number_or_null($m[2]);
        if ($seconds === null) continue;
        $pending = $empty;
        $pending['mode'] = $sample['mode'];
        $pending['logged_at'] = $m[1];
        $pending['exposure_s'] = $seconds / ['us'=>1000000,'ms'=>1000,'sec'=>1][$m[3]];
        if ($native && $native['stamp'] === str_replace(['-', ' ', ':'], '', $m[1])) {
            $sample = array_replace($pending, array_intersect_key($native, $empty));
            $pending = null;
        }
        continue;
    }
    if ($pending === null) continue;
    if ($type === 'RPi' && preg_match('/^\s*>\s*GOT IMAGE:\s*shutter_us:\s*[^,]+,\s*gain:\s*(\d+(?:\.\d+)?),\s*mean:\s*(\d+(?:\.\d+)?),/', $line, $m)) {
        $gain = number_or_null($m[1]);
        $mean = number_or_null($m[2]);
    } elseif ($type === 'ZWO' && preg_match('/^\s*>\s*GOT IMAGE @ mean\s+(\d+(?:\.\d+)?),\s*(?:\(auto\)\s+)?gain\s+(-?\d+)\.\s*$/', $line, $m)) {
        $mean = number_or_null($m[1]);
        $gain = number_or_null($m[2]);
    } else {
        continue;
    }
    if ($gain === null || $mean === null || $mean < 0 || $mean > 1) continue;
    $sample = $pending;
    $sample['gain'] = $gain;
    $sample['mean'] = $mean;
}
// Hold the last complete measurement while another exposure is in progress.
if ($pending !== null && $sample['gain'] === null) $sample = $pending;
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
