// Simulated DOM: a refresh must not silently switch the user's camera.
const vm=require("node:vm"), fs=require("node:fs"), assert=require("node:assert/strict");
const source=fs.readFileSync(require("node:path").join(__dirname,"../setup.js"),"utf8");
async function run(){
    const nodes=Object.fromEntries(["camera","choice","submit","setup","lat","lon","result"].map(id=>[id,{
        value:"",disabled:false,dataset:{},options:[],textContent:"",
        addEventListener(event,fn){this[event]=fn;},
        replaceChildren(){this.options=[];this.value="";},
        append(option){this.options.push(option);}
    }]));
    const zwo={number:0,type:"ZWO",model:"ASI Test"}, hq={number:0,type:"RPi",model:"HQ"};
    let cameras=[], posts=[];
    const context=vm.createContext({
        document:{getElementById:id=>nodes[id],createElement:()=>({})},
        fetch:async(url,opts)=>{
            if(opts.method==="POST"){posts.push(JSON.parse(opts.body));return {ok:true,json:async()=>({state:"queued"})};}
            return {ok:true,json:async()=>({state:cameras.length?"ready":"no_camera",cameras,token:"test"})};
        },
        setInterval(){},location:{replace(){}}
    });
    vm.runInContext(source,context);
    const refresh=async()=>{await vm.runInContext("refresh()",context)};
    await refresh();
    cameras=[zwo,hq];await refresh();
    assert.equal(nodes.submit.disabled,true);
    nodes.choice.value=JSON.stringify(hq);nodes.choice.change();
    assert.equal(nodes.submit.disabled,false);
    cameras=[hq,zwo];await refresh();
    assert.equal(nodes.choice.value,JSON.stringify(hq));
    assert.equal(nodes.submit.disabled,false);
    cameras=[zwo];await refresh();
    assert.equal(nodes.choice.value,"");
    assert.equal(nodes.submit.disabled,true);
    await nodes.setup.submit({preventDefault(){}});
    assert.equal(posts.length,0);
    nodes.choice.value=JSON.stringify(zwo);nodes.choice.change();
    nodes.lat.value="49";nodes.lon.value="14";
    await nodes.setup.submit({preventDefault(){}});
    assert.deepEqual(posts[0].camera,zwo);
}
run().catch(e=>{console.error(e);process.exitCode=1;});
