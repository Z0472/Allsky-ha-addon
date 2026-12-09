"""Configure the pinned upstream Publish Data module. No custom MQTT publisher."""
import json
import os
from pathlib import Path
import re
import tempfile
import uuid

KEY = "ha_allsky_publishdata"
PREFIX = "ALLSKY_PUBLISHDATA_"

def save_private(path, data):
    path = Path(path)
    fd, tmp = tempfile.mkstemp(prefix=".ha-config-", dir=path.parent)
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(data, f, indent=2)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

def device_id(state):
    """Persist the installation identity independently of broker/topic/hostname."""
    path = state / "mqtt-device-id.json"
    if path.exists() or path.is_symlink():
        if path.is_symlink():
            raise ValueError("Invalid MQTT device identity path")
        value = json.loads(path.read_text())
        if not isinstance(value, str) or not re.fullmatch(r"ha-[0-9a-f]{32}", value):
            raise ValueError("Invalid persistent MQTT device identity")
        return value
    value = "ha-" + uuid.uuid4().hex
    save_private(path, value)
    return value

def configure(state, opts):
    state = Path(state)
    paths = [state/"config/modules"/f"postprocessing_{n}.json" for n in ("day","night")]
    flows = [json.loads(p.read_text()) for p in paths]
    secrets = json.loads((state/"env.json").read_text())
    enabled = opts.get("mqtt_enabled") is True
    args = None
    managed = any(KEY in f for f in flows)
    unmanaged = any(any(k != KEY and v.get("module") == "allsky_publishdata.py"
                        for k,v in f.items()) for f in flows)
    if any(KEY in f and f[KEY].get("module") != "allsky_publishdata.py" for f in flows):
        raise ValueError("Reserved managed MQTT flow key already in use")
    if unmanaged and (enabled or managed):
        raise ValueError("Existing unmanaged Publish Data flow; refusing to change shared credentials")
    if enabled:
        host = opts.get("mqtt_host","")
        topic = opts.get("mqtt_topic","")
        port = opts.get("mqtt_port",8883)
        if not isinstance(host,str) or not re.fullmatch(r"[A-Za-z0-9.:-]{1,253}",host):
            raise ValueError("Invalid MQTT host")
        if not isinstance(port,int) or isinstance(port,bool) or not 1 <= port <= 65535:
            raise ValueError("Invalid MQTT port")
        if not isinstance(topic,str) or not topic or any(c in topic for c in "#+\r\n\x00"):
            raise ValueError("Invalid MQTT topic")
        args = {
          "extradata":"AS_DAY_OR_NIGHT,AS_EXPOSURE_US,AS_GAIN",
          "influxEnabled":False,"redisEnabled":False,"postEnabled":False,
          "mqttEnabled":True,"hadiscovery":True,"mqttusesecure":opts.get("mqtt_tls",True),
          "mqttHost":host,"mqttPort":port,"mqttTopic":topic,"mqttQos":1,
          "haDeviceId":device_id(state),
          "mqttSelfSigned":False,"mqttpem":"","mqttUsername":"","mqttPassword":""
        }
        secrets[PREFIX+"MQTTUSERNAME"] = str(opts.get("mqtt_username",""))
        secrets[PREFIX+"MQTTPASSWORD"] = str(opts.get("mqtt_password",""))
    elif managed:
        secrets.pop(PREFIX+"MQTTUSERNAME",None)
        secrets.pop(PREFIX+"MQTTPASSWORD",None)
    else:
        # Native Module Manager owns its flow and credentials. Do not regenerate,
        # restrict variables or remove its configuration when HA options are off.
        return any(v.get("module") == "allsky_publishdata.py"
                   and v.get("enabled") is True
                   and str(v.get("metadata",{}).get("arguments",{}).get("mqttEnabled",False)).lower() == "true"
                   for flow in flows for v in flow.values() if isinstance(v,dict))
    # Never put passwords in a flow or diagnostic response.
    save_private(state/"env.json",secrets)
    for path, flow in zip(paths, flows):
        flow.pop(KEY,None)
        if enabled:
            flow_args = dict(args)
            # Publish optional native outputs only in the night flow and only
            # when the corresponding original module is explicitly enabled.
            if path.name == "postprocessing_night.json":
                active = {v.get("module") for v in flow.values()
                          if isinstance(v, dict) and v.get("enabled") is True}
                extra = []
                if "allsky_starcount.py" in active:
                    extra.append("AS_STARCOUNT")
                if "allsky_clearsky.py" in active:
                    extra.extend(("AS_CLEARSKYSTATE", "AS_CLEARSKYSTATESTARS"))
                if extra:
                    flow_args["extradata"] += "," + ",".join(extra)
            entry={"module":"allsky_publishdata.py","metadata":{"name":"Publish Data (HA managed)","module":"allsky_publishdata","events":["day","night"],"arguments":flow_args},"type":"user","enabled":True}
            updated={}
            for key, value in flow.items():
                if key=="saveimage":
                    updated[KEY]=entry
                updated[key]=value
            if KEY not in updated:
                updated[KEY]=entry
            flow=updated
        save_private(path,flow)
    return enabled
