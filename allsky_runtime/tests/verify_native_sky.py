"""CI only: run real pinned star-count and clear-sky modules on synthetic pixels.

No camera, broker, mock detection function or fabricated extra-data output.
The surrounding isolated CI container owns the fixture settings and SQLite DB.
"""
import json
import os
from pathlib import Path
import sqlite3
import sys
import time

import numpy as np
home = Path(os.environ["ALLSKY_HOME"])
sys.path.insert(0, str(home / "scripts/modules"))
import allsky_shared as shared
import allsky_starcount as stars
import allsky_clearsky as sky

extra = Path(os.environ["ALLSKY_EXTRA"])
assert extra == home / "tmp/extra", extra
settings_path = home / "config/settings.json"
settings = json.loads(settings_path.read_text())
assert settings["cameramodel"] == "ASI CI fixture", "Only the isolated CI fixture is supported"
assert settings["databasetype"] == "sqlite" and settings["enabledatabase"] is True
original_settings = dict(settings)
settings.update(savedaytimeimages=False, savenighttimeimages=True)
settings_path.write_text(json.dumps(settings))
os.environ["DAY_OR_NIGHT"] = "NIGHT"
shared.readSettings()
rng = np.random.default_rng(42)
# A deterministic noisy background avoids the zero-variance threshold case.
background = rng.normal(22, 1.5, (384, 512))
yy, xx = np.mgrid[:384, :512]
starfield = background.copy()
for y in (90, 145, 200, 255):
    for x in (140, 200, 260, 320, 380):
        starfield += 170 * np.exp(-((xx-x)**2+(yy-y)**2)/(2*2.0**2))

def run_case(image, stamp, clear_expected):
    os.environ["AS_TIMESTAMP"] = str(stamp)
    shared.CURRENTIMAGEPATH = str(home / "tmp" / "image-20261206010203.jpg")
    shared.image = np.clip(image, 0, 255).astype(np.uint8)
    clear_args = dict(sky.ALLSKYCLEARSKY.meta_data["arguments"], roifallback=100, clearvalue=3)
    star_args = dict(stars.ALLSKYSTARCOUNT.meta_data["arguments"], method="Slow")
    # Delete fixture outputs before execution: old files must not satisfy this test.
    for name in ("allsky_clearsky.json", "allsky_starcount.json"):
        (extra / name).unlink(missing_ok=True)
    a = sky.clearsky(clear_args, "postcapture")
    b = stars.starcount(star_args, "postcapture")
    assert a.startswith("Sky is "), a
    assert b.startswith("Number of stars detected:"), b
    c = json.loads((extra / "allsky_clearsky.json").read_text())
    s = json.loads((extra / "allsky_starcount.json").read_text())
    flag = c["AS_CLEARSKYSTATEFLAG"]["value"]
    label = c["AS_CLEARSKYSTATE"]["value"]
    roi = c["AS_CLEARSKYSTATESTARS"]["value"]
    count = s["AS_STARCOUNT"]["value"]
    assert type(flag) is int and flag == int(clear_expected), c
    assert label == ("Clear" if clear_expected else "Not Clear"), c
    assert type(roi) is int and (roi > 3) == clear_expected, c
    assert type(count) is int and (count > 3) == clear_expected, s
    with sqlite3.connect(os.environ["ALLSKY_DATABASE"]) as db:
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("SELECT AS_STARCOUNT FROM allsky_stars WHERE id=?", (stamp,)).fetchone() == (count,)
        assert db.execute("SELECT AS_CLEARSKYSTATE, AS_CLEARSKYSTATESTARS FROM allsky_clearsky WHERE id=?", (stamp,)).fetchone() == (label, roi)
    print("Native output and SQLite row verified:", label, count, roi)

try:
    stamp = int(time.time()) - 10
    run_case(background, stamp, False)
    run_case(starfield, stamp + 1, True)
    # Native disable cleanup removes extra-data files but not historical rows.
    stars.starcount_cleanup()
    sky.clearsky_cleanup()
    assert not (extra / "allsky_starcount.json").exists()
    assert not (extra / "allsky_clearsky.json").exists()
    with sqlite3.connect(os.environ["ALLSKY_DATABASE"]) as db:
        assert db.execute("SELECT COUNT(*) FROM allsky_stars WHERE id IN (?,?)", (stamp,stamp+1)).fetchone() == (2,)
        assert db.execute("SELECT COUNT(*) FROM allsky_clearsky WHERE id IN (?,?)", (stamp,stamp+1)).fetchone() == (2,)
    # Leave genuine freshly produced samples for the subsequent HTTP assertions.
    run_case(starfield, stamp + 2, True)
finally:
    settings_path.write_text(json.dumps(original_settings))
print("Native night-analysis execution and cleanup verified")
