"""Check actual kernel identities of service processes, not config declarations."""
from pathlib import Path
import os
import stat
import pwd
import sys

uid, gid = (lambda u: (u.pw_uid, u.pw_gid))(pwd.getpwnam("allsky"))
camera_groups = []
if sys.argv[1] == "enabled":
    camera_groups = [0]
    try:
        device = os.stat("/dev/video0")
        if stat.S_ISCHR(device.st_mode) and os.major(device.st_rdev) == 81:
            if device.st_gid not in (0, gid):
                camera_groups.append(device.st_gid)
    except FileNotFoundError:
        pass
expected = {b"launcher.py": [], b"web": [],
            b"camera": sorted(set(camera_groups))}
found = {}
for proc in Path("/proc").iterdir():
    if not proc.name.isdecimal():
        continue
    try:
        cmd = (proc / "cmdline").read_bytes().split(b"\0")
        if len(cmd) < 3:
            continue
        if cmd[1] == b"/opt/ha-web/launcher.py":
            role = b"launcher.py"
        elif cmd[1] == b"/opt/ha-web/supervisor.py" and cmd[2] in (b"web", b"camera"):
            role = cmd[2]
        else:
            continue
        status = dict(line.split(":", 1) for line in (proc/"status").read_text().splitlines() if ":" in line)
    except (FileNotFoundError, ProcessLookupError):
        continue
    assert role not in found, role
    assert list(map(int, status["Uid"].split())) == [uid]*4, (role, status["Uid"])
    assert list(map(int, status["Gid"].split())) == [gid]*4, (role, status["Gid"])
    assert list(map(int, status["Groups"].split())) == expected[role], (role, status["Groups"])
    assert int(status["CapEff"], 16) == 0, (role, status["CapEff"])
    found[role] = status["Groups"]
assert set(found) == set(expected), found
print("Verified real process credentials:", found)
