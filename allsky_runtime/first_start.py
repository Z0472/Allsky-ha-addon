"""Private first-start input adapter; delegates all native provisioning to prepare()."""
import json
import os
import time
from pathlib import Path
from activation import coordinates
from camera_inventory import discover, HOME

class GuidedSetup:
    def __init__(self,state,run_dir,opts,run,prepare,publish,stopping):
        self.state,self.run_dir=Path(state),Path(run_dir)
        self.opts,self.run,self.prepare,self.publish,self.stopping=opts,run,prepare,publish,stopping
        self.config=self.state/"config/settings.json"
        self.consent=self.state/"guided-capture.json"
        self.request=self.run_dir/"guided-request.json"
        self.status=self.run_dir/"guided-status.json"
        self.last=0
        self.cameras=[]
        self.waiting=False
        self.awaiting_capture=False

    def write(self,path,value):
        tmp=path.with_name(path.name+".tmp")
        with tmp.open("w") as f:
            os.fchmod(f.fileno(),0o600)
            json.dump(value,f)
        tmp.replace(path)

    def report(self,state,**data):
        self.write(self.status,dict(state=state,cameras=self.cameras,**data))

    def start(self):
        if self.opts.get("guided_setup") is not True or self.opts.get("camera_setup") or self.opts.get("capture_enabled"):
            self.report("manual")
            return False
        if self.config.is_file():
            if self.consent.is_file() and not self.consent.is_symlink():
                self.prepare(dict(self.opts,capture_enabled=True))
                self.awaiting_capture=True
                self.check_capture()
                return True
            self.report("configured")
            return False
        self.waiting=True
        self.report("detecting")
        return True

    def detect(self):
        try:
            self.cameras=discover(self.run,HOME,self.state)
            self.report("ready" if self.cameras else "no_camera")
        except Exception:
            self.cameras=[]
            self.report("camera_unavailable")

    def check_capture(self):
        status=json.loads((self.run_dir/"status.json").read_text())
        phase=status.get("capture_state","setup_error")
        if status.get("capture") is True and phase == "started":
            self.awaiting_capture=False
            self.report("started")
        elif status.get("capture") is True and phase == "starting":
            self.report("starting")
        else:
            self.awaiting_capture=False
            self.report("configured_error",reason=phase)

    def tick(self):
        if self.stopping(): return
        if self.awaiting_capture:
            self.check_capture()
            return
        if not self.waiting: return
        if self.request.is_file():
            try:
                if self.request.is_symlink() or self.request.stat().st_size>2048:
                    raise ValueError("Invalid request")
                req=json.loads(self.request.read_text())
                if set(req)!={"latitude","longitude","camera"} or req["camera"] not in self.cameras:
                    raise ValueError("Camera changed; detect again")
                lat,lon=coordinates(req["latitude"],req["longitude"])
                actual=discover(self.run,HOME,self.state)
                if req["camera"] not in actual or sum(c["type"]==req["camera"]["type"] and c["model"]==req["camera"]["model"] for c in actual)!=1:
                    raise ValueError("Camera changed or ambiguous")
                if self.config.exists(): raise ValueError("Already configured")
                self.report("configuring")
                self.write(self.consent,{"enabled":True})
                self.prepare(dict(self.opts,capture_enabled=True,latitude=str(lat),longitude=str(lon),selected_camera=req["camera"]))
                status=json.loads((self.run_dir/"status.json").read_text())
                if self.config.is_file():
                    self.waiting=False
                    self.awaiting_capture=True
                    self.check_capture()
                else:
                    self.consent.unlink(missing_ok=True)
                    self.report("error",reason=status.get("capture_state","setup_error"))
            except Exception:
                if not self.config.is_file(): self.consent.unlink(missing_ok=True)
                self.report("error",reason="invalid_request_or_camera_changed")
            finally:
                self.request.unlink(missing_ok=True)
                self.last=time.monotonic()
            return
        if time.monotonic()-self.last>=5:
            self.last=time.monotonic()
            self.detect()
