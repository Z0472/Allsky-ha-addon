import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec=importlib.util.spec_from_file_location("prune_web_assets",Path(__file__).resolve().parents[1]/"editor_build/prune_web_assets.py")
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

class PruneWebAssets(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.high=self.root/"html/js/highcharts"
        self.high.mkdir(parents=True)
        (self.high/"chart.js").write_text("synthetic")
        self.keep=self.root/"html/js/keep.js"
        self.keep.write_text("unchanged")
        self.manifest=self.root/"manifest.json"
        self.manifest.write_text(json.dumps({"assets":["/js/keep.js"]}))
        self.output=self.root/"excluded.json"
    def prune(self,tree):
        with patch.object(module.subprocess,"check_output",return_value=tree+"\n"):
            module.prune(self.root,self.manifest,self.output)
    def test_remove_only_unused(self):
        self.prune(module.PINNED_TREE)
        self.assertFalse(self.high.exists())
        self.assertEqual(self.keep.read_text(),"unchanged")
        self.assertEqual(json.loads(self.output.read_text())["files"],1)
    def test_changed_tree(self):
        with self.assertRaisesRegex(ValueError,"tree changed"):
            self.prune("0"*40)
        self.assertTrue(self.high.is_dir())
    def test_required_by_editor(self):
        self.manifest.write_text(json.dumps({"assets":["/js/highcharts/chart.js"]}))
        with self.assertRaisesRegex(ValueError,"requires Highcharts"):
            self.prune(module.PINNED_TREE)
        self.assertTrue(self.high.is_dir())
