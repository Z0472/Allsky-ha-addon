"""Start fixed service roles with separate group credentials, then drop root."""
import os
import pwd
import stat
import signal
import subprocess
import sys
import time

def main():
    if os.geteuid() != 0 or sys.argv[1:] not in (["enabled"], ["disabled"]):
        raise RuntimeError("Expected root entrypoint with explicit USB access mode")
    uid, gid = (lambda u: (u.pw_uid, u.pw_gid))(pwd.getpwnam("allsky"))
    if uid == 0 or gid == 0:
        raise RuntimeError("Invalid allsky identity")
    camera_groups = []
    if sys.argv[1] == "enabled":
        # Keep USB access and add only the host's actual CSI-video group.
        # Neither the launcher after drop nor the WebUI retain device groups.
        camera_groups.append(0)
        try:
            video = os.stat("/dev/video0")
            if stat.S_ISCHR(video.st_mode) and os.major(video.st_rdev) == 81:
                if video.st_gid not in (0, gid):
                    camera_groups.append(video.st_gid)
        except FileNotFoundError:
            pass
    camera_groups = sorted(set(camera_groups))
    children = []
    stopping = False
    def request_stop(*_):
        nonlocal stopping
        stopping = True
    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)
    try:
        for role, groups in (("camera", camera_groups), ("web", [])):
            if stopping:
                break
            children.append(subprocess.Popen(
                ["/usr/bin/python3", "/opt/ha-web/supervisor.py", role],
                user=uid, group=gid, extra_groups=groups, umask=0o077,
                start_new_session=True))
        # Neither the long-running launcher nor either service keeps UID 0.
        os.setgroups([])
        os.setgid(gid)
        os.setuid(uid)
        if os.geteuid() == 0 or os.getegid() == 0 or os.getgroups():
            raise RuntimeError("Launcher privilege drop failed")
        while not stopping:
            if any(p.poll() is not None for p in children):
                return 1
            time.sleep(.2)
        return 0
    finally:
        for p in children:
            if p.poll() is None:
                try: p.terminate()
                except ProcessLookupError: pass
        deadline = time.monotonic() + 15
        for p in children:
            try: p.wait(timeout=max(.1, deadline-time.monotonic()))
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()

if __name__ == "__main__":
    sys.exit(main())
