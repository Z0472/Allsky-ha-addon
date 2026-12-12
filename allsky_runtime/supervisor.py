"""Container-only service management; never calls systemctl or USB reset."""
from datetime import datetime
import fcntl
import hashlib
import json
import os
from pathlib import Path
import signal
import secrets
import subprocess
import sys
import time

from activation import activate, coordinates, native_coordinates, single_camera_model, camera_choices, validate_rpi_capture_settings
from resource_guard import disk_ok, rotate_log
from mqtt_config import configure as configure_mqtt
from native_service import service_tick
from native_camera import change_camera, switch_backend
from first_start import GuidedSetup
from camera_inventory import selected_inventory
from settings_stage import atomic
import first_camera_transaction

HOME = Path("/opt/runtime/allsky")
STATE = Path("/data/ha-allsky-runtime")
RUN = Path("/run/ha-allsky")
ENV = dict(os.environ, ALLSKY_HOME=str(HOME), OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', NUMEXPR_NUM_THREADS='1')
children = {}
stopping = False
CAPTURE_LOG = Path("/var/log/allsky.log")
capture_log_offset = 0
state = {"capture": False, "camera_configured": False, "capture_state": "disabled", "periodic": False}

def publish(**kwargs):
    state.update(kwargs)
    tmp = RUN / "status.tmp"
    tmp.write_text(json.dumps(state))
    tmp.replace(RUN / "status.json")

def run(args, timeout=60):
    # Bound provisioning and database commands and terminate their child group
    # when the Supervisor asks the app to stop.
    p = subprocess.Popen(args, env=ENV, text=True, stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, start_new_session=True)
    deadline = time.monotonic() + timeout
    completed = False
    try:
        while True:
            if stopping:
                raise InterruptedError("App stopping")
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise subprocess.TimeoutExpired(args, timeout)
            try:
                out, err = p.communicate(timeout=min(.5, remaining))
                if p.returncode:
                    raise subprocess.CalledProcessError(p.returncode, args, out, err)
                completed = True
                return out
            except subprocess.TimeoutExpired:
                continue
    finally:
        # The group leader may have exited while descendants still hold the
        # captured pipes. Clean the group on failure even if poll() is non-None.
        if not completed:
            try: os.killpg(p.pid, signal.SIGTERM)
            except ProcessLookupError: pass
            try: p.communicate(timeout=2)
            except subprocess.TimeoutExpired:
                try: os.killpg(p.pid, signal.SIGKILL)
                except ProcessLookupError: pass
                p.communicate()


def spawn(name, args, log=None):
    env = ENV
    if name == "capture" and ENV.get("HA_ALLSKY_CSI_SHA256"):
        # Scope the CLI adapter to the validated HQ capture session. Never
        # modify the shared PATH used for discovery, periodic jobs or ZWO.
        csi_bin = Path(__file__).resolve().with_name("csi-bin")
        env = dict(ENV, PATH=str(csi_bin) + os.pathsep + ENV["PATH"])
    if log is None:
        p = subprocess.Popen(args, env=env, start_new_session=True)
    else:
        with open(log, "a") as out:
            p = subprocess.Popen(args, env=env, start_new_session=True, stdout=out, stderr=subprocess.STDOUT)
    children[name] = p

def _group_exited(pgid, deadline):
    # wait() only reaps the shell. A signalled camera process can still own
    # the device until the kernel finishes its exit. Probe only our own group.
    while True:
        try:
            os.killpg(pgid, 0)
        except ProcessLookupError:
            return True
        if time.monotonic() >= deadline:
            return False
        time.sleep(.02)


def stop(names):
    processes = [(n, children[n]) for n in names if n in children]
    for _, p in processes:
        try: os.killpg(p.pid, signal.SIGTERM)
        except ProcessLookupError: pass
    deadline = time.monotonic() + 8
    for _, p in processes:
        try: p.wait(timeout=max(0.1, deadline-time.monotonic()))
        except subprocess.TimeoutExpired: pass
    # Clean up remaining group members even when the parent has already exited.
    for n, p in processes:
        hq = n == "capture" and ENV.get("HA_ALLSKY_CSI_SHA256")
        force = not hq or not _group_exited(p.pid, deadline)
        if force:
            try: os.killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError: pass
        p.wait()
        if hq and force and not _group_exited(p.pid, time.monotonic() + 1):
            print("HQ capture group has not exited after forced stop", file=sys.stderr, flush=True)
        children.pop(n, None)

def handle_signal(*_):
    global stopping
    stopping = True

def refresh_variables():
    run(["bash", "-c", 'source "$ALLSKY_HOME/variables.sh" --force; source "$ALLSKY_HOME/scripts/installUpgradeFunctions.sh"; create_variables_json runtime'])

def native_first_camera(opts, conf):
    """Use the upstream installer command, not a second options generator."""
    lat, lon = native_coordinates(opts["latitude"], opts["longitude"])
    chosen = opts["selected_camera"]
    inventory, choices = selected_inventory(run, HOME, STATE, chosen["type"])
    if chosen not in choices:
        raise ValueError("Selected camera is no longer connected")
    if sum(c["model"] == chosen["model"] for c in choices) != 1:
        raise ValueError("Identical camera models require serial binding before selection")
    with (STATE / "provision.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        first_camera_transaction.begin(STATE, chosen)
        connected = conf / "connected_cameras.txt"
        try:
            with connected.open("x") as f:
                f.write(inventory)
            run(["bash", str(HOME / "scripts/makeChanges.sh"),
                 "--cameraTypeOnly", "--from", "install", "--addNewSettings",
                 "cameranumber", "Camera Number", "", str(chosen["number"]),
                 "cameramodel", "Camera Model", "", chosen["model"],
                 "cameratype", "Camera Type", "", chosen["type"]], 150)
            settings = json.loads((conf / "settings.json").read_text())
            if (settings.get("cameratype") != chosen["type"]
                or settings.get("cameramodel") != chosen["model"]
                or int(settings.get("cameranumber", -1)) != chosen["number"]):
                raise ValueError("Native settings do not match selection")
            # Match the native WebUI first-save metadata; update in place to retain hardlinks.
            stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            run(["bash", str(HOME / "scripts/updateJsonFile.sh"), "--verbosity", "silent",
                 "--file", str(conf / "settings.json"),
                 "latitude", "Latitude", lat, "longitude", "Longitude", lon,
                 "locale", "Locale", "C.UTF-8",
                 "lastchanged", "Last changed", stamp,
                 "uselogin", "Use login", "true",
                 "useremotewebsite", "Remote website", "false",
                 "useremoteserver", "Remote server", "false",
                 "uselocalwebsite", "Local website", "false",
                 "showonmap", "Show on map", "false"], 60)
            saved = json.loads((conf / "settings.json").read_text())
            if ((saved.get("latitude"), saved.get("longitude")) != (lat, lon)
                    or saved.get("lastchanged") != stamp
                    or saved.get("cameratype") != chosen["type"]
                    or saved.get("cameramodel") != chosen["model"]
                    or int(saved.get("cameranumber", -1)) != chosen["number"]
                    or saved.get("locale") != "C.UTF-8"
                    or saved.get("uselogin") is not True
                    or any(saved.get(key) is not False for key in
                           ("useremotewebsite", "useremoteserver", "uselocalwebsite", "showonmap"))):
                raise ValueError("Native first-save settings were not saved")
            first_camera_transaction.finish(STATE, chosen)
        except BaseException:
            first_camera_transaction.rollback(STATE)
            raise

def prepare(opts):
    global capture_log_offset
    conf = STATE / "config"
    try:
        publish(mqtt_configured=configure_mqtt(STATE, opts))
        if not opts.get("camera_setup") and not opts.get("capture_enabled"):
            publish(camera_configured=(conf / "settings.json").is_file())
            return
        if not (conf / "settings.json").is_file() and opts.get("selected_camera") is not None:
            native_first_camera(opts, conf)
        if not (conf / "settings.json").is_file():
            # Explicit capture opt-in also requests initial native provisioning.
            # Keep the existing setup-only mode for diagnostics and compatibility.
            publish(capture_state="configuring_camera")
            coordinates(opts["latitude"], opts["longitude"])
            if not (STATE / "camera-preview").exists():
                info = json.loads(run([sys.executable, "/opt/ha-web/provision.py"], 150))
                if info["status"] == "no_camera":
                    publish(capture_state="no_camera")
                    return
            with (STATE / "provision.lock").open("a") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                actual = run([str(HOME / "bin/zwo-inventory")])
                expected = (STATE / "camera-preview/connected_cameras.txt").read_text()
                if not actual or actual != expected:
                    raise ValueError("Camera inventory changed after provisioning")
                activate(STATE, opts["latitude"], opts["longitude"])
        settings = json.loads((conf / "settings.json").read_text())
        coordinates(settings["latitude"], settings["longitude"])
        backend = settings["cameratype"]
        if backend != "ZWO" and (backend, settings.get("cameramodel")) != ("RPi", "HQ"):
            raise ValueError("Unsupported camera profile")
        if not str(settings.get("cameranumber")).isdigit():
            raise ValueError("Invalid camera number")
        if backend == "RPi":
            validate_rpi_capture_settings(settings, json.loads((conf / "options.json").read_text()))
        refresh_variables()
        publish(camera_configured=True, capture_state="configured", camera_type=backend)
        if not opts.get("capture_enabled"):
            return
        try:
            inventory, choices = selected_inventory(run, HOME, STATE, backend)
            matches = any(c["number"] == int(settings["cameranumber"]) and c["model"] == settings["cameramodel"] for c in choices) and sum(c["model"] == settings["cameramodel"] for c in choices) == 1
        except (ValueError, OSError, subprocess.SubprocessError):
            matches = False
        if not matches:
            publish(capture_state="camera_missing_or_changed")
            return
        if not disk_ok(STATE / "images") or not disk_ok(STATE / "config"):
            publish(capture_state="low_disk_space")
            return
        if stopping:
            return
        # Fail before touching capture if Python/module or schema initialization fails.
        run(["bash","-c",'source "$ALLSKY_HOME/variables.sh" --force; "$ALLSKY_HOME/venv/bin/python3" "$ALLSKY_HOME/scripts/utilities/db.py" --install'],90)
        if stopping:
            return
        (RUN / "stop-request").unlink(missing_ok=True)
        # Publish this launch's isolated, validated CSI probe. Never reuse
        # connected_cameras.txt left by a previous version or camera.
        ENV.pop("HA_ALLSKY_CSI_SHA256", None)
        if backend == "RPi":
            payload = inventory.encode()
            atomic(conf / "connected_cameras.txt", payload)
            ENV["HA_ALLSKY_CSI_SHA256"] = hashlib.sha256(payload).hexdigest()
        # Only examine acquisition messages emitted after this launch. Old images,
        # notification images and previous sessions cannot complete the wizard.
        capture_log_offset = CAPTURE_LOG.stat().st_size if CAPTURE_LOG.exists() else 0
        (RUN / "csi-frame.ready").unlink(missing_ok=True)
        ENV["HA_ALLSKY_CAPTURE_ID"] = secrets.token_hex(16)
        spawn("capture", ["nice","-n","5","bash",str(HOME/"allsky.sh")], str(CAPTURE_LOG))
        spawn("periodic", ["nice","-n","5","bash",str(HOME/"scripts/periodic.sh")], "/var/log/allskyperiodic.log")
        publish(capture=True, capture_state="starting", periodic=True)
    except Exception as e:
        print(f"Capture setup stopped: {type(e).__name__}: {e}",file=sys.stderr,flush=True)
        stop(["capture","periodic"])
        publish(capture=False, periodic=False, capture_state="setup_error")

def reset_capture_log_cursor():
    global capture_log_offset
    capture_log_offset = CAPTURE_LOG.stat().st_size

def capture_tick():
    """Require a fresh native ZWO read or a newly published RPi frame."""
    global capture_log_offset
    if "capture" not in children:
        return
    rc = children["capture"].poll()
    if rc is not None or (RUN/"stop-request").exists() or children["periodic"].poll() is not None:
        failed = state.get("capture_state") == "starting"
        stop(["capture", "periodic"])
        publish(capture=False, periodic=False,
                capture_state="startup_failed" if failed else "stopped", capture_exit=rc)
        return
    if state.get("capture_state") != "starting":
        return
    if state.get("camera_type") == "RPi":
        marker = RUN / "csi-frame.ready"
        try:
            ready = (marker.is_file() and not marker.is_symlink() and marker.stat().st_size <= 64
                     and bool(ENV.get("HA_ALLSKY_CAPTURE_ID"))
                     and marker.read_text().strip() == ENV["HA_ALLSKY_CAPTURE_ID"])
        except (OSError, UnicodeError):
            ready = False
        if (ready and children["capture"].poll() is None
                and children["periodic"].poll() is None and not (RUN / "stop-request").exists()):
            publish(capture=True, capture_state="started", periodic=True)
        return
    try:
        with CAPTURE_LOG.open("rb") as f:
            size = os.fstat(f.fileno()).st_size
            if size < capture_log_offset:
                # A truncated log has no trustworthy old cursor. Skip its contents.
                capture_log_offset = size
                return
            f.seek(capture_log_offset)
            chunk = f.read(1024 * 1024)
            end = chunk.rfind(b"\n")
            if end < 0:
                # Skip a pathological overlong line, never treat it as readiness.
                if len(chunk) == 1024 * 1024:
                    capture_log_offset += len(chunk)
                return
            capture_log_offset += end + 1
        # capture_ZWO.cpp logs this only after a successful camera read (level 1).
        import re
        ready = any(re.fullmatch(rb"\s*> GOT IMAGE @ mean [0-9.]+, (?:\(auto\) )?gain -?[0-9]+\.\s*", line)
                    for line in chunk[:end + 1].splitlines())
        if (ready and children["capture"].poll() is None
                and children["periodic"].poll() is None and not (RUN/"stop-request").exists()):
            publish(capture=True, capture_state="started", periodic=True)
    except FileNotFoundError:
        pass

def web_main():
    try:
        spawn("php", ["/usr/sbin/php-fpm8.2","--nodaemonize","--fpm-config","/opt/ha-web/php-fpm.conf"])
        for _ in range(100):
            if stopping or children["php"].poll() is not None: return 1
            if (RUN/"php.sock").is_socket(): break
            time.sleep(.1)
        else: return 1
        spawn("web", ["/usr/sbin/lighttpd","-D","-f","/opt/ha-web/lighttpd.conf"])
        opts=json.loads((RUN/"options.json").read_text())
        if opts.get("presentation_enabled") is True:
            spawn("presentation", [sys.executable, "/opt/ha-web/presentation.py"])
        while not stopping:
            if "presentation" in children and children["presentation"].poll() is not None:
                print("Presentation listener stopped; internal Allsky remains available",file=sys.stderr,flush=True)
                stop(["presentation"])
            if any(children[n].poll() is not None for n in ("web","php")):
                return 1
            time.sleep(.5)
        return 0
    finally:
        stop(list(children))
        for path in (RUN/"php-fpm.log", RUN/"lighttpd.log"):
            if path.is_file():
                try: print(f"{path.name}:\n"+path.read_text(errors="replace")[-4000:],file=sys.stderr,flush=True)
                except OSError: pass

def web_camera_change(data, opts, authorized):
    if not (authorized or opts.get("camera_setup") is True):
        raise ValueError("Camera access has not been enabled in this app")
    running = "capture" in children

    def pause():
        stop(["capture", "periodic"])
        publish(capture=False, periodic=False, capture_state="stopped")

    def resume():
        if authorized and not stopping:
            prepare(dict(opts, capture_enabled=True))
            if not state.get("capture"):
                raise RuntimeError("Capture could not start; check the camera and app log")

    change = switch_backend if isinstance(data, dict) and "backend" in data else change_camera
    return change(data, STATE, HOME, run, running, pause, resume, refresh_variables)


def camera_main():
    opts=json.loads((RUN/"options.json").read_text())
    publish()
    try:
        guided = GuidedSetup(STATE, RUN, opts, run, prepare, publish, lambda: stopping)
        if not stopping:
            if not guided.start(): prepare(opts)
        last_guard = 0.0
        while not stopping:
            capture_tick()
            guided.tick()
            authorized = opts.get("capture_enabled") is True or guided.consent.is_file()
            service_tick(RUN, authorized, lambda: stop(["capture","periodic"]),
                         lambda: prepare(dict(opts, capture_enabled=True)), publish,
                         lambda data: web_camera_change(data, opts, authorized))
            if time.monotonic() - last_guard >= 5:
                last_guard = time.monotonic()
                if "capture" in children and (not disk_ok(STATE / "images") or not disk_ok(STATE / "config")):
                    stop(["capture","periodic"])
                    publish(capture=False, periodic=False, capture_state="low_disk_space")
                for path in (str(CAPTURE_LOG), "/var/log/allskyperiodic.log"):
                    try:
                        # Keep the readiness cursor from crossing copied old log data.
                        before = Path(path).stat().st_size if Path(path).exists() else 0
                        rotate_log(path)
                        if (path == str(CAPTURE_LOG) and state.get("capture_state") == "starting"
                                and Path(path).exists() and Path(path).stat().st_size < before):
                            reset_capture_log_cursor()
                    except OSError as e: print(f"Log maintenance failed: {e}",file=sys.stderr,flush=True)
            time.sleep(.5)
        return 0
    finally:
        stop(list(children))

def main():
    signal.signal(signal.SIGTERM, handle_signal)
    signal.signal(signal.SIGINT, handle_signal)
    if os.geteuid() == 0:
        raise RuntimeError("Service supervisor must not run as root")
    if len(sys.argv) != 2 or sys.argv[1] not in ("web", "camera"):
        raise ValueError("Expected web or camera role")
    if sys.argv[1] == "web":
        if os.getegid() == 0 or 0 in os.getgroups():
            raise RuntimeError("Web process must not have USB group 0")
        return web_main()
    return camera_main()

if __name__ == "__main__":
    sys.exit(main())
