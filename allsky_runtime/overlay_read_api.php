<?php
declare(strict_types=1);
require_once '/opt/ha-web/NativeOverlayReader.php';
require_once '/opt/ha-web/editor_drafts.php';
header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');
header('X-Content-Type-Options: nosniff');
function reply(int $code,mixed $data): never {
    http_response_code($code);
    echo json_encode($data,JSON_THROW_ON_ERROR|JSON_INVALID_UTF8_SUBSTITUTE);
    exit;
}
function boundedObject(string $path,int $limit=2097152): ?array {
    if (is_link($path)||!is_file($path)) return null;
    $fp=@fopen($path,'rb');
    if ($fp===false) return null;
    try {
        $st=fstat($fp);
        if (!$st||($st['mode']&0170000)!==0100000||$st['size']>$limit) return null;
        $raw=stream_get_contents($fp,$limit+1);
        if (!is_string($raw)||strlen($raw)>$limit) return null;
        $obj=json_decode($raw,true);
        return is_array($obj)?$obj:null;
    } finally {fclose($fp);}
}
$method=$_SERVER['REQUEST_METHOD']??'';
$action=$_GET['request']??null;
$save=defined('HA_OVERLAY_DRAFT')&&$method==='POST'&&$action==='Config';
if ($method!=='GET'&&!$save) {
    header('Allow: GET'); reply(405,['error'=>'Read only']);
}
if (!is_string($action)) reply(400,['error'=>'Missing request']);
$state='/data/ha-allsky-runtime';
$config=$state.'/config';
$overlay=$config.'/overlay';
foreach ([$state,$config,$overlay,$overlay.'/config',$overlay.'/myTemplates'] as $dir)
    if (is_link($dir)||!is_dir($dir)) reply(409,['error'=>'Overlay unavailable']);
$settings=boundedObject($config.'/settings.json');
if (($settings['cameratype']??null)!=='ZWO') reply(409,['error'=>'ZWO configuration required']);
$camera=boundedObject($config.'/cc.json')??[];
$reader=new NativeOverlayReader($overlay);
$core='overlay-ZWO.json';
$user='overlay-ha-ZWO.json';
$names=[$core=>'core',$user=>'user'];
try {
    // Refuse ambiguous paths and aliases; only return an audited generic name.
    foreach ($names as $name=>$kind) {
        $path=$overlay.'/'.($kind==='core'?'config':'myTemplates').'/'.$name;
        $opposite=$overlay.'/'.($kind==='core'?'myTemplates':'config').'/'.$name;
        if (file_exists($opposite)||is_link($opposite)||is_link($path))
            reply(409,['error'=>'Ambiguous template']);
        if (is_file($path)&&(@stat($path)['nlink']??0)!==1)
            reply(409,['error'=>'Aliased template']);
    }
    $catalog=[];
    foreach ($names as $name=>$kind) {
        $data=$reader->load($name,$kind);
        if ($data!==null) $catalog[$name]=$data;
    }
    if ($save) {
        if (!hash_equals(editorToken(),$_SERVER['HTTP_X_ALLSKY_CSRF']??'')) reply(403,['error'=>'Invalid token']);
        if (strtolower(trim(explode(';',$_SERVER['CONTENT_TYPE']??'')[0]))!=='application/x-www-form-urlencoded')
            reply(415,['error'=>'Form required']);
        $length=(int)($_SERVER['CONTENT_LENGTH']??0);
        if ($length>6400000) reply(413,['error'=>'Request too large']);
        $meta=$_POST['overlay']??null;
        $raw=$_POST['config']??null;
        if (!is_array($meta)||($meta['type']??null)!=='user'||($meta['name']??null)!==$user||
            !is_string($raw)||strlen($raw)>2097152||!isset($catalog[$user]))
            reply(422,['error'=>'Only existing generic user template supported']);
        $store=editorDraftStore($state);
        $draft=$store->get($user);
        $expected=$draft===null?editorSourceBase($catalog[$user]):'draft:'.$draft['base'];
        if (!hash_equals($expected,$_SERVER['HTTP_X_ALLSKY_OVERLAY_BASE']??''))
            reply(409,['error'=>'Reload before saving']);
        $safe=editorSafeDraft($catalog[$user],$raw);
        $base=$store->save($user,$draft['base']??null,$safe);
        reply(200,['ok'=>true,'staged'=>true,'base'=>'draft:'.$base]);
    }
    $preview=defined('HA_OVERLAY_PREVIEW') ? ($_GET['preview']??'day') : null;
    if (defined('HA_OVERLAY_PREVIEW')&&!in_array($preview,['day','night'],true)) reply(422,['error'=>'Invalid preview slot']);
    $selected=$preview===null?null:($settings[$preview==='day'?'daytimeoverlay':'nighttimeoverlay']??null);
    if (!is_string($selected)||!isset($catalog[$selected])) $selected=null;
    if (defined('HA_OVERLAY_PREVIEW')&&$action==='FontNames') {
        reply(200,['data'=>[['id'=>1,'name'=>'Arial','path'=>'/system_fonts/Arial.ttf']]]);
    }
    if (defined('HA_OVERLAY_PREVIEW')&&$action==='VariableList') {
        $fields=boundedObject($overlay.'/config/fields.json');
        reply(is_array($fields['data']??null)?200:409,$fields??['error'=>'Field catalog unavailable']);
    }
    $frame=null;
    $filename=$settings['filename']??null;
    if (is_string($filename)&&preg_match('/\\A[A-Za-z0-9_-][A-Za-z0-9_.-]*\\.(jpg|jpeg|png)\\z/D',$filename)) {
        $path='/opt/runtime/allsky/tmp/current_images/'.$filename;
        if (!is_link($path)&&is_file($path)&&filesize($path)>0&&filesize($path)<=16777216) {
            $info=@getimagesize($path);
            if (in_array($info['mime']??null,['image/png','image/jpeg'],true)) $frame='current/'.rawurlencode($filename);
        }
    }
    if ($action==='ImageName') reply($frame===null?404:200,$frame??['error'=>'No frame']);
    if ($action==='Status') {
        $service=boundedObject('/run/ha-allsky/status.json',65536)??[];
        $running=($service['capture']??false)===true&&$frame!==null;
        reply(200,['running'=>$running,'status'=>$running?'Running':'Unavailable']);
    }
    if ($action==='Overlays') {
        $slots=[];
        foreach (['daytimeoverlay','nighttimeoverlay'] as $slot)
            $slots[$slot]=is_string($settings[$slot]??null)&&isset($catalog[$settings[$slot]])?$settings[$slot]:null;
        reply(200,['coreoverlays'=>(object)array_intersect_key($catalog,[$core=>true]),
            'useroverlays'=>(object)array_intersect_key($catalog,[$user=>true]),
            'config'=>['daytime'=>$slots['daytimeoverlay'],'nighttime'=>$slots['nighttimeoverlay']],
            'brand'=>'ZWO','model'=>is_string($settings['cameramodel']??null)?substr($settings['cameramodel'],0,64):null,
            'sensorWidth'=>is_int($camera['sensorWidth']??null)?$camera['sensorWidth']:null,
            'sensorHeight'=>is_int($camera['sensorHeight']??null)?$camera['sensorHeight']:null,
            'current'=>$selected, // Explicit preview slot, never inferred capture mode.
            'settings'=>$slots]);
    }
    if ($action==='LoadOverlay'||$action==='Configs') {
        $name=$_GET['overlay']??($action==='Configs'?$selected:null);
        if (!is_string($name)||!isset($names[$name])) reply(422,['error'=>'Unsupported template']);
        if (!isset($catalog[$name])) reply(404,['error'=>'Template unavailable']);
        if ($action==='LoadOverlay') {
            if (defined('HA_OVERLAY_DRAFT')&&$name===$user) {
                $draft=editorDraftStore($state)->get($user);
                header('X-Allsky-CSRF: '.editorToken());
                header('X-Allsky-Overlay-Base: '.($draft===null?editorSourceBase($catalog[$name]):'draft:'.$draft['base']));
                if ($draft!==null) {
                    $safe=editorSafeDraft($catalog[$name],json_encode($draft['config'],JSON_THROW_ON_ERROR));
                    reply(200,json_decode($safe,false,64,JSON_THROW_ON_ERROR));
                }
            }
            reply(200,$catalog[$name]);
        }
        $bundle=$reader->configs($name,['fieldhelpdelay'=>500]);
        reply($bundle===null?404:200,$bundle??['error'=>'Configuration unavailable']);
    }
    reply(501,['error'=>'Native route not ported']);
} catch (RuntimeException|InvalidArgumentException|JsonException $e) {
    reply(409,['error'=>'Overlay unavailable']);
}
