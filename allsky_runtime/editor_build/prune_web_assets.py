"""Exclude unused Highcharts before final-image assembly, not from a later layer."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess

PINNED_TREE = "5c86e4824a84bdfce82ae0a3704c0aecd3b9dcc0"

def prune(root, manifest, output):
    root=root.resolve(strict=True)
    rel="html/js/highcharts"
    path=root/rel
    if path.resolve(strict=True)!=path or not path.is_dir():
        raise ValueError("Invalid Highcharts directory")
    actual=subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD:"+rel],text=True).strip()
    if actual!=PINNED_TREE:
        raise ValueError("Highcharts upstream tree changed; review required")
    assets=json.loads(manifest.read_text())["assets"]
    if any("highcharts" in name.lower() for name in assets):
        raise ValueError("Original editor now requires Highcharts")
    files=[p for p in path.rglob("*") if p.is_file() and not p.is_symlink()]
    result={"excluded":rel,"source_tree":actual,"files":len(files),"bytes":sum(p.stat().st_size for p in files)}
    shutil.rmtree(path)
    output.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path)
    p.add_argument("manifest",type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    prune(a.root,a.manifest,a.output)
