// Minimal DOM/Fetch contract test; not a real browser acceptance.
const vm = require("node:vm");
const fs = require("node:fs");
const assert = require("node:assert/strict");
const source = fs.readFileSync(require("node:path").join(__dirname,"../overlay_selection.js"),"utf8");
const h = "a".repeat(64);
async function run() {
    const ids = ["selection-status","selection-refresh","selection-slots","selection-stage","selection-provision",
      "slot-daytimeoverlay","slot-nighttimeoverlay","target-daytimeoverlay","target-nighttimeoverlay"];
    const nodes = Object.fromEntries(ids.map(id => [id,{checked:false,disabled:false,textContent:"",
        addEventListener(event,fn){this[event]=fn;}}]));
    const calls = [];
    let conflict = false, missing = false;
    const fetch = async (url,options) => {
        calls.push({url,options});
        if(options.method === "POST" && JSON.parse(options.body).action === "provision") {
            missing = false;
            return {status:201,json:async()=>({status:"provisioned",name:"overlay-ha-ZWO.json",template:h})};
        }
        if(options.method === "POST") return {status: conflict?409:202,json:async()=>({status:"staged",request:h})};
        return {ok:true,status:200,json:async()=>({token:h,review:{base:h,template:h,canProvision:missing,targets:missing?{daytimeoverlay:null,nighttimeoverlay:null}:{
            daytimeoverlay:"overlay-ha-ZWO.json",nighttimeoverlay:"overlay-ZWO.json"}}})};
    };
    vm.runInNewContext(source,{document:{getElementById:id=>nodes[id]},fetch});
    await new Promise(resolve=>setImmediate(resolve));
    const day=nodes["slot-daytimeoverlay"],night=nodes["slot-nighttimeoverlay"],button=nodes["selection-stage"];
    assert.equal(button.disabled,true);
    day.checked=true; day.change(); assert.equal(button.disabled,false);
    night.checked=true; night.change(); assert.equal(button.disabled,true);
    night.checked=false; night.change(); await button.click();
    assert.equal(calls[1].url,"./overlay_selection_api.php");
    assert.equal(calls[1].options.headers["X-Allsky-CSRF"],h);
    assert.deepEqual(JSON.parse(calls[1].options.body),{base:h,template:h,slots:["daytimeoverlay"],target:"overlay-ha-ZWO.json"});
    assert.match(nodes["selection-status"].textContent,/Restart the add-on/);
    assert.equal(button.disabled,true);
    await nodes["selection-refresh"].click();
    conflict=true; night.checked=true; night.change(); await button.click();
    assert.match(nodes["selection-status"].textContent,/not confirmed/);
    assert.equal(button.disabled,true);
    missing=true; await nodes["selection-refresh"].click();
    const provision=nodes["selection-provision"];
    assert.equal(provision.disabled,false);
    assert.equal(button.disabled,true);
    await provision.click();
    const request=calls.find(c=>c.options.method==="POST"&&JSON.parse(c.options.body).action==="provision");
    assert.deepEqual(JSON.parse(request.options.body),{action:"provision",base:h,template:h});
    assert.equal(provision.disabled,true);
    assert.equal(button.disabled,true);
}
run().catch(error=>{console.error(error);process.exitCode=1;});
