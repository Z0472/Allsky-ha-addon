"""Restricted native acquisition edits, staged by web, applied before services start."""
import hashlib
import json
import math
import os
from pathlib import Path
import re
import tempfile
import fcntl
import sys
from datetime import datetime

STATE = Path("/data/ha-allsky-runtime")
BOOL = {"dayautoexposure","nightautoexposure","dayautogain","nightautogain",
        "focusmode","determinefocus","consistentdelays"}
NUM = {"dayexposure","nightexposure","daymaxautoexposure","nightmaxautoexposure",
       "daygain","nightgain","daymaxautogain","nightmaxautogain","daydelay","nightdelay"}
ALLOWED = BOOL | NUM
OVERLAY_MARKERS = ("overlay-selection-pending.json", "overlay-selection-receipt.json",
                   "overlay-selection-transaction.json", "config/.ha-overlay-selection-link")

def present(path):
    return path.exists() or path.is_symlink()

def load(path):
    return json.loads(path.read_text())

def atomic(path, data):
    fd, tmp = tempfile.mkstemp(prefix=".ha-settings-", dir=path.parent)
    try:
        with os.fdopen(fd,"wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp,path)
        syncdir(path.parent)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def syncdir(path):
    fd=os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def validate(settings, options, changes):
    if not isinstance(changes,dict) or not changes or len(changes)>len(ALLOWED):
        raise ValueError("Invalid change set")
    defs={o.get("name"):o for o in options if isinstance(o,dict)}
    result={}
    for key,value in changes.items():
        opt=defs.get(key,{})
        if key not in ALLOWED or key not in settings or opt.get("source") is not None or opt.get("readonly") not in (None,False,0,"false","0",""):
            raise ValueError("Field not editable: "+str(key))
        if key in BOOL:
            if opt.get("type")!="boolean" or type(value) is not bool:
                raise ValueError("Invalid boolean: "+key)
        else:
            if opt.get("type") not in ("integer","float") or type(value) not in (int,float) or not math.isfinite(value):
                raise ValueError("Invalid number: "+key)
            if opt["type"]=="integer" and (type(value) is not int):
                raise ValueError("Expected integer: "+key)
            lo,hi=opt.get("minimum"),opt.get("maximum")
            if type(lo) not in (int,float) or (type(hi) not in (int,float) and hi!="none"):
                raise ValueError("Unresolved camera bounds: "+key)
            # Bound even upstream-unlimited delays for this experimental UI.
            if value<lo or value>(hi if hi!="none" else 3600000):
                raise ValueError("Outside camera bounds: "+key)
        result[key]=value
    merged=dict(settings,**result)
    for prefix in ("day","night"):
        if merged.get(prefix+"autoexposure") and all(k in merged for k in (prefix+"exposure",prefix+"maxautoexposure")):
            if float(merged[prefix+"exposure"])>float(merged[prefix+"maxautoexposure"]):
                raise ValueError("Initial exposure exceeds maximum: "+prefix)
        if merged.get(prefix+"autogain") and all(k in merged for k in (prefix+"gain",prefix+"maxautogain")):
            if float(merged[prefix+"gain"])>float(merged[prefix+"maxautogain"]):
                raise ValueError("Initial gain exceeds maximum: "+prefix)
    return result

def paths(config, settings):
    model=settings.get("cameramodel","")
    backend=settings.get("cameratype")
    if (backend!="ZWO" and (backend,model)!=("RPi","HQ")) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._+-]{0,62}",model):
        raise ValueError("Invalid camera identity")
    return config/"settings.json", config/("settings_"+backend+"_"+model.replace(" ","_")+".json")

def restore_link(generic,specific):
    # Specific path is authoritative during the brief two-name transaction.
    tmp=generic.parent/".ha-settings-link"
    tmp.unlink(missing_ok=True)
    os.link(specific,tmp)
    os.replace(tmp,generic)
    syncdir(generic.parent)

def apply(state=STATE):
    config=state/"config"
    pending=state/"settings-pending.json"
    journal=state/"settings-transaction.json"
    result=state/"settings-result.json"
    with (state/"settings-edit.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        # Preserve evidence when both writers own the same native settings hardlinks.
        if any(present(state / name) for name in OVERLAY_MARKERS):
            if any(present(p) for p in (pending, journal, config / ".ha-settings-link")):
                raise RuntimeError("Conflicting acquisition and overlay settings transactions")
            return  # Overlay-only state belongs to the separate offline consumer.
        if journal.exists():
            # A crash can happen between replacing the specific path and generic hardlink.
            record=load(journal)
            generic,specific=paths(config,record["old"])
            if not specific.is_file() or specific.is_symlink() or generic.is_symlink():
                raise RuntimeError("Unsafe settings transaction recovery")
            current=digest(specific.read_bytes())
            if current not in (record["before"],record["after"]):
                raise RuntimeError("Unexpected settings transaction content")
            restore_link(generic,specific)
            if current==record["after"]:
                pending.unlink(missing_ok=True)
                atomic(result,b'{"status":"applied"}')
            journal.unlink()
            syncdir(state)
        if not pending.exists(): return
        try:
            request=load(pending)
            generic=config/"settings.json"
            raw=generic.read_bytes()
            old=json.loads(raw)
            generic,specific=paths(config,old)
            if generic.is_symlink() or specific.is_symlink() or not generic.samefile(specific):
                raise ValueError("Settings hardlink mismatch")
            if digest(raw)!=request.get("base"):
                raise ValueError("Configuration changed since editing")
            changes=validate(old,load(config/"options.json"),request.get("changes"))
            new=dict(old,**changes)
            new["lastchanged"]=datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            payload=(json.dumps(new,indent=2,ensure_ascii=False)+"\n").encode()
        except (ValueError,TypeError,KeyError,OSError) as exc:
            atomic(result,json.dumps({"status":"rejected","message":str(exc)[:180]}).encode())
            pending.unlink(missing_ok=True)
            syncdir(state)
            print("Staged settings rejected; current configuration unchanged",flush=True)
            return
        # Keep a private last-known-good copy and recoverable transaction metadata.
        atomic(state/"settings-before-edit.json",raw)
        atomic(journal,json.dumps({"old":old,"before":digest(raw),"after":digest(payload)}).encode())
        atomic(specific,payload)
        restore_link(generic,specific)
        pending.unlink()
        atomic(result,b'{"status":"applied"}')
        journal.unlink()
        syncdir(state)
        print("Staged acquisition settings applied",flush=True)

if __name__=="__main__":
    if sys.argv[1:]!=["apply"]: raise SystemExit(2)
    apply()
