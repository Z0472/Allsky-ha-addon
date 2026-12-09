<?php
// Private Ingress only. Stage bounded night-module edits, never execute a command.
header('Content-Type: application/json');
header('Cache-Control: no-store');
$state='/data/ha-allsky-runtime';
function reply($code,$data){http_response_code($code);echo json_encode($data,JSON_INVALID_UTF8_SUBSTITUTE);exit;}
$flowpath=$state.'/config/modules/postprocessing_night.json';
$pending=$state.'/modules-pending.json';
$raw=@file_get_contents($flowpath);
$flow=json_decode($raw===false?'':$raw,true);
if(!is_array($flow)||is_link($flowpath))reply(409,['error'=>'Native night flow unavailable']);
$base=hash('sha256',$raw);
$token=trim((string)@file_get_contents('/run/ha-allsky/settings-token'));
if(strlen($token)!==64)reply(503,['error'=>'Editor unavailable']);
$method=$_SERVER['REQUEST_METHOD']??'';
$names=['starcount','clearsky'];
if($method==='GET'){
    $modules=[];
    foreach($names as $name){
        $e=$flow[$name]??[];
        $modules[$name]=['enabled'=>($e['enabled']??false)===true];
        $a=$e['metadata']['arguments']??[];
        foreach(($name==='starcount'?['method','minsize','scalefactor']:['clearvalue','roifallback']) as $k){
            if(isset($a[$k])&&is_scalar($a[$k]))$modules[$name][$k]=$a[$k];
        }
    }
    $result=json_decode((string)@file_get_contents($state.'/modules-result.json'),true);
    reply(200,['base'=>$base,'token'=>$token,'modules'=>$modules,'pending'=>is_file($pending),'status'=>$result['status']??null]);
}
if($method!=='POST'){header('Allow: GET, POST');reply(405,['error'=>'Method not allowed']);}
if(!hash_equals($token,$_SERVER['HTTP_X_ALLSKY_CSRF']??'')||strtolower(trim(explode(';',$_SERVER['CONTENT_TYPE']??'')[0]))!=='application/json')reply(403,['error'=>'Invalid request token']);
$body=file_get_contents('php://input',false,null,0,8193);
if(strlen($body)>8192)reply(413,['error'=>'Request too large']);
$r=json_decode($body,true);
if(!is_array($r)||($r['base']??'')!==$base)reply(409,['error'=>'Reload module configuration']);
$lock=fopen($state.'/modules-edit.lock','c');
if(!$lock||!flock($lock,LOCK_EX))reply(503,['error'=>'Editor busy']);
if(is_file($state.'/modules-transaction.json'))reply(409,['error'=>'Interrupted transaction requires restart']);
if(hash('sha256',(string)@file_get_contents($flowpath))!==$base)reply(409,['error'=>'Flow changed']);
if(($r['cancel']??false)===true&&count($r)===2){
    if(is_link($pending))reply(409,['error'=>'Invalid pending file']);
    if(is_file($pending)&&!unlink($pending))reply(500,['error'=>'Cannot cancel']);
    reply(200,['status'=>'cancelled']);
}
if(count($r)!==2||!is_array($r['edits']??null)||!count($r['edits'])||is_file($pending)||is_link($pending))reply(409,['error'=>'Invalid or already staged request']);
foreach($r['edits'] as $name=>$edit){
    if(!in_array($name,$names,true)||!is_array($edit)||array_diff(array_keys($edit),['enabled','arguments'])||!is_bool($edit['enabled']??null))reply(422,['error'=>'Invalid module']);
    $a=$edit['arguments']??[];
    if(!is_array($a))reply(422,['error'=>'Invalid arguments']);
    foreach($a as $k=>$v){
        $valid=false;
        if($name==='starcount'){
            if($k==='method')$valid=in_array($v,['Fast','Slow'],true);
            if($k==='minsize')$valid=is_int($v)&&$v>=1&&$v<=10;
            if($k==='scalefactor')$valid=(is_int($v)||is_float($v))&&$v>=.25&&$v<=1;
        }else{
            if($k==='clearvalue')$valid=is_int($v)&&$v>=1&&$v<=1000;
            if($k==='roifallback')$valid=is_int($v)&&$v>=1&&$v<=100;
        }
        if(!$valid)reply(422,['error'=>'Invalid module parameter']);
    }
}
$tmp=tempnam($state,'.module-stage-');
if($tmp===false)reply(500,['error'=>'Cannot stage modules']);
chmod($tmp,0600);
$payload=json_encode($r,JSON_THROW_ON_ERROR);
if(file_put_contents($tmp,$payload)!==strlen($payload)||!rename($tmp,$pending)){@unlink($tmp);reply(500,['error'=>'Cannot stage modules']);}
reply(202,['status'=>'staged']);
