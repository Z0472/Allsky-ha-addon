<?php
declare(strict_types=1);
// Only the private Ingress listener serves this file. No process control or active writes.
require_once '/opt/ha-web/NativeOverlaySelectionStage.php';
header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');
header('X-Content-Type-Options: nosniff');
function respond(int $status,array $body): never {
    http_response_code($status);
    echo json_encode($body,JSON_THROW_ON_ERROR);
    exit;
}
$method=$_SERVER['REQUEST_METHOD']??'';
if (!in_array($method,['GET','POST'],true)) {
    header('Allow: GET, POST');
    respond(405,['error'=>'Method not allowed']);
}
$token=trim((string)@file_get_contents('/run/ha-allsky/settings-token'));
if (!preg_match('/\A[0-9a-f]{64}\z/D',$token)) respond(503,['error'=>'Editor unavailable']);
$state='/data/ha-allsky-runtime';
$stage=new NativeOverlaySelectionStage($state,'/opt/upstream/config_repo/overlay/config/overlay-ZWO.json');
if ($method==='GET') {
    try {
        respond(200,['token'=>$token,'review'=>$stage->review()]);
    } catch (RuntimeException|JsonException $e) {
        respond(409,['error'=>'No eligible unchanged generic user template, or a settings transaction is pending']);
    }
}
if (!hash_equals($token,$_SERVER['HTTP_X_ALLSKY_CSRF']??'') ||
    strtolower(trim(explode(';',$_SERVER['CONTENT_TYPE']??'')[0]))!=='application/json') {
    respond(403,['error'=>'Invalid request token']);
}
$raw=file_get_contents('php://input',false,null,0,8193);
if ($raw===false||strlen($raw)>8192) respond(413,['error'=>'Request too large']);
try {
    $request=json_decode($raw,true,16,JSON_THROW_ON_ERROR);
    if (!is_array($request)||array_is_list($request)) respond(422,['error'=>'Invalid selection request']);
    if (($request['action']??null)==='provision') respond(201,$stage->provision($request));
    respond(202,$stage->stage($request));
} catch (InvalidArgumentException|JsonException $e) {
    respond(422,['error'=>'Invalid selection request']);
} catch (RuntimeException $e) {
    respond(409,['error'=>'Selection unavailable or changed; review again']);
}
