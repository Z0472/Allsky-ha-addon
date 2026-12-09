import json
from pathlib import Path
import tempfile
import unittest
from mqtt_config import configure, KEY

class MQTTTests(unittest.TestCase):
    def fixture(self, path):
        p=Path(path); (p/"config/modules").mkdir(parents=True)
        for n in ("day","night"):
            (p/"config/modules"/f"postprocessing_{n}.json").write_text(json.dumps({"loadimage":{"module":"allsky_loadimage.py"},"saveimage":{"module":"allsky_saveimage.py"}}))
        (p/"env.json").write_text('{"existing":"preserved"}')
        return p
    def test_enable_disable(self):
        with tempfile.TemporaryDirectory() as d:
            p=self.fixture(d)
            self.assertFalse(configure(p,{}))
            self.assertTrue(configure(p,{"mqtt_enabled":True,"mqtt_host":"core-mosquitto","mqtt_port":1883,"mqtt_tls":False,"mqtt_topic":"allsky/test","mqtt_username":"lab","mqtt_password":"test-secret"}))
            for n in ("day","night"):
                f=p/"config/modules"/f"postprocessing_{n}.json"; flow=json.loads(f.read_text())
                self.assertEqual(list(flow),["loadimage",KEY,"saveimage"])
                self.assertNotIn("test-secret",f.read_text())
                self.assertTrue(flow[KEY]["metadata"]["arguments"]["hadiscovery"])
            env=json.loads((p/"env.json").read_text())
            self.assertEqual(env["ALLSKY_PUBLISHDATA_MQTTPASSWORD"],"test-secret")
            self.assertEqual((p/"env.json").stat().st_mode & 0o777,0o600)
            self.assertFalse(configure(p,{"mqtt_enabled":False}))
            self.assertNotIn("ALLSKY_PUBLISHDATA_MQTTPASSWORD",json.loads((p/"env.json").read_text()))
            self.assertEqual(json.loads((p/"env.json").read_text())["existing"],"preserved")
    def test_invalid_topic(self):
        with tempfile.TemporaryDirectory() as d:
            p=self.fixture(d)
            with self.assertRaises(ValueError): configure(p,{"mqtt_enabled":True,"mqtt_host":"broker","mqtt_topic":"bad/#"})
            self.assertNotIn(KEY,(p/"config/modules/postprocessing_day.json").read_text())
    def test_device_id_persists_across_disable_and_reconfigure(self):
        with tempfile.TemporaryDirectory() as d:
            p=self.fixture(d)
            opts={"mqtt_enabled":True,"mqtt_host":"broker","mqtt_topic":"allsky/one"}
            configure(p,opts)
            identity=json.loads((p/"mqtt-device-id.json").read_text())
            self.assertRegex(identity,r"^ha-[0-9a-f]{32}$")
            self.assertEqual((p/"mqtt-device-id.json").stat().st_mode & 0o777,0o600)
            configure(p,{})
            configure(p,dict(opts,mqtt_topic="allsky/two"))
            for n in ("day","night"):
                f=json.loads((p/"config/modules"/f"postprocessing_{n}.json").read_text())
                self.assertEqual(f[KEY]["metadata"]["arguments"]["haDeviceId"],identity)
            self.assertEqual(json.loads((p/"mqtt-device-id.json").read_text()),identity)
            (p/"mqtt-device-id.json").write_text('"corrupt"')
            with self.assertRaises(ValueError): configure(p,opts)
            self.assertEqual((p/"mqtt-device-id.json").read_text(),'"corrupt"')

    def test_unmanaged_flow_credentials_are_not_removed(self):
        with tempfile.TemporaryDirectory() as d:
            p=self.fixture(d)
            opts={"mqtt_enabled":True,"mqtt_host":"broker","mqtt_topic":"allsky/one",
                  "mqtt_username":"ci","mqtt_password":"test-secret"}
            configure(p,opts)
            path=p/"config/modules/postprocessing_day.json"
            flow=json.loads(path.read_text())
            flow["custom"]={"module":"allsky_publishdata.py"}
            path.write_text(json.dumps(flow))
            before=(p/"env.json").read_bytes()
            for options in ({},opts):
                with self.assertRaises(ValueError): configure(p,options)
                self.assertEqual((p/"env.json").read_bytes(),before)
                self.assertEqual(json.loads(path.read_text()),flow)

    def test_native_publishdata_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as d:
            p=self.fixture(d)
            path=p/"config/modules/postprocessing_night.json"
            flow=json.loads(path.read_text())
            flow["publishdata"]={"module":"allsky_publishdata.py","enabled":True,
                "metadata":{"module":"allsky_publishdata","arguments":{
                    "mqttEnabled":"true","hadiscovery":"true",
                    "extradata":"AS_GAIN,AS_STARCOUNT,AS_CLEARSKYSTATE"}}}
            path.write_text(json.dumps(flow))
            before=path.read_bytes()
            env=(p/"env.json").read_bytes()
            self.assertTrue(configure(p,{"mqtt_enabled":False}))
            self.assertEqual(path.read_bytes(),before)
            self.assertEqual((p/"env.json").read_bytes(),env)
            with self.assertRaises(ValueError):
                configure(p,{"mqtt_enabled":True,"mqtt_host":"broker","mqtt_topic":"allsky/test"})

if __name__=="__main__": unittest.main()
