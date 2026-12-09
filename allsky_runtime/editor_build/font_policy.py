"""Build-time compatibility fonts. No original Microsoft font bytes in the final tree.
Original Allsky logical font names remain valid; some visual substitutions are approximate.
The unsupported Webdings symbol family is removed rather than silently remapped.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

def git_blob(data):
    return hashlib.sha1(f"blob {len(data)}\0".encode()+data).hexdigest()

def sha(data):
    return hashlib.sha256(data).hexdigest()

def replacement(name):
    if name=="Webdings.ttf":
        return None
    stem=Path(name).stem
    style="Regular"
    for suffix,value in (("_Bold_Italic","BoldItalic"),("_Bold","Bold"),("_Italic","Italic")):
        if stem.endswith(suffix):
            stem=stem[:-len(suffix)]
            style=value
            break
    if stem in {"Andale_Mono","Courier_New"}:
        family="Mono"
    elif stem in {"Georgia","Times_New_Roman"}:
        family="Serif"
    elif stem in {"Arial","Arial_Black","Comic_Sans_MS","Impact","Trebuchet_MS","Verdana"}:
        family="Sans"
        if stem in {"Arial_Black","Impact"}:
            style="Bold"
    else:
        raise ValueError("Unreviewed font family")
    return f"Liberation{family}-{style}.ttf"

def apply(font_dir, liberation, manifest, output):
    expected=json.loads(manifest.read_text())
    actual={p.name for p in font_dir.iterdir()}
    if actual!=set(expected):
        raise ValueError("Upstream font inventory changed; manual review required")
    links={}
    replacements={}
    # Validate everything before changing the build tree.
    for name,record in expected.items():
        p=font_dir/name
        if record["mode"]=="120000":
            if not p.is_symlink():raise ValueError("Expected font alias")
            target=p.readlink().as_posix()
            if target not in expected or expected[target]["mode"]!="100644":
                raise ValueError("Unsafe font alias")
            raw=target.encode()
            links[name]=target
        else:
            if p.is_symlink() or not p.is_file():raise ValueError("Invalid source font")
            raw=p.read_bytes()
            target=replacement(name)
            if target:
                src=liberation/target
                if not src.is_file():raise ValueError("Missing open replacement font")
                replacements[name]=(src,sha(src.read_bytes()))
        if git_blob(raw)!=record["git_blob"]:
            raise ValueError("Pinned upstream font content changed")
    result={}
    for name,record in expected.items():
        p=font_dir/name
        if name in replacements:
            src,digest=replacements[name]
            p.unlink()
            shutil.copyfile(src,p)
            p.chmod(0o644)
            result[name]={"replacement":src.name,"sha256":digest}
        elif name=="Webdings.ttf":
            p.unlink()
            result[name]={"unsupported":True}
        elif name in links:
            if links[name]=="Webdings.ttf":
                p.unlink()
                result[name]={"unsupported":True}
            else:
                result[name]={"alias":links[name]}
        else:
            raise ValueError("Unreviewed font")
    output.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("font_dir",type=Path)
    p.add_argument("liberation",type=Path)
    p.add_argument("manifest",type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    apply(a.font_dir,a.liberation,a.manifest,a.output)
