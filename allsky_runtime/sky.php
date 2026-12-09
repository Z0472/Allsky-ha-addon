<?php
// Only native module outputs; do not calculate cloud coverage or SQM here.
header('Content-Type: application/json');
header('Cache-Control: no-store');
if(!in_array($_SERVER['REQUEST_METHOD']??'', ['GET','HEAD'],true)){
    http_response_code(405);header('Allow: GET, HEAD');exit;
}
function native_sample($name,$keys){
    $path='/opt/runtime/allsky/tmp/extra/'.$name;
    clearstatcache(true,$path);
    if(is_link($path)||!is_file($path))return ['state'=>'unavailable','mtime'=>null,'values'=>null];
    $fp=@fopen($path,'rb');
    if(!$fp)return ['state'=>'unavailable','mtime'=>null,'values'=>null];
    $st=fstat($fp);$raw=fread($fp,131073);fclose($fp);
    if(!$st||$raw===false||strlen($raw)>131072)return ['state'=>'invalid','mtime'=>null,'values'=>null];
    $obj=json_decode($raw,true);
    if(!is_array($obj))return ['state'=>'invalid','mtime'=>null,'values'=>null];
    $values=[];
    foreach($keys as $key=>$type){
        $v=$obj[$key]??null;
        if(is_array($v))$v=$v['value']??null;
        if($type==='count'&&is_int($v)&&$v>=0)$values[$key]=$v;
        elseif($type==='flag'&&is_int($v)&&in_array($v,[0,1],true))$values[$key]=$v;
        elseif($type==='sky'&&in_array($v,['Clear','Not Clear'],true))$values[$key]=$v;
        else return ['state'=>'invalid','mtime'=>$st['mtime'],'values'=>null];
    }
    // Native Clear Sky emits the label and flag together; reject inconsistent
    // samples rather than displaying a misleading classification.
    if(isset($values['AS_CLEARSKYSTATE']) &&
       $values['AS_CLEARSKYSTATEFLAG']!==($values['AS_CLEARSKYSTATE']==='Clear'?1:0))
        return ['state'=>'invalid','mtime'=>$st['mtime'],'values'=>null];
    // A module result is a last measurement, not a safety decision.
    // 10 minutes is an explicit presentation threshold, not an upstream rule.
    $age=time()-$st['mtime'];
    return ['state'=>$age>=0&&$age<=600?'recent':'stale','mtime'=>$st['mtime'],'values'=>$values];
}
echo json_encode([
    'server_time'=>time(),
    'starcount'=>native_sample('allsky_starcount.json',['AS_STARCOUNT'=>'count']),
    'clearsky'=>native_sample('allsky_clearsky.json',['AS_CLEARSKYSTATE'=>'sky','AS_CLEARSKYSTATEFLAG'=>'flag','AS_CLEARSKYSTATESTARS'=>'count'])
]);
