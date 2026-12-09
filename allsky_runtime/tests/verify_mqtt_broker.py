"""CI only: real native Publish Data + authenticated isolated MQTT broker.
Only image-derived metadata is synthetic; no production broker or camera."""
import json
import os
from pathlib import Path
import sys
import threading
from unittest.mock import patch

sys.path.insert(0, "/opt/ha-web")
sys.path.insert(0, "/opt/allsky/modules")
sys.path.insert(0, str(Path(os.environ["ALLSKY_HOME"]) / "scripts/modules"))
from mqtt_config import configure, KEY
import allsky_shared
import allsky_publishdata as native
import paho.mqtt.client as mqtt

phase = int(sys.argv[1])
state = Path("/data/ha-allsky-runtime")
topic = "allsky/ci-isolated"
username, password = "ci-allsky", "ci-only-password"
assert configure(state, {"mqtt_enabled": True, "mqtt_host": "mqtt-broker",
                        "mqtt_port": 1883, "mqtt_tls": False, "mqtt_topic": topic,
                        "mqtt_username": username, "mqtt_password": password})
# Isolated fixture only: enable both night modules and reconfigure.
night_path = state/"config/modules/postprocessing_night.json"
night_flow = json.loads(night_path.read_text())
for name in ("starcount", "clearsky"):
    night_flow["ci_" + name] = {"module": "allsky_" + name + ".py", "enabled": True}
night_path.write_text(json.dumps(night_flow))
assert configure(state, {"mqtt_enabled": True, "mqtt_host": "mqtt-broker",
                        "mqtt_port": 1883, "mqtt_tls": False, "mqtt_topic": topic,
                        "mqtt_username": username, "mqtt_password": password})
night_args = json.loads(night_path.read_text())[KEY]["metadata"]["arguments"]
assert night_args["extradata"].split(",") == [
    "AS_DAY_OR_NIGHT", "AS_EXPOSURE_US", "AS_GAIN",
    "AS_STARCOUNT", "AS_CLEARSKYSTATE", "AS_CLEARSKYSTATESTARS"]
identity = json.loads((state/"mqtt-device-id.json").read_text())
path = state/"config/modules/postprocessing_day.json"
assert json.loads(path.read_text())[KEY]["metadata"]["arguments"]["extradata"] == "AS_DAY_OR_NIGHT,AS_EXPOSURE_US,AS_GAIN"
args = night_args
assert args["haDeviceId"] == identity and password not in path.read_text()
assert os.uname().nodename == f"allsky-ci-{phase}"
assert identity != os.uname().nodename
args["ALLSKYTESTMODE"] = True
# Native Module Manager leaves haDeviceId empty. Exercise the persisted
# fallback against the real broker on both container hostnames.
explicit = native.ALLSKYPUBLISHDATA(dict(args, haDeviceId="ci-explicit"), "postcapture")
assert explicit._get_device_name() == "ci-explicit"
native_args = dict(args)
native_args.pop("haDeviceId")
publisher = native.ALLSKYPUBLISHDATA(native_args, "postcapture")
assert publisher._get_device_name() == identity
connection = publisher._build_mqtt_connection()
assert connection["username"] == username and connection["password"] == password
assert connection["use_secure"] is False
variables = {
    "AS_DAY_OR_NIGHT": {"value":"NIGHT","type":"string"},
    "AS_STARCOUNT": {"value":"128","type":"number"},
    "AS_CLEARSKYSTATE": {"value":"Clear","type":"string"},
    "AS_CLEARSKYSTATESTARS": {"value":"42","type":"number"},
    "AS_EXPOSURE_US": {"value":"180000","type":"number"},
    "AS_GAIN": {"value":str(100+phase),"type":"number"},
}
device = "allsky_" + identity
expected = {f"homeassistant/sensor/{device}/{name.lower()}/config": name
            for name in variables}
messages = {}
retained = set()
subscribed = threading.Event()
received = threading.Event()

client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"ci-check-{phase}")
client.username_pw_set(username,password)
def on_connect(client, userdata, flags, reason, properties):
    if reason == 0:
        client.subscribe([("homeassistant/#",1),(topic,1)])
def on_subscribe(client, userdata, mid, reasons, properties):
    if all(not r.is_failure for r in reasons):
        subscribed.set()
def on_message(client, userdata, msg):
    messages[msg.topic] = json.loads(msg.payload)
    if msg.retain:
        retained.add(msg.topic)
    if set(expected).issubset(messages) and messages.get(topic,{}).get("AS_GAIN") == 100+phase:
        received.set()
client.on_connect = on_connect
client.on_subscribe = on_subscribe
client.on_message = on_message
client.connect("mqtt-broker",1883,30)
client.loop_start()
try:
    assert subscribed.wait(10), "Broker subscription failed"
    if phase == 2:
        # Discovery from the previous container must be retained by the broker.
        import time
        until = time.monotonic()+10
        while not set(expected).issubset(retained) and time.monotonic()<until:
            time.sleep(.05)
        assert set(expected).issubset(retained), "Retained identity changed across container recreation"
    with patch.object(allsky_shared,"get_all_allsky_variables",return_value=variables):
        publisher.run()
    assert received.wait(10), "No native MQTT state/discovery received"
    assert set(messages) == set(expected) | {topic}, "Unexpected discovery topics"
    assert messages[topic]["AS_EXPOSURE_US"] == 180000
    assert messages[topic]["AS_STARCOUNT"] == 128
    assert messages[topic]["AS_CLEARSKYSTATE"] == "Clear"
    assert messages[topic]["AS_CLEARSKYSTATESTARS"] == 42
    for discovery, name in expected.items():
        data = messages[discovery]
        assert data["unique_id"] == f"{device}_{name.lower()}"
        assert data["device"]["identifiers"] == [device]
        assert data["state_topic"] == topic
        assert name in data["value_template"]
        assert password not in json.dumps(data)
    assert password not in json.dumps(messages)
finally:
    client.disconnect()
    client.loop_stop()
print("Native MQTT authenticated publish, state and stable Discovery verified", phase)
