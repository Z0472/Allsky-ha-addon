<?php
header('Content-Type: application/json');
header('Cache-Control: no-store');
function reply($code,$data){http_response_code($code);echo json_encode($data,JSON_INVALID_UTF8_SUBSTITUTE);exit;}
$run='/run/ha-allsky';
$state='/data/ha-allsky-runtime';
$status=json_decode((string)@file_get_contents($run.'/guided-status.json'),true)?:['state'=>'detecting'];
$token=trim((string)@file_get_contents($run.'/settings-token'));
$method=$_SERVER['REQUEST_METHOD']??'';
if($method==='GET')reply(200,['state'=>$status['state']??'detecting','cameras'=>$status['cameras']??[],'reason'=>$status['reason']??null,'token'=>$token]);
if($method!=='POST')reply(405,['error'=>'Method not allowed']);
if(strlen($token)!==64||!hash_equals($token,$_SERVER['HTTP_X_ALLSKY_CSRF']??'')||strtolower(trim(explode(';',$_SERVER['CONTENT_TYPE']??'')[0]))!=='application/json')reply(403,['error'=>'Invalid request']);
$opts=json_decode((string)@file_get_contents($run.'/options.json'),true)?:[];
if(($opts['guided_setup']??false)!==true||($opts['camera_setup']??false)||($opts['capture_enabled']??false)||file_exists($state.'/config/settings.json'))reply(409,['error'=>'Guided setup not available']);
if(($status['state']??'')!=='ready')reply(409,['error'=>'Wait for camera detection']);
$raw=file_get_contents('php://input',false,null,0,2049);
if(strlen($raw)>2048)reply(413,['error'=>'Request too large']);
$r=json_decode($raw,true);
if(!is_array($r)||count($r)!==3||!is_array($r['camera']??null)||!in_array($r['camera'],$status['cameras']??[],true))reply(422,['error'=>'Camera changed']);
foreach(['latitude'=>90,'longitude'=>180] as $k=>$max){
    $v=$r[$k]??null;
    if(!is_string($v)||strlen($v)>32)reply(422,['error'=>'Invalid coordinates']);
    $v=str_replace(',','.',trim($v));
    if(!is_numeric($v)||!is_finite((float)$v)||abs((float)$v)>$max)reply(422,['error'=>'Invalid coordinates']);
    $r[$k]=$v;
}
$lock=fopen($run.'/guided-request.lock','c');
if(!$lock||!flock($lock,LOCK_EX))reply(503,['error'=>'Setup busy']);
$pending=$run.'/guided-request.json';
if(file_exists($pending)||is_link($pending)||file_exists($state.'/config/settings.json'))reply(409,['error'=>'Setup already requested']);
$tmp=tempnam($run,'.guided-');
if($tmp===false)reply(500,['error'=>'Cannot stage request']);
chmod($tmp,0600);
$payload=json_encode($r,JSON_THROW_ON_ERROR);
if(file_put_contents($tmp,$payload)!==strlen($payload)||!rename($tmp,$pending)){@unlink($tmp);reply(500,['error'=>'Cannot stage request']);}
reply(202,['state'=>'queued']);
