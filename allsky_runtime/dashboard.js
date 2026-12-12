'use strict';
const $=id=>document.getElementById(id);
const show=(id,v)=>{$(id).textContent=v===null||v===undefined||v===''?'—':String(v)};
const finite=v=>typeof v==='number'&&Number.isFinite(v);
let lastKey=null, lastFrame=null, connected=false, serverOffset=0, capture=false;
function ageLabel(){
    if(!lastFrame){show('frameAge',null);return}
    const age=Math.max(0,Math.floor(Date.now()/1000+serverOffset-lastFrame.mtime));
    show('frameAge',age<60?age+' s':Math.floor(age/60)+' min '+age%60+' s');
    show('frameStatus',!connected?'CONNECTION LOST / LAST FRAME':!capture?'CAPTURE STOPPED / LAST FRAME':age>180?'FRAME OLDER THAN 3 MIN':'LATEST FRAME');
}
function clock(){show('clock',new Date().toLocaleTimeString());ageLabel()}
setInterval(clock,1000);clock();
function badge(text,style){show('status',text);$('status').className='badge '+style}
async function json(url){const response=await fetch(url,{cache:'no-store',signal:AbortSignal.timeout(8000)});if(!response.ok)throw Error('HTTP '+response.status);return response.json()}
async function update(){
    try{
        const [d,h]=await Promise.all([json('./telemetry.php'),json('./health.php')]);
        connected=true;serverOffset=d.server_time-Date.now()/1000;capture=d.capture===true;
        badge(d.capture_state==='starting'?'WAITING FOR CAMERA':capture?'CAPTURING':(d.capture_state||'IDLE').toUpperCase(),capture&&d.capture_state!=='starting'?'ok':'');
        const c=d.camera||{},s=d.last_log_sample||{};
        show('model',c.model||'Not configured');show('cameraType',c.type?(c.type+' · '+(c.color===true?'Color':c.color===false?'Monochrome':'Sensor type unknown')):null);
        show('resolution',finite(c.width)&&finite(c.height)?c.width+' × '+c.height:null);
        show('pixel',finite(c.pixel_um)?c.pixel_um+' µm':null);show('adc',finite(c.bit_depth)?c.bit_depth+' bit':null);
        show('mode',s.mode==='focus'?'Focus':s.mode==='daytime'?'Daytime':s.mode==='nighttime'?'Nighttime':null);show('exposure',finite(s.exposure_s)?(s.exposure_s<1?(s.exposure_s*1000).toFixed(2)+' ms':s.exposure_s.toFixed(2)+' s'):null);
        show('gain',finite(s.gain)&&c.type==='RPi'?s.gain.toFixed(2):s.gain);
        show('mean',finite(s.mean)?s.mean.toFixed(3):null);$('meanBar').style.width=finite(s.mean)?Math.min(100,Math.max(0,s.mean*100))+'%':'0%';
        show('sampleTime',s.logged_at?'Exposure started '+s.logged_at:null);
        show('upstream',h.upstream);show('architecture',h.architecture);show('capture',d.capture_state);show('periodic',d.periodic?'Running':'Stopped');
        const f=d.frame;
        if(f&&typeof f.url==='string'&&/^current\/[A-Za-z0-9_-][A-Za-z0-9_.-]*[.](jpg|jpeg|png)$/.test(f.url)&&finite(f.mtime)&&finite(f.bytes)){
            const key=f.url+'?v='+f.mtime+'-'+f.bytes;
            if(lastKey!==key){
                const next=new Image();next.src='./'+key;
                try{await Promise.race([next.decode(),new Promise((_,reject)=>setTimeout(()=>reject(Error('Frame timeout')),8000))]);$('frame').src=next.src;$('frame').hidden=false;$('placeholder').hidden=true;lastKey=key;lastFrame=f;show('frameTime',new Date(f.mtime*1000).toLocaleString());show('frameSize',(f.bytes/1024).toFixed(1)+' KiB')}
                catch(e){badge('IMAGE UNAVAILABLE','warn');if(!lastFrame)show('placeholder','Camera frame could not be loaded')}
            }
        }else if(!lastFrame){show('frameStatus','NO FRAME');show('placeholder','Awaiting a camera image')}
        ageLabel();
    }catch(e){connected=false;badge('CONNECTION LOST','warn');ageLabel()}
    finally{setTimeout(update,5000)}
}
$('fullscreen').addEventListener('click',async()=>{try{if(document.fullscreenElement)await document.exitFullscreen();else await $('viewport').requestFullscreen()}catch(e){show('frameStatus','FULL SCREEN UNAVAILABLE')}});
update();
function renderSkySample(sample,id,ageId,key){
    const valid=sample&&sample.state==='recent'&&sample.values&&Object.prototype.hasOwnProperty.call(sample.values,key);
    show(id,valid?sample.values[key]:null);
    const labels={recent:'Recent',stale:'Stale',invalid:'Invalid module output',unavailable:'No native module output'};
    const label=labels[sample?.state]||'Unavailable';
    show(ageId,label+(finite(sample?.mtime)?' · '+new Date(sample.mtime*1000).toLocaleString():''));
}
async function skyUpdate(){
    if(!$('skyPanel'))return;
    try{
        const d=await json('./sky.php');
        renderSkySample(d.starcount,'skyStars','skyStarsAge','AS_STARCOUNT');
        renderSkySample(d.clearsky,'skyClear','skyClearAge','AS_CLEARSKYSTATE');
        show('skyROI',d.clearsky?.state==='recent'?d.clearsky.values?.AS_CLEARSKYSTATESTARS:null);
    }catch(e){for(const id of ['skyStars','skyClear','skyROI'])show(id,null);show('skyStarsAge','Unavailable');show('skyClearAge','Unavailable')}
    finally{setTimeout(skyUpdate,10000)}
}
skyUpdate();
