"use strict";
const byId=id=>document.getElementById(id);
let current=null, sending=false, hasOffered=false;
const messages={detecting:"Detecting camera…",ready:"Camera detected",no_camera:"No supported camera found. Connect a USB ZWO or an available Raspberry Pi HQ camera; detection repeats automatically.",camera_unavailable:"Camera unavailable. Check the connection and the app log for USB or CSI access errors.",configuring:"Creating native Allsky configuration…",starting:"Waiting for the first successful camera exposure. Night exposures may take several minutes.",started:"First camera exposure received.",configured:"Camera already configured.",configured_error:"Camera configured, but capture did not start. Check diagnostics.",manual:"Guided setup disabled. Use Home Assistant configuration.",error:"Setup failed. Check camera and diagnostics."};
async function refresh(){
  try{
    const r=await fetch("./setup_api.php",{cache:"no-store"});
    if(!r.ok)throw Error("Setup unavailable");
    current=await r.json();
    byId("camera").textContent=(messages[current.state]||current.state);
    if(["configuring","starting","started","configured_error","error"].includes(current.state))sending=false;
    const select=byId("choice"), previous=select.value;
    const choices=JSON.stringify(current.cameras||[]);
    if(select.dataset.choices!==choices){
      const first=!hasOffered;
      if((current.cameras||[]).length)hasOffered=true;
      select.replaceChildren();
      const placeholder=document.createElement("option");placeholder.value="";
      placeholder.textContent="Select a camera";select.append(placeholder);
      for(const c of (current.cameras||[])){
        const option=document.createElement("option");option.value=JSON.stringify(c);
        option.textContent=c.type+" "+c.model+" (#"+c.number+")";select.append(option);
      }
      select.dataset.choices=choices;
      if(previous&&[...select.options].some(o=>o.value===previous))select.value=previous;
      else if(first&&(current.cameras||[]).length===1)select.value=JSON.stringify(current.cameras[0]);
      else select.value="";
    }
    byId("submit").disabled=sending||current.state!=="ready"||!select.value;
    if(current.state==="started")location.replace("./dashboard.php");
  }catch(e){byId("camera").textContent=e.message;byId("submit").disabled=true;}
}
byId("choice").addEventListener("change",()=>{byId("submit").disabled=sending||!current||current.state!=="ready"||!byId("choice").value;});
byId("setup").addEventListener("submit",async e=>{
  e.preventDefault();
  if(sending||!current||current.state!=="ready"||!byId("choice").value)return;
  const selected=(current.cameras||[]).find(c=>JSON.stringify(c)===byId("choice").value);
  if(!selected)return;
  sending=true;byId("submit").disabled=true;byId("result").textContent="Starting setup…";
  try{
    const r=await fetch("./setup_api.php",{method:"POST",headers:{"Content-Type":"application/json","X-Allsky-CSRF":current.token},body:JSON.stringify({latitude:byId("lat").value,longitude:byId("lon").value,camera:selected})});
    const result=await r.json();if(!r.ok)throw Error(result.error||"Setup failed");
    byId("result").textContent="Request accepted. Initializing camera…";
  }catch(e){sending=false;byId("result").textContent=e.message;}
  refresh();
});
refresh();setInterval(refresh,2000);
