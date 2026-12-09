<?php
// Restricted staging only. Never invoke upstream admin actions or shell commands.
header('Content-Type: application/json');
header('Cache-Control: no-store');
$state='/data/ha-allsky-runtime';
function reply($status,$data){http_response_code($status);echo json_encode($data,JSON_INVALID_UTF8_SUBSTITUTE);exit;}
function readj($p){$v=json_decode(@file_get_contents($p),true);return is_array($v)?$v:[];}
// Check fixed transaction markers, including dangling links; never follow them.
function transaction_pending($state){
    foreach(['settings-pending.json','settings-transaction.json','config/.ha-settings-link',
        'overlay-selection-pending.json','overlay-selection-receipt.json',
        'overlay-selection-transaction.json','config/.ha-overlay-selection-link'] as $name){
        $p=$state.'/'.$name;clearstatcache(true,$p);
        if(@lstat($p)!==false)return true;
    }
    return false;
}
$bool=['dayautoexposure','nightautoexposure','dayautogain','nightautogain','focusmode','determinefocus','consistentdelays'];
$num=['dayexposure','nightexposure','daymaxautoexposure','nightmaxautoexposure','daygain','nightgain','daymaxautogain','nightmaxautogain','daydelay','nightdelay'];
$method=$_SERVER['REQUEST_METHOD']??'';
if(!in_array($method,['GET','POST'],true)){header('Allow: GET, POST');reply(405,['error'=>'Method not allowed']);}
$raw=@file_get_contents($state.'/config/settings.json');
if($raw===false)reply(409,['error'=>'Camera not configured']);
$settings=json_decode($raw,true);
if(!is_array($settings))reply(409,['error'=>'Invalid native configuration']);
$fields=[];
foreach(readj($state.'/config/options.json') as $o){
    if(!is_array($o))continue;
    $k=$o['name']??'';
    if(!array_key_exists($k,$settings)||isset($o['source'])||!in_array($o['readonly']??false,[false,0,'false','0',''],true))continue;
    if(in_array($k,$bool,true)&&($o['type']??'')==='boolean')$fields[$k]=['type'=>'boolean','value'=>(bool)$settings[$k]];
    elseif(in_array($k,$num,true)&&in_array($o['type']??'',['integer','float'],true)){
        $lo=$o['minimum']??null;$hi=$o['maximum']??null;
        if(!is_int($lo)&&!is_float($lo))continue;
        if($hi==='none')$hi=3600000;
        if(!is_int($hi)&&!is_float($hi))continue;
        $fields[$k]=['type'=>$o['type'],'value'=>$settings[$k],'min'=>$lo,'max'=>$hi];
    }
}
$token=trim((string)@file_get_contents('/run/ha-allsky/settings-token'));
if(strlen($token)!==64)reply(503,['error'=>'Editor unavailable']);
$base=hash('sha256',$raw);
if($method==='GET'){
    reply(200,['token'=>$token,'base'=>$base,'fields'=>$fields,'pending'=>transaction_pending($state),'result'=>readj($state.'/settings-result.json')]);
}
if(!hash_equals($token,$_SERVER['HTTP_X_ALLSKY_CSRF']??'')||strtolower(trim(explode(';',$_SERVER['CONTENT_TYPE']??'')[0]))!=='application/json')reply(403,['error'=>'Invalid request token']);
$body=file_get_contents('php://input',false,null,0,8193);
if(strlen($body)>8192)reply(413,['error'=>'Request too large']);
$request=json_decode($body,true);
if(!is_array($request)||($request['base']??'')!==$base||!is_array($request['changes']??null)||!count($request['changes']))reply(409,['error'=>'Reload settings before saving']);
$changes=$request['changes'];
foreach($changes as $k=>$v){
    if(!isset($fields[$k]))reply(422,['error'=>'Field is not editable']);
    $o=$fields[$k];
    if($o['type']==='boolean'){if(!is_bool($v))reply(422,['error'=>'Invalid boolean']);}
    elseif((!is_int($v)&&!is_float($v))||!is_finite($v)||($o['type']==='integer'&&!is_int($v))||$v<$o['min']||$v>$o['max'])reply(422,['error'=>'Outside native parameter bounds']);
}
$lock=fopen($state.'/settings-edit.lock','c');
if(!$lock||!flock($lock,LOCK_EX))reply(503,['error'=>'Editor busy']);
// Both producers use this same lock. Never stage against a pending overlay selection.
if(transaction_pending($state))reply(409,['error'=>'Settings transaction pending; restart app or recover transaction first']);
if(hash('sha256',(string)@file_get_contents($state.'/config/settings.json'))!==$base)reply(409,['error'=>'Configuration changed']);
$tmp=tempnam($state,'.ha-stage-');
if($tmp===false)reply(500,['error'=>'Cannot stage settings']);
chmod($tmp,0600);
$payload=json_encode(['base'=>$base,'changes'=>$changes],JSON_THROW_ON_ERROR);
if(file_put_contents($tmp,$payload)!==strlen($payload)||!rename($tmp,$state.'/settings-pending.json')){@unlink($tmp);reply(500,['error'=>'Cannot stage settings']);}
flock($lock,LOCK_UN);fclose($lock);
reply(202,['status'=>'staged','message'=>'Restart the HA-Allsky app to apply changes.']);
