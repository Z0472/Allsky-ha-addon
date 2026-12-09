import collections
from pathlib import Path
import tempfile
import unittest
from resource_guard import disk_ok, rotate_log

Usage=collections.namedtuple("Usage","total used free")
class ResourceTests(unittest.TestCase):
    def test_disk_reserve(self):
        self.assertTrue(disk_ok(".", minimum=100, usage=lambda _:Usage(1000,900,100)))
        self.assertFalse(disk_ok(".", minimum=100, usage=lambda _:Usage(1000,901,99)))
        def fail(_): raise OSError("no volume")
        self.assertFalse(disk_ok(".", usage=fail))
    def test_log_bound(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"log"
            p.write_bytes(b"a"*100+b"b"*50)
            inode=p.stat().st_ino
            rotate_log(p,limit=100)
            self.assertEqual(p.read_bytes(),b"b"*50)
            self.assertEqual(p.stat().st_ino,inode)
if __name__=="__main__": unittest.main()
