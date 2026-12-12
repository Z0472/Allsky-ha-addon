"""Use the real GNU timeout with a local stand-in for the HQ CLI."""
import fcntl
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
import unittest
from unittest.mock import patch

import supervisor

COMMAND = ['timeout', '10', 'rpicam-still', '--thumb', 'none', '--immediate',
           '--output', '/tmp/filename with spaces.jpg', '--shutter', '41100000']


class CsiCommandTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out = self.root / 'args.json'
        fake = self.root / 'rpicam-still'
        fake.write_text("""#!/usr/bin/env python3
import fcntl, json, os, sys, time
with open(os.environ['DEVICE'], 'w') as device:
    fcntl.flock(device, fcntl.LOCK_EX | fcntl.LOCK_NB)
    with open(os.environ['TRACE'], 'w') as out:
        json.dump([os.getpgrp(), sys.argv[1:]], out)
    time.sleep(float(os.environ.get('HOLD', '0')))
""")
        fake.chmod(0o755)
        self.device = self.root / 'camera'
        self.path = str(self.root) + os.pathsep + os.environ['PATH']
        env = patch.dict(supervisor.ENV, PATH=self.path, HA_ALLSKY_CSI_SHA256='a'*64,
                         DEVICE=str(self.device), TRACE=str(self.out))
        env.start()
        self.addCleanup(env.stop)
        self.addCleanup(supervisor.stop, ['capture', 'periodic'])

    def test_only_hq_capture_with_default_manual_pair_is_adjusted(self):
        for role, backend, arg, value, expected in (
                ('capture', 'RPi', '--awbgains', '0,0', '1,1'),
                ('capture', 'RPi', '--awbgains', '1.6,1.9', '1.6,1.9'),
                ('capture', 'RPi', '--awbgains', '0,2', '0,2'),
                ('capture', 'RPi', '--awb', 'auto', 'auto'),
                ('periodic', 'RPi', '--awbgains', '0,0', '0,0'),
                ('capture', 'ZWO', '--awbgains', '0,0', '0,0')):
            with self.subTest(role=role, backend=backend, value=value):
                if backend == 'ZWO':
                    supervisor.ENV.pop('HA_ALLSKY_CSI_SHA256')
                supervisor.spawn(role, ['bash', '-c', '"$@"; exit $?', 'ci', *COMMAND, arg, value])
                p = supervisor.children[role]
                self.assertEqual(p.wait(timeout=5), 0)
                group, args = json.loads(self.out.read_text())
                self.assertEqual(args, COMMAND[3:] + [arg, expected])
                self.assertEqual(group == p.pid, role == 'capture' and backend == 'RPi')
                self.assertEqual(supervisor.ENV['PATH'], self.path)
                supervisor.stop([role])

    def test_stop_while_hq_busy_releases_device_before_next_probe(self):
        supervisor.ENV['HOLD'] = '8'
        supervisor.spawn('capture', ['bash', '-c', '"$@"; exit $?', 'ci', *COMMAND], self.root / 'log')
        deadline = time.monotonic() + 4
        while not self.out.is_file() and time.monotonic() < deadline:
            time.sleep(.02)
        self.assertTrue(self.out.is_file(), (self.root / 'log').read_text())
        with self.device.open() as device:
            with self.assertRaises(BlockingIOError):
                fcntl.flock(device, fcntl.LOCK_EX | fcntl.LOCK_NB)
            supervisor.stop(['capture'])
            fcntl.flock(device, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def test_deadline_and_unrelated_commands_keep_gnu_exit_codes(self):
        shim = Path(supervisor.__file__).resolve().with_name('csi-bin') / 'timeout'
        timed = subprocess.run([shim, '1', *COMMAND[2:]], timeout=4,
                               env=dict(supervisor.ENV, HOLD='8'), start_new_session=True)
        self.assertEqual(timed.returncode, 124)
        self.assertTrue(self.out.exists())
        self.assertEqual(subprocess.run([shim, '5', 'sh', '-c', 'exit 17']).returncode, 17)
