"""CI only. Verify original database utility creates the expected SQLite schema."""
import json
from pathlib import Path
import sqlite3
import sys

home = Path("/opt/runtime/allsky")
variables = json.loads((home / "variables.json").read_text())
path = Path(variables["ALLSKY_DATABASE"])
assert path.is_file(), "Native SQLite database was not created"
table = variables["ALLSKY_STARTRAILS_TABLE"]
assert table == "allsky_startrails", table
with sqlite3.connect(path) as db:
    assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
    names = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert table in names and "XX_ALLSKY_STARTRAILS_TABLE_XX" not in names, names
    columns = {row[1] for row in db.execute("PRAGMA table_info(allsky_startrails)")}
    assert {"id", "date", "directory", "numImagesUsed", "threshold"} <= columns, columns
    if sys.argv[1] == "seed":
        db.execute("INSERT INTO allsky_startrails (id, date, directory, numImagesUsed, threshold) VALUES (123, 20261206, 'ci-synthetic', 8, 0.35)")
    elif sys.argv[1] == "verify":
        assert db.execute("SELECT directory, numImagesUsed FROM allsky_startrails WHERE id=123").fetchone() == ("ci-synthetic", 8)
    else:
        raise ValueError("Expected seed or verify")
print("Native SQLite schema and integrity verified")
