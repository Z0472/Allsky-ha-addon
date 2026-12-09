<?php
// Validate exact native archive path, then delegate transfer/range to Lighttpd.
header('Cache-Control: private, no-store');
header('X-Content-Type-Options: nosniff');
if(!in_array($_SERVER['REQUEST_METHOD']??'',['GET','HEAD'],true)){
    http_response_code(405);header('Allow: GET, HEAD');exit;
}
require __DIR__.'/archive_catalog.php';
$catalog=new ArchiveCatalog('/data/ha-allsky-runtime/images');
$path=$catalog->resolve($_GET['day']??null,$_GET['kind']??null,$_GET['name']??null);
if($path===null){http_response_code(404);exit;}
$ext=strtolower(pathinfo($path,PATHINFO_EXTENSION));
$types=['jpg'=>'image/jpeg','jpeg'=>'image/jpeg','png'=>'image/png','mp4'=>'video/mp4','webm'=>'video/webm','ogg'=>'video/ogg','ogv'=>'video/ogg'];
$fp=@fopen($path,'rb');
if(!$fp){http_response_code(404);exit;}
$st=fstat($fp);$head=fread($fp,16);fclose($fp);
if(!$st||($st['mode']&0170000)!==0100000||$st['size']<=0||$head===false){http_response_code(404);exit;}
$valid=match($ext){
    'jpg','jpeg'=>str_starts_with($head,"\xff\xd8\xff"),
    'png'=>str_starts_with($head,"\x89PNG\r\n\x1a\n"),
    'mp4'=>substr($head,4,4)==='ftyp',
    'webm'=>str_starts_with($head,"\x1a\x45\xdf\xa3"),
    'ogg','ogv'=>str_starts_with($head,"OggS"),
    default=>false
};
if(!$valid){http_response_code(415);exit;}
header('Content-Type: '.$types[$ext]);
header('X-Sendfile: '.$path);
