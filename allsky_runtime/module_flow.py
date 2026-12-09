"""Pure planner for two pinned upstream night-analysis modules; no live writes."""
import ast
import copy
from pathlib import Path

MODULES = {"clearsky": ("ALLSKYCLEARSKY", "allsky_clearsky.py"),
           "starcount": ("ALLSKYSTARCOUNT", "allsky_starcount.py")}

def native_metadata(root, key):
    clsname, filename = MODULES[key]
    tree = ast.parse((Path(root) / filename).read_text(encoding="utf-8"))
    cls, = [n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == clsname]
    assignment, = [n for n in cls.body if isinstance(n, ast.Assign)
                   and any(isinstance(t, ast.Name) and t.id == "meta_data" for t in n.targets)]
    meta = ast.literal_eval(assignment.value)
    if meta.get("module") != filename[:-3] or "night" not in meta.get("events", []):
        raise ValueError("Unexpected upstream metadata")
    if not isinstance(meta.get("arguments"), dict):
        raise ValueError("Missing native argument defaults")
    return meta

def integer(value, low, high, name):
    if type(value) is not int or not low <= value <= high:
        raise ValueError("Invalid " + name)
    return value

def plan(flow, metadata, edits):
    """Return a new native flow and cleanup keys. Never mutate the caller's objects.

    Only existing pinned core modules and selected numeric/boolean settings are
    editable. Existing arbitrary modules are preserved, not executed or trusted.
    The caller must stage this while stopped, atomically save and arrange native
    cleanup before starting capture; this prototype does none of those actions.
    """
    if not isinstance(flow, dict) or not isinstance(edits, dict) or set(edits)-set(MODULES):
        raise ValueError("Unexpected flow or edit")
    for key in ("loadimage", "overlay", "saveimage"):
        entry = flow.get(key)
        if not isinstance(entry, dict) or entry.get("module") != "allsky_"+key+".py" or entry.get("enabled") is not True:
            raise ValueError("Required native pipeline missing or disabled: "+key)
    keys = list(flow)
    if not keys.index("loadimage") < keys.index("overlay") < keys.index("saveimage"):
        raise ValueError("Unexpected native pipeline ordering")
    # Refuse aliases/collisions. The upstream module manager expects canonical keys.
    for key, entry in flow.items():
        if not isinstance(entry, dict):
            raise ValueError("Invalid native entry")
        for canonical, (_,filename) in MODULES.items():
            if (entry.get("module")==filename) != (key==canonical):
                raise ValueError("Ambiguous native module key")
    result = copy.deepcopy(flow)
    cleanup=[]
    for key, request in edits.items():
        if not isinstance(request, dict) or set(request)-{"enabled","arguments"} or type(request.get("enabled")) is not bool:
            raise ValueError("Expected explicit enabled flag")
        args=request.get("arguments",{})
        if not isinstance(args,dict):
            raise ValueError("Invalid arguments")
        checked={}
        if key=="clearsky":
            for k,v in args.items():
                if k=="clearvalue": checked[k]=integer(v,1,1000,k)
                elif k=="roifallback": checked[k]=integer(v,1,100,k)
                else: raise ValueError("Unsupported Clear Sky argument: "+k)
        else:
            for k,v in args.items():
                if k=="minsize": checked[k]=str(integer(v,1,10,k))
                elif k=="scalefactor":
                    if type(v) not in (int,float) or not .25 <= v <= 1:
                        raise ValueError("Invalid scale")
                    checked[k]=str(v)
                elif k=="method":
                    if v not in ("Fast","Slow"): raise ValueError("Invalid detection method")
                    checked[k]=v
                else: raise ValueError("Unsupported Star Count argument: "+k)
        if key not in result and not request["enabled"]:
            continue
        if key in result:
            entry=result[key]
            if not isinstance(entry.get("metadata"),dict) or not isinstance(entry["metadata"].get("arguments"),dict):
                raise ValueError("Invalid existing native module metadata")
            if entry.get("enabled") is True and not request["enabled"]:
                cleanup.append(key)
        else:
            entry={"module":MODULES[key][1],"metadata":copy.deepcopy(metadata[key]),"type":"system","enabled":False}
        entry["metadata"]["arguments"].update(checked)
        entry["enabled"]=request["enabled"]
        result[key]=entry
    # Keep unrelated entries in original order. Analysis requires loaded pixels
    # and runs before overlays and native Publish Data, if present.
    selected={k:result[k] for k in MODULES if k in result}
    original={k:v for k,v in result.items() if k not in MODULES}
    original_keys=list(original)
    if original_keys[0]!="loadimage" or original_keys[-1]!="saveimage":
        raise ValueError("Unexpected first/last system modules")
    anchor=next((k for k,v in original.items() if k=="overlay" or v.get("module")=="allsky_publishdata.py"),None)
    if anchor is None or original_keys.index(anchor)<=0:
        raise ValueError("No safe analysis insertion point")
    # Do not silently relocate preexisting analysis modules across a custom flow:
    # require the planned order to already agree for modules not being edited.
    ordered={}
    for k,v in original.items():
        if k==anchor:
            ordered.update(selected)
        ordered[k]=v
    for k in selected:
        if k not in edits:
            before=[x for x in keys[:keys.index(k)] if x not in MODULES]
            after=[x for x in ordered if x not in MODULES][:list(ordered).index(k)-sum(x in MODULES for x in list(ordered)[:list(ordered).index(k)])]
            if before!=after: raise ValueError("Would move an unedited analysis module")
    return ordered, cleanup
