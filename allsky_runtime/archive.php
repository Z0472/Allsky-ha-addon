<?php
// Private Ingress archive; no POST, no generation, no delete operations.
header('Cache-Control: no-store');
if(!in_array($_SERVER['REQUEST_METHOD']??'',['GET','HEAD'],true)){
    http_response_code(405);header('Allow: GET, HEAD');exit;
}
require __DIR__.'/archive_catalog.php';
$catalog=new ArchiveCatalog('/data/ha-allsky-runtime/images');
$days=$catalog->days();
$kinds=['frames'=>'Images','keogram'=>'Keograms','startrails'=>'Star trails','timelapse'=>'Timelapse','keolapse'=>'Keolapse','meteors'=>'Meteors'];
$day=$_GET['day']??($days[0]??null);
$kind=$_GET['kind']??'frames';
$page=filter_var($_GET['p']??1,FILTER_VALIDATE_INT,['options'=>['min_range'=>1,'max_range'=>10000]]);
if(($day!==null&&!ArchiveCatalog::validDay($day))||!is_string($kind)||!isset($kinds[$kind])||$page===false){
    http_response_code(400);exit('Invalid archive selection');
}
function esc($v){return htmlspecialchars((string)$v,ENT_QUOTES|ENT_SUBSTITUTE,'UTF-8');}
function urlq($v){return './archive.php?'.http_build_query($v,'','&',PHP_QUERY_RFC3986);}
function media($day,$kind,$name){return './archive_media.php?'.http_build_query(['day'=>$day,'kind'=>$kind,'name'=>$name],'','&',PHP_QUERY_RFC3986);}
$items=$day===null?[]:$catalog->items($day,$kind);
$pages=max(1,(int)ceil(count($items)/36));
$page=min($page,$pages);
$visible=array_slice($items,($page-1)*36,36);
?><!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Allsky native archive</title><link rel="stylesheet" href="./dashboard.css"><style>
.archive-controls{display:flex;flex-wrap:wrap;gap:12px;align-items:end;margin:18px 0}.archive-controls label{display:grid;gap:5px}.archive-controls select{background:#111c29;color:inherit;padding:9px;border:1px solid #405363;border-radius:5px}.archive-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:12px}.archive-item{padding:10px;background:#111c29;border:1px solid #25394b;border-radius:8px;overflow-wrap:anywhere}.archive-item img{width:100%;height:145px;object-fit:contain;background:#03070b}.archive-item p{font-size:12px}.archive-item video{width:100%;background:#03070b}.pager{display:flex;gap:16px;justify-content:center;margin:20px}.archive-empty{padding:30px;text-align:center}.video-link{display:block;padding:28px 8px;text-align:center}
</style></head><body><main>
<header><div><div class="eyebrow">HA-ALLSKY / NATIVE PRODUCTS</div><h1>IMAGE &amp; NIGHT ARCHIVE</h1></div><a href="./index.php">Back to Allsky</a></header>
<p class="muted">Original Allsky files · Read-only · Local Home Assistant access</p>
<form class="archive-controls" action="./archive.php" method="get">
<label>Night / date<select name="day"<?php if(!$days)echo ' disabled';?>><?php foreach($days as $d):?><option value="<?=esc($d)?>"<?=$d===$day?' selected':''?>><?=esc(substr($d,0,4).'-'.substr($d,4,2).'-'.substr($d,6,2))?></option><?php endforeach;?></select></label>
<label>Product<select name="kind"><?php foreach($kinds as $k=>$label):?><option value="<?=esc($k)?>"<?=$k===$kind?' selected':''?>><?=esc($label)?></option><?php endforeach;?></select></label><button type="submit">Show</button>
</form>
<p><?=count($items)?> native files · <?=esc($kinds[$kind])?> · Page <?=$page?> / <?=$pages?></p>
<?php if(!$visible):?><div class="panel archive-empty">No native archive files for this selection yet.</div><?php else:?><div class="archive-grid">
<?php foreach($visible as $name):$u=media($day,$kind,$name);$video=in_array($kind,['timelapse','keolapse'],true);$thumbKind=['frames'=>'thumbnails','keogram'=>'keogramthumbnail','startrails'=>'startrailsthumbnail','meteors'=>'meteorsthumbnails'][$kind]??null;?>
<article class="archive-item">
<?php if($video):?><a class="video-link" href="<?=esc($u)?>" target="_blank" rel="noopener">Open native video</a>
<?php else:$thumb=$thumbKind&&$catalog->thumbnail($day,$kind,$name)!==null?media($day,$thumbKind,$name):$u;?><a href="<?=esc($u)?>" target="_blank" rel="noopener"><img src="<?=esc($thumb)?>" loading="lazy" alt="<?=esc($name)?>"></a><?php endif;?>
<p><?=esc($name)?></p></article><?php endforeach;?></div><?php endif;?>
<nav class="pager"><?php if($page>1):?><a href="<?=esc(urlq(['day'=>$day,'kind'=>$kind,'p'=>$page-1]))?>">Previous</a><?php endif;?><?php if($page<$pages):?><a href="<?=esc(urlq(['day'=>$day,'kind'=>$kind,'p'=>$page+1]))?>">Next</a><?php endif;?></nav>
<footer>Native archive products only. No processing or deletion is triggered by this page.</footer></main></body></html>
