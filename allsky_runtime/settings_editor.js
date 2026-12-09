'use strict';
(async()=>{
const btn=document.getElementById('ha-save'),status=document.getElementById('ha-save-status');
let data;
const controls=new Map();
try{
 const r=await fetch('./settings_api.php',{cache:'no-store'});if(!r.ok)throw Error('HTTP '+r.status);data=await r.json();
 if(data.pending){status.textContent='Changes staged. Restart the app to apply.';return}
 for(const [name,field] of Object.entries(data.fields)){
   const list=Array.from(document.querySelectorAll('input[name="'+name+'"]'));
   if(!list.length)continue;
   for(const el of list){el.disabled=false;el.readOnly=false;el.style.outline='1px solid #3980a0';if(field.type==='boolean')el.checked=el.value===String(field.value);else el.value=String(field.value)}
   controls.set(name,{list,field});
 }
 btn.disabled=controls.size===0;status.textContent=data.result.status==='rejected'?'Previous edit rejected; review configuration.':data.result.status==='applied'?'Previous edit applied.':'Only highlighted fields are editable.';
}catch(e){status.textContent='Editor unavailable: '+e.message;return}
btn.addEventListener('click',async()=>{
 const changes={};
 for(const [name,{list,field}] of controls){
   const el=field.type==='boolean'?list.find(x=>x.checked):list[0];if(!el)continue;
   const val=field.type==='boolean'?el.value==='true':Number(el.value);
   if(field.type!=='boolean'&&(!el.value.trim()||!Number.isFinite(val)||val<field.min||val>field.max||(field.type==='integer'&&!Number.isInteger(val)))){status.textContent='Invalid value: '+name;return}
   if(val!==(field.type==='boolean'?field.value:Number(field.value)))changes[name]=val;
 }
 if(!Object.keys(changes).length){status.textContent='No changes.';return}
 btn.disabled=true;
 try{const r=await fetch('./settings_api.php',{method:'POST',headers:{'Content-Type':'application/json','X-Allsky-CSRF':data.token},body:JSON.stringify({base:data.base,changes})});const result=await r.json();if(r.status!==202)throw Error(result.error||'HTTP '+r.status);status.textContent=result.message;for(const {list} of controls.values())for(const el of list)el.disabled=true}
 catch(e){status.textContent=e.message;btn.disabled=false}
});
})();
