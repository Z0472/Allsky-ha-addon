"""Unit tests for the build-only font adaptation, no font binary fixtures."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
spec=importlib.util.spec_from_file_location("font_policy",Path(__file__).resolve().parents[1]/"editor_build/font_policy.py")
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

class FontPolicy(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name)
        self.fonts=root/"fonts"; self.fonts.mkdir()
        self.open=root/"open"; self.open.mkdir()
        self.manifest=root/"manifest.json"; self.output=root/"output.json"
        expected={}
        for name in ("Arial.ttf","Webdings.ttf"):
            raw=("original "+name).encode()
            (self.fonts/name).write_bytes(raw)
            expected[name]={"mode":"100644","git_blob":module.git_blob(raw)}
        for name,target in (("arial.ttf","Arial.ttf"),("webdings.ttf","Webdings.ttf")):
            (self.fonts/name).symlink_to(target)
            expected[name]={"mode":"120000","git_blob":module.git_blob(target.encode())}
        self.manifest.write_text(json.dumps(expected))
        (self.open/"LiberationSans-Regular.ttf").write_bytes(b"synthetic open font")
    def apply(self):
        module.apply(self.fonts,self.open,self.manifest,self.output)
    def test_substitute_and_alias(self):
        self.apply()
        self.assertEqual((self.fonts/"Arial.ttf").read_bytes(),b"synthetic open font")
        self.assertEqual((self.fonts/"arial.ttf").read_bytes(),b"synthetic open font")
        self.assertFalse((self.fonts/"Webdings.ttf").exists())
        self.assertFalse((self.fonts/"webdings.ttf").is_symlink())
        self.assertTrue(json.loads(self.output.read_text())["Webdings.ttf"]["unsupported"])
    def test_unknown(self):
        (self.fonts/"extra.ttf").touch()
        with self.assertRaisesRegex(ValueError,"inventory changed"):self.apply()
        self.assertEqual((self.fonts/"Arial.ttf").read_bytes(),b"original Arial.ttf")
    def test_changed_original(self):
        (self.fonts/"Arial.ttf").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError,"content changed"):self.apply()
    def test_styles(self):
        self.assertEqual(module.replacement("Times_New_Roman_Bold_Italic.ttf"),"LiberationSerif-BoldItalic.ttf")
        self.assertEqual(module.replacement("Courier_New_Italic.ttf"),"LiberationMono-Italic.ttf")
        self.assertEqual(module.replacement("Arial_Black.ttf"),"LiberationSans-Bold.ttf")
