"""CI-only fixture. Never invoked by app entrypoint."""
import json
from pathlib import Path
p=Path("/data/ha-allsky-runtime/config")
(p/"settings.json").write_text(json.dumps({
    "cameratype":"ZWO", "cameramodel":"ASI CI fixture", "cameranumber":0,
    "filename":"image.jpg", "lastchanged":"2026-01-01 00:00:00",
    "uselogin":True, "latitude":"", "longitude":"", "gain":100,
    "debuglevel":0, "quality":3,
    "enabledatabase":True, "databasetype":"sqlite", "databasedatabase":"allsky"
}))
(p/"options.json").write_text(json.dumps([
    {"name":"gain","label":"Gain","type":"integer","minimum":0,"maximum":600,"default":100,"description":"CI fixture gain"},
    {"name":"CI_SECRET","label":"Private fixture field","type":"text","source":"${ALLSKY_ENV}"},
    {"name":"XX_END_XX"}
]))
env=Path("/data/ha-allsky-runtime/env.json")
data=json.loads(env.read_text())
data["CI_SECRET"]="ci-only-secret-not-for-display"
env.write_text(json.dumps(data))
