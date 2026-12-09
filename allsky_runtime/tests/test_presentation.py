import unittest
from unittest.mock import patch
import presentation as p

class PresentationTests(unittest.TestCase):
    def test_proxy_validation(self):
        self.assertEqual(p.proxy_ip("10.77.22.11"),"10.77.22.11")
        for value in ("","0.0.0.0","127.0.0.1","8.8.8.8","172.30.32.2","192.168.1.0/24","::1",None):
            with self.assertRaises((ValueError,TypeError)):
                p.proxy_ip(value)
    def test_allowlisted_metadata(self):
        with patch.object(p,"internal_json",return_value={
            "server_time":1,"camera":{"model":"ASI Test","serial":"hidden"},
            "frame":{"url":"current/image.jpg","mtime":1,"bytes":10},
            "settings":{"password":"hidden"},"last_log_sample":{"gain":0,"raw":"hidden"}
        }):
            d=p.telemetry()
            self.assertEqual(d["camera"]["model"],"ASI Test")
            self.assertNotIn("serial",d["camera"])
            self.assertNotIn("settings",d)
            self.assertNotIn("raw",d["last_log_sample"])
    def test_frame_path_rejects_traversal(self):
        for v in ("current/../image.jpg","current/%2e%2e.jpg","current/config.json","current/.private.jpg","current/image.php","/current/image.jpg"):
            self.assertIsNone(p.FRAME_RE.fullmatch(v))

    def sky_payload(self):
        return {"server_time":1000,"secret":"omit",
                "starcount":{"state":"recent","mtime":950,"values":{"AS_STARCOUNT":42,"secret":"omit"}},
                "clearsky":{"state":"recent","mtime":950,"values":{"AS_CLEARSKYSTATE":"Clear","AS_CLEARSKYSTATEFLAG":1,"AS_CLEARSKYSTATESTARS":12,"secret":"omit"}}}
    def test_sky_allowlist(self):
        with patch.object(p,"internal_json",return_value=self.sky_payload()) as src:
            d=p.sky_telemetry()
        src.assert_called_once_with("sky.php")
        self.assertEqual(d["starcount"]["values"],{"AS_STARCOUNT":42})
        self.assertEqual(d["clearsky"]["values"],{"AS_CLEARSKYSTATE":"Clear","AS_CLEARSKYSTATEFLAG":1,"AS_CLEARSKYSTATESTARS":12})
        self.assertNotIn("secret",repr(d))
    def test_sky_invalid_and_stale(self):
        for value in (True,-1,1.5,"42",{},9007199254740992):
            data=self.sky_payload()
            data["starcount"]["values"]["AS_STARCOUNT"]=value
            with patch.object(p,"internal_json",return_value=data):
                self.assertEqual(p.sky_telemetry()["starcount"]["state"],"invalid")
        for stamp in (399,1001):
            data=self.sky_payload()
            data["starcount"]["mtime"]=stamp
            with patch.object(p,"internal_json",return_value=data):
                self.assertEqual(p.sky_telemetry()["starcount"],{"state":"stale","mtime":stamp,"values":None})
        data=self.sky_payload()
        data["clearsky"]["values"]["AS_CLEARSKYSTATEFLAG"]=0
        data["starcount"]["state"]="stale"
        with patch.object(p,"internal_json",return_value=data):
            d=p.sky_telemetry()
        self.assertEqual(d["clearsky"]["state"],"invalid")
        self.assertIsNone(d["starcount"]["values"])
    def test_sky_unavailable_and_page_isolation(self):
        from pathlib import Path
        with patch.object(p,"ROOT",Path(__file__).resolve().parents[1]):
            public=p.page()
            self.assertNotIn(b'id="skyPanel"',public)
            self.assertNotIn(b"FIRST CAMERA SETUP",public)
            self.assertNotIn(b"<?",public)
            self.assertNotIn(b"capture_enabled",public)
            page=p.page(True)
            self.assertIn(b'id="skyPanel"',page)
            for path in (b'modules.php',b'index.php',b'native_settings.php',b'overlay_preview.html',b'archive.php',b'FIRST CAMERA SETUP',b'<?',b'capture_enabled'):
                self.assertNotIn(path,page)
        self.assertFalse(p.Server.sky_enabled)
        with patch.object(p,"internal_json",return_value={"server_time":1000,"starcount":{"state":"unavailable","values":{"AS_STARCOUNT":42}}}):
            d=p.sky_telemetry()
        self.assertEqual(d["starcount"],{"state":"unavailable","mtime":None,"values":None})
        self.assertEqual(d["clearsky"]["state"],"invalid")

    def test_setup_panel_missing_duplicate_or_unexpected_php_fails_closed(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        source=(Path(__file__).resolve().parents[1]/"dashboard.php").read_text()
        begin="<!-- INTERNAL CAMERA SETUP BEGIN -->"
        for changed in (source.replace(begin,""),source.replace(begin,begin+begin),source+"<?php echo 'private'; ?>"):
            with TemporaryDirectory() as tmp:
                root=Path(tmp)
                (root/"dashboard.php").write_text(changed)
                with patch.object(p,"ROOT",root):
                    with self.assertRaises(ValueError):
                        p.page()
