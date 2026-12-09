import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from native_service import service_tick

class NativeServiceTests(unittest.TestCase):
    def test_restart_requires_capture_consent(self):
        with TemporaryDirectory() as d:
            p=Path(d); calls=[]
            (p/'native-service-request.json').write_text(json.dumps({'id':'a'*32,'action':'restart'}))
            service_tick(p,False,lambda:calls.append('stop'),lambda:calls.append('start'),lambda **kw:calls.append(kw))
            self.assertEqual(calls,[])
            self.assertFalse(json.loads((p/'native-service-result.json').read_text())['ok'])
    def test_restart_orders_stop_before_start_and_checks_result(self):
        for captured in (True,False):
            with self.subTest(captured=captured), TemporaryDirectory() as d:
                p=Path(d); calls=[]
                (p/'native-service-request.json').write_text(json.dumps({'id':'b'*32,'action':'restart'}))
                def start():
                    calls.append('start'); (p/'status.json').write_text(json.dumps({'capture':captured}))
                service_tick(p,True,lambda:calls.append('stop'),start,lambda **kw:None)
                self.assertEqual(calls,['stop','start'])
                self.assertEqual(json.loads((p/'native-service-result.json').read_text())['ok'],captured)
    def test_unsupported_action_never_calls_worker(self):
        with TemporaryDirectory() as d:
            p=Path(d); calls=[]
            (p/'native-service-request.json').write_text(json.dumps({'id':'c'*32,'action':'reboot'}))
            service_tick(p,True,lambda:calls.append('stop'),lambda:calls.append('start'),lambda **kw:None)
            self.assertEqual(calls,[])
            self.assertFalse(json.loads((p/'native-service-result.json').read_text())['ok'])
