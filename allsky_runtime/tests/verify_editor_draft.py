"""Exercise real private draft route without modifying native template bytes."""
import hashlib
import json
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from urllib.parse import urlencode

base="http://127.0.0.1:8099/includes/overlayutil.php?request="
state=Path("/data/ha-allsky-runtime")
user="overlay-ha-ZWO.json"
native=state/"config/overlay/myTemplates"/user
core=state/"config/overlay/config/overlay-ZWO.json"
draft=state/"overlay-drafts"/user
def call(action, expected=200, data=None, headers=None):
    req=Request(base+action,data=data,headers=headers or {})
    try: resp=urlopen(req,timeout=5)
    except HTTPError as exc: resp=exc
    with resp:
        assert resp.code==expected,(action,resp.code)
        return json.load(resp),resp.headers
original=native.read_bytes()
core_original=core.read_bytes()
settings=(state/"config/settings.json").read_bytes()
config,headers=call("LoadOverlay&overlay="+user)
assert config==json.loads(original)
token=headers["X-Allsky-CSRF"]; revision=headers["X-Allsky-Overlay-Base"]
assert revision.startswith("source:") and len(token)==64
config["fields"][0]["label"]="HA CI text draft"
# Valid original layout/style properties persist; unreviewed asset references do not.
config["fields"][0].update(x=210,y=80,tlx=97,tly=66,rotate=15,fontsize=32,opacity=0.8,strokewidth=2,fill="#00ff00",stroke="#000000")
config["fields"][0]["image"]="https://example.invalid/never-load"
data=urlencode({"overlay[type]":"user","overlay[name]":user,"config":json.dumps(config)}).encode()
auth={"Content-Type":"application/x-www-form-urlencoded","X-Allsky-CSRF":token,"X-Allsky-Overlay-Base":revision}
call("Config",403,data,{"Content-Type":auth["Content-Type"]})
call("Config",409,data,dict(auth,**{"X-Allsky-Overlay-Base":"source:"+"0"*64}))
assert not draft.exists()
bad=json.loads(json.dumps(config));bad["fields"][0]["x"]=987654
invalid=urlencode({"overlay[type]":"user","overlay[name]":user,"config":json.dumps(bad)}).encode()
call("Config",409,invalid,auth)
assert not draft.exists()
result,_=call("Config",200,data,auth)
assert result["ok"] and result["staged"] and result["base"]=="draft:"+hashlib.sha256(draft.read_bytes()).hexdigest()
call("Config",409,data,auth)
saved,headers=call("LoadOverlay&overlay="+user)
expected=json.loads(original);expected["fields"][0].update(label="HA CI text draft",x=210,y=80,tlx=97,tly=66,rotate=15,fontsize=32,opacity=0.8,strokewidth=2,fill="#00ff00",stroke="#000000")
assert saved==expected and json.loads(draft.read_bytes())==expected
assert headers["X-Allsky-Overlay-Base"]==result["base"]
assert native.read_bytes()==original and core.read_bytes()==core_original and (state/"config/settings.json").read_bytes()==settings
assert draft.stat().st_mode & 0o777==0o600
print("Private text/layout draft save, bounds, stale revision refusal and native isolation passed")
