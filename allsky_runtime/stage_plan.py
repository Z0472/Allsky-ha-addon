"""Stopped-app staging adapter for the native module planner.

No live writes, no automatic restart, and no arbitrary module execution.
The caller must perform native cleanup before committing a disable operation.
"""
import hashlib
import json
from module_flow import MODULES, native_metadata, plan

def prepare(raw, upstream_modules, request):
    """Validate a staged request against the exact current flow bytes."""
    if not isinstance(request, dict) or set(request) != {"base", "edits"}:
        raise ValueError("Invalid staged module request")
    if request["base"] != hashlib.sha256(raw).hexdigest():
        raise ValueError("Native module flow changed since editing")
    if not isinstance(request["edits"], dict) or not request["edits"]:
        raise ValueError("No module edits")
    metadata = {k: native_metadata(upstream_modules, k) for k in MODULES}
    flow, cleanup = plan(json.loads(raw), metadata, request["edits"])
    return (json.dumps(flow, indent=2, ensure_ascii=False) + "\n").encode(), cleanup
