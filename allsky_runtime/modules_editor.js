'use strict';
const $=id=>document.getElementById(id);
let config=null;
const controls=['stars','clear','method','minsize','scale','threshold','roi'];
function status(message){$('message').textContent=message}
function lock(pending){for(const id of controls)$(id).disabled=pending;$('stage').disabled=pending;$('cancel').disabled=!pending}
async function request(payload){
    const opts={cache:'no-store',signal:AbortSignal.timeout(8000)};
    if(payload)Object.assign(opts,{method:'POST',headers:{'Content-Type':'application/json','X-Allsky-CSRF':config.token},body:JSON.stringify(payload)});
    const response=await fetch('./modules_api.php',opts);
    const data=await response.json();
    if(!response.ok)throw Error(data.error||'Request failed');
    return data;
}
async function load(){
    config=null;lock(true);$('cancel').disabled=true;
    try{
        config=await request();
        const s=config.modules.starcount,c=config.modules.clearsky;
        $('stars').checked=s.enabled;$('clear').checked=c.enabled;
        for(const [id,value] of [['method',s.method],['minsize',s.minsize],['scale',s.scalefactor],['threshold',c.clearvalue],['roi',c.roifallback]])$(id).value=value??'';
        lock(config.pending);
        status(config.pending?(config.status==='rejected'?'Staged request rejected. Cancel and reload before retrying.':'Changes staged. Restart the app manually to apply.'):'Current native configuration loaded.');
    }catch(e){status(e.message)}
}
$('moduleForm').addEventListener('submit',async e=>{
    e.preventDefault();if(!config||config.pending)return;
    const edits={starcount:{enabled:$('stars').checked},clearsky:{enabled:$('clear').checked}};
    for(const [module,key,id] of [['starcount','method','method'],['starcount','minsize','minsize'],['starcount','scalefactor','scale'],['clearsky','clearvalue','threshold'],['clearsky','roifallback','roi']]){
        const v=$(id).value;if(v!=='')(edits[module].arguments??={})[key]=key==='method'?v:Number(v);
    }
    $('stage').disabled=true;
    try{await request({base:config.base,edits});await load()}catch(e){status(e.message);$('stage').disabled=false}
});
$('cancel').addEventListener('click',async()=>{if(!config||!config.pending)return;$('cancel').disabled=true;try{await request({base:config.base,cancel:true});await load()}catch(e){status(e.message);$('cancel').disabled=false}});
load();
