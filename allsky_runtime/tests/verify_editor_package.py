"""Verify the exact packaged native editor manifest and HTTP bytes in the built container."""
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen
root=Path("/opt/ha-web/public")
index=json.loads(Path("/opt/ha-web/editor-index.json").read_text())
assert len(index)>=30 and "/js/konva/konva.min.js" in index
for name, meta in index.items():
    expected=(root/name[1:]).read_bytes()
    assert len(expected)==meta["bytes"] and hashlib.sha256(expected).hexdigest()==meta["sha256"],name
    with urlopen("http://127.0.0.1:8099"+name,timeout=5) as response:
        actual = response.headers.get_content_type()
        allowed = {"application/javascript", "text/javascript"} if name.endswith(".js") else {"text/css"}
        assert actual in allowed, (name, actual, response.headers.get("Content-Type"))
        assert response.read(meta["bytes"]+1)==expected,name
with urlopen("http://127.0.0.1:8099/overlay_preview.html",timeout=5) as response:
    assert response.headers.get_content_type() == "text/html", response.headers.get("Content-Type")
    markup=response.read().decode()
    assert 'id="oe-editor-stage"' in markup and 'id="oe-overlay-manager"' in markup
    assert "Other changes are NOT saved" in markup and "FIXTURE_CSRF_PLACEHOLDER" not in markup
assert sorted(p.name for p in (root/"includes").iterdir())==["moduleutil.php","overlayutil.php"]
print("Original packaged editor markup, allowlisted routes and HTTP assets verified")

with urlopen("http://127.0.0.1:8099/overlay_selection.html",timeout=5) as response:
    assert response.headers.get_content_type() == "text/html", response.headers.get("Content-Type")
